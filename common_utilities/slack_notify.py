#!/usr/bin/env python3
"""
Slack run card for the dimagi-qa web suites.

Posts ONE message per suite/env run: the summary chart (slack_charts/summary_combined.png)
with a short emoji header, then replies in its thread with the AI failure analysis when the
run failed. Same layout as the mobile suite's card (dimagi-qa-commcare-mobile
scripts/slack_notify.py) so both channels read the same way.

Reads metrics_out/run_summary.json (written by every suite's conftest) for counts, duration
and the failed tests, and ai_failure_report_slack.txt (written by ai_failure_analyst.py).

Env (set by the workflow step): SLACK_QA_BOT_TOKEN, SLACK_CHANNEL_ID, ENVIRONMENT, JOB_STATUS,
ARTIFACT_ID; plus GitHub's default GITHUB_* variables.

Usage: python common_utilities/slack_notify.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = PROJECT_ROOT / "metrics_out" / "run_summary.json"
CHART_PATH = PROJECT_ROOT / "slack_charts" / "summary_combined.png"
AI_SLACK_REPORT = PROJECT_ROOT / "ai_failure_report_slack.txt"
AI_MD_REPORT = PROJECT_ROOT / "ai_failure_report.md"
DASHBOARD_URL = "https://dimagi.github.io/dimagi-qa/"
MAX_FAILED_INLINE = 5
THREAD_LIMIT = 3000

EVENT_LABELS = {
    "schedule": (":alarm_clock:", "Scheduled trigger"),
    "workflow_dispatch": (":raised_hand:", "Manual trigger"),
    "repository_dispatch": (":rocket:", "HQ deploy trigger"),
    "push": (":arrow_up:", "Push trigger"),
    "pull_request": (":twisted_rightwards_arrows:", "Pull request trigger"),
}
ENV_HOSTS = {
    "staging": "staging.commcarehq.org",
    "production": "www.commcarehq.org",
    "india": "india.commcarehq.org",
    "eu": "eu.commcarehq.org",
}


def load_summary(path: Path = SUMMARY_PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def counts_from(summary: dict) -> dict:
    """The same numbers the attached chart shows (conftest save_summary_charts: Passed / Failed /
    Skipped from pytest's final outcomes, Reruns = retry attempts), so text and chart agree."""
    return {
        "total": int(summary.get("total", 0)),
        "passed": int(summary.get("passed", 0)),
        "failed": int(summary.get("failed", 0)),
        "error": int(summary.get("error", 0)),
        "skipped": int(summary.get("skipped", 0)),
        "rerun": int(summary.get("rerun_count", 0)),
    }


def slack_time(epoch: float, fallback: str) -> str:
    """Rendered by Slack in each reader's own timezone, e.g. 'Today at 4:04 AM'."""
    return f"<!date^{int(epoch)}^{{date_pretty}} at {{time}}|{fallback}>"


def time_window(summary: dict) -> str:
    """'<start> → <end>' from the summary's end timestamp and duration."""
    try:
        end = datetime.fromisoformat(summary["timestamp_utc"].replace("Z", "+00:00"))
    except (KeyError, ValueError, AttributeError):
        return ""
    end_epoch = end.timestamp()
    start_epoch = end_epoch - int(summary.get("duration_s") or 0)
    fmt = lambda e: datetime.fromtimestamp(e, timezone.utc).strftime("%d %b %H:%M UTC")  # noqa: E731
    if start_epoch == end_epoch:
        return slack_time(end_epoch, fmt(end_epoch))
    return f"{slack_time(start_epoch, fmt(start_epoch))} → {slack_time(end_epoch, fmt(end_epoch))}"


def format_duration(seconds) -> str:
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return ""
    if seconds <= 0:
        return ""
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m}m" if h else (f"{m}m {s}s" if m < 10 else f"{m}m")


def failed_test_names(summary: dict) -> list[str]:
    return [t["id"].split("::")[-1] for t in summary.get("tests") or []
            if t.get("outcome") in ("failed", "error")]


def ai_triage_line() -> str:
    """First line of the analyst's Slack report: per-verdict counts with emojis."""
    try:
        first = AI_SLACK_REPORT.read_text(encoding="utf-8").strip().splitlines()[0]
        return first.strip()
    except (OSError, IndexError):
        return ""


def run_marker(env: str, workflow: str, run_number: str) -> str:
    """Unique text in the card; used to find the message again for the thread reply."""
    return f"[{env.upper()}] {workflow} — Run #{run_number}"


def build_message(summary: dict, *, env: str, job_status: str, workflow: str, run_number: str,
                  event: str, actor: str, ref: str, sha: str, run_url: str, artifact_url: str,
                  commit_url: str = "", ai_line: str = "") -> str:
    counts = counts_from(summary)
    failed = counts["failed"] + counts["error"]
    if not summary:
        status_icon = ":warning:"            # no results file: never show a green check
    elif job_status == "success" and failed == 0:
        status_icon = ":white_check_mark:"
    else:
        status_icon = ":x:"

    trigger_icon, trigger_label = EVENT_LABELS.get(
        event, (":zap:", (event or "unknown").replace("_", " ").capitalize() + " trigger"))
    host = ENV_HOSTS.get(env.lower(), "")
    duration = format_duration(summary.get("duration_s"))

    who = [f"{trigger_icon} {trigger_label}", f":bust_in_silhouette: *{actor}*", f":seedling: *{ref}*"]
    where = [f":globe_with_meridians: <https://{host}|{host}>" if host else f":globe_with_meridians: *{env}*"]
    if sha:
        where.append(f":bookmark: <{commit_url}|{sha[:7]}>" if commit_url else f":bookmark: {sha[:7]}")
    if duration:
        where.append(f":stopwatch: *{duration}*")

    lines = [
        f"{status_icon} :bar_chart: *{run_marker(env, workflow, run_number)}* (test summary chart)",
        " · ".join(who),
        " · ".join(where),
    ]
    # Compact Connect-style body: one line per fact, numbers identical to the chart below.
    if not summary:
        lines.append(":warning: *No run summary found* — the suite may have crashed before finishing; "
                     "check the run log.")
    else:
        lines.append(f":test_tube: {counts['total']} tests → " + " | ".join(filter(None, [
            f":white_check_mark: {counts['passed']}",
            f":x: {counts['failed']}",
            f":boom: {counts['error']} errors" if counts["error"] else "",
            f":black_right_pointing_double_triangle_with_vertical_bar: {counts['skipped']}",
            f":arrows_clockwise: {counts['rerun']} reruns",
        ])))
        window = time_window(summary)
        if window:
            lines.append(f":clock3: {window}")

    names = failed_test_names(summary)
    if names:
        shown = ", ".join(f"`{n}`" for n in names[:MAX_FAILED_INLINE])
        more = f" +{len(names) - MAX_FAILED_INLINE} more" if len(names) > MAX_FAILED_INLINE else ""
        lines.append(f":red_circle: Failed: {shown}{more}")
    if ai_line and failed:
        lines.append(f":robot_face: AI triage: {ai_line} — details in thread :thread:")

    links = []
    if run_url:
        links.append(f"Run: <{run_url}|View on GitHub>")
    if artifact_url:
        links.append(f"Report: <{artifact_url}|Download>")
    links.append(f"<{DASHBOARD_URL}|Dashboard>")
    lines.append(":link: " + " · ".join(links))
    return "\n".join(lines)


def find_parent_ts(client, channel: str, marker: str, attempts: int = 4):
    """files_upload_v2 does not return the message ts: look for our card in recent history."""
    for attempt in range(attempts):
        time.sleep(2 + attempt * 2)  # Slack indexes the shared file message a moment later
        try:
            history = client.conversations_history(channel=channel, limit=15)
        except Exception as exc:
            print(f"⚠️ Could not read channel history for threading: {exc}")
            return None
        now = time.time()
        for msg in history.get("messages", []):
            if now - float(msg.get("ts", 0)) > 300:
                continue
            text = msg.get("text", "") or ""
            comment = ((msg.get("files") or [{}])[0].get("initial_comment") or {}).get("comment", "") or ""
            if marker in text or marker in comment:
                return msg["ts"]
    return None


def post_ai_thread(client, channel: str, parent_ts: str) -> None:
    report = AI_SLACK_REPORT if AI_SLACK_REPORT.exists() else AI_MD_REPORT
    if not report.exists():
        return
    text = report.read_text(encoding="utf-8").strip()
    if not text:
        return
    if len(text) > THREAD_LIMIT:
        text = text[:THREAD_LIMIT] + "\n_… see the ai-failure-report artifact for the rest_"
    client.chat_postMessage(channel=channel, thread_ts=parent_ts, mrkdwn=True,
                            text=":robot_face: *AI Failure Analysis*\n\n" + text)
    print("✅ AI failure analysis posted as thread reply")


def main() -> int:
    from slack_sdk import WebClient

    token = os.environ["SLACK_QA_BOT_TOKEN"]
    channel = os.environ["SLACK_CHANNEL_ID"]
    env = os.environ.get("ENVIRONMENT", "unknown")
    job_status = os.environ.get("JOB_STATUS", "")
    workflow = os.environ.get("WORKFLOW_NAME") or os.environ.get("GITHUB_WORKFLOW", "Tests")
    run_number = os.environ.get("GITHUB_RUN_NUMBER", "?")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    sha = os.environ.get("GITHUB_SHA", "")
    artifact_id = os.environ.get("ARTIFACT_ID", "")
    run_url = f"{server}/{repo}/actions/runs/{run_id}" if repo and run_id else ""

    summary = load_summary()
    message = build_message(
        summary, env=env, job_status=job_status, workflow=workflow, run_number=run_number,
        event=(os.environ.get("CC_EVENT") or os.environ.get("GITHUB_EVENT_NAME", "")).lower(),
        actor=os.environ.get("GITHUB_ACTOR", "?"), ref=os.environ.get("GITHUB_REF_NAME", "?"),
        sha=sha, run_url=run_url,
        artifact_url=f"{run_url}/artifacts/{artifact_id}" if run_url and artifact_id else "",
        commit_url=f"{server}/{repo}/commit/{sha}" if repo and sha else "",
        ai_line=ai_triage_line() if job_status != "success" else "",
    )

    client = WebClient(token=token)
    if CHART_PATH.exists():
        client.files_upload_v2(file=str(CHART_PATH), filename="summary_combined.png",
                               title="summary combined", channel=channel, initial_comment=message)
    else:
        print(f"⚠️ Chart not found ({CHART_PATH}); posting the summary without it.")
        client.chat_postMessage(channel=channel, text=message, mrkdwn=True)
    print("✅ Summary posted")

    if job_status != "success":
        parent_ts = find_parent_ts(client, channel, run_marker(env, workflow, run_number))
        print(f"Thread parent ts: {parent_ts}")
        if parent_ts:
            try:
                post_ai_thread(client, channel, parent_ts)
            except Exception as exc:
                print(f"⚠️ Could not post AI thread: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
