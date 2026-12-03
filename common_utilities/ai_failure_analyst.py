#!/usr/bin/env python3
"""
AI Failure Analyst
==================
Triage failed tests from a JUnit XML report into:
  Possible product bug / Needs triage / Test needs update / Environment / Flaky

The verdict comes from evidence (common_utilities/failure_triage.py):
retry behaviour in this run, the test's recent history from the metrics
branch, failures on other environments, and the error type. The LLM only
explains the likely cause and suggests a fix; it cannot change the verdict.

Called by CI after tests run:
    python common_utilities/ai_failure_analyst.py test-results-staging.xml

Inputs (all optional except the XML):
    metrics_out/run_summary.json   per-test retry detail for this run (written by conftest)
    metrics/runs.jsonl on the `metrics` branch   history (fetched with git, or --history PATH)
    OPENAI_API_KEY                 enables the explanation; without it the report is rules-only
    AI_ANALYST_MODEL               default gpt-4o-mini

Outputs:
    ai_failure_report.md           full report, uploaded as a CI artifact
    ai_failure_report_slack.txt    compact Slack mrkdwn version, posted in the run's thread
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common_utilities import failure_triage as ft  # noqa: E402

REPORT_MD = PROJECT_ROOT / "ai_failure_report.md"
REPORT_SLACK = PROJECT_ROOT / "ai_failure_report_slack.txt"
SLACK_LIMIT = 2900
MAX_LLM_GROUPS = 15
TRACEBACK_HEAD = 600
TRACEBACK_TAIL = 2400


def log(msg: str) -> None:
    print(f"[ai_failure_analyst] {msg}")


# --- inputs -----------------------------------------------------------------------
def _load_api_key() -> str:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if key:
        return key
    cfg = PROJECT_ROOT / "settings.cfg"
    if cfg.exists():
        for line in cfg.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("OPENAI_API_KEY"):
                value = line.partition("=")[2].strip()
                if value:
                    return value
    return ""


def clip_traceback(text: str) -> str:
    """Keep the start (test entry) and the end (actual exception) of a long traceback."""
    text = text or ""
    if len(text) <= TRACEBACK_HEAD + TRACEBACK_TAIL:
        return text
    return text[:TRACEBACK_HEAD] + "\n... [middle of traceback trimmed] ...\n" + text[-TRACEBACK_TAIL:]


def parse_failures(xml_path: Path) -> list[ft.Failure]:
    if not xml_path.exists():
        log(f"XML not found: {xml_path}")
        return []
    failures = []
    for tc in ET.parse(xml_path).iter("testcase"):
        for tag in ("failure", "error"):
            node = tc.find(tag)
            if node is None:
                continue
            classname, name = tc.attrib.get("classname", ""), tc.attrib.get("name", "unknown")
            failures.append(ft.Failure(
                key=ft.junit_key(classname, name), name=name, classname=classname, kind=tag,
                message=node.attrib.get("message", "") or "", traceback=node.text or "",
            ))
            break
    return failures


def load_run_summary(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True,
                          encoding="utf-8", timeout=60, check=True).stdout


def load_history(history_path: str | None) -> list[dict]:
    texts = []
    if history_path:
        texts.append(Path(history_path).read_text(encoding="utf-8-sig"))
    else:
        try:
            _git("fetch", "--quiet", "--depth=1", "origin", "metrics")
            texts.append(_git("show", "FETCH_HEAD:metrics/runs.jsonl"))
        except Exception as exc:  # no network / no branch: run without history
            log(f"Could not load history from the metrics branch (continuing without): {exc}")
    rows = []
    for text in texts:
        for line in text.splitlines():
            line = line.strip().lstrip("﻿")
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def attach_run_detail(failures: list[ft.Failure], summary: dict) -> None:
    by_key = {ft.nodeid_to_junit_key(t.get("id", "")): t for t in summary.get("tests") or []}
    for f in failures:
        t = by_key.get(f.key)
        if t:
            f.attempts = int(t.get("attempts", 1))
            f.attempt_errors = list(t.get("errors") or [])
            f.page_url = t.get("page_url", "")
            f.page_title = t.get("page_title", "")


def test_source(classname: str, name: str, max_lines: int = 80) -> str:
    """Source of the failing test function, for the LLM."""
    parts = classname.split(".")
    func = name.split("[")[0]
    for i in range(len(parts), 0, -1):
        path = PROJECT_ROOT.joinpath(*parts[:i]).with_suffix(".py")
        if path.exists():
            try:
                src = path.read_text(encoding="utf-8")
                for node in ast.walk(ast.parse(src)):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func:
                        lines = (ast.get_source_segment(src, node) or "").splitlines()
                        return "\n".join(lines[:max_lines])
            except (OSError, SyntaxError, ValueError):
                return ""
    return ""


# --- grouping ------------------------------------------------------------------------
def group_failures(failures: list[ft.Failure]) -> list[list[ft.Failure]]:
    groups = defaultdict(list)
    for f in failures:
        groups[ft.normalize(f.error_line) or f.key].append(f)
    return list(groups.values())


# --- LLM explanation ---------------------------------------------------------------------
SYSTEM_PROMPT = """\
You are a senior QA automation engineer triaging a failed Selenium/pytest test for CommCare HQ \
(a Django web app; tests use Python, Selenium 4, Page Object Model, pytest with one automatic retry).

A rules engine has ALREADY decided the verdict from evidence (retry behaviour, run history, \
other environments). Do not re-decide it. Your job: explain the most likely technical cause and \
give one concrete next step that fits the verdict.

Rules:
- Base everything on the traceback, test source and evidence given. Do not invent page behaviour.
- For "Flaky": point at the wait/timing/data race that makes it intermittent and how to harden it.
- For "Test needs update": say what in the test (locator, data, flow) probably needs changing.
- For "Environment / infra": say what to check on the environment (login, server, browser).
- For "Possible product bug" / "Needs triage": say exactly what a human should check to confirm.
- Only set "disagree" if the evidence clearly contradicts the verdict; otherwise null.

Reply with JSON only:
{"root_cause": "<one sentence>", "fix": "<one concrete action>", "disagree": null | "<one sentence>"}
"""


def explain(client, model: str, group: list[ft.Failure], verdict: ft.Verdict) -> dict:
    f = group[0]
    others = [g.name for g in group[1:]]
    source = test_source(f.classname, f.name)
    user = "\n".join(filter(None, [
        f"Verdict (fixed): {verdict.verdict} ({verdict.confidence} confidence)",
        f"Error category: {verdict.category}",
        "Evidence:\n- " + "\n- ".join(verdict.reasons),
        f"Test: {f.classname}::{f.name}",
        f"Other tests failing with the same error: {', '.join(others)}" if others else "",
        f"Page at failure: {f.page_url} (title: {f.page_title})" if f.page_url else "",
        f"Error per attempt:\n" + "\n".join(f.attempt_errors) if f.attempt_errors else "",
        f"Test source:\n```python\n{source}\n```" if source else "",
        f"Traceback:\n```\n{clip_traceback(f.traceback or f.message)}\n```",
    ]))
    try:
        response = client.chat.completions.create(
            model=model,
            max_tokens=400,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
        )
        data = json.loads(response.choices[0].message.content)
        return {k: (str(data.get(k)).strip() if data.get(k) else "") for k in ("root_cause", "fix", "disagree")}
    except Exception as exc:
        log(f"LLM call failed for {f.name} (rules-only for this group): {type(exc).__name__}: {exc}")
        return {}


def make_client():
    key = _load_api_key()
    if not key:
        log("OPENAI_API_KEY not set — writing a rules-only report.")
        return None
    try:
        from openai import OpenAI
    except ImportError:
        log("openai not installed — writing a rules-only report.")
        return None
    return OpenAI(api_key=key, timeout=60, max_retries=2)


# --- report ------------------------------------------------------------------------------
def _names(group: list[ft.Failure], limit: int) -> str:
    names = [f"`{f.name}`" for f in group[:limit]]
    if len(group) > limit:
        names.append(f"+{len(group) - limit} more")
    return ", ".join(names)


def render_markdown(scope: str, results: list[tuple], history_runs: int, model: str | None) -> str:
    counts = defaultdict(int)
    for group, verdict, _ in results:
        counts[verdict.verdict] += len(group)
    total = sum(counts.values())
    lines = [
        f"# AI Failure Analysis — `{scope}`",
        "",
        f"**{total} failure(s)**: " + ", ".join(f"{counts[v]} {v.lower()}" for v in ft.VERDICT_ORDER if counts[v]),
        "",
        f"_Verdicts are rule-based from retries, the last {history_runs} run(s) of history and other "
        f"environments; {'explanations by ' + model if model else 'no LLM explanation (no API key)'}._",
        "",
        "---",
    ]
    for i, (group, verdict, ai) in enumerate(results, 1):
        lines += [
            "",
            f"## {i}. {verdict.verdict} ({verdict.confidence} confidence) — {len(group)} test(s)",
            "",
            f"Tests: {_names(group, 20)}",
            f"Class: `{group[0].classname}` | Error: `{group[0].error_line[:200]}`",
            "",
            "**Evidence**",
            *[f"- {r}" for r in verdict.reasons],
        ]
        if verdict.history:
            lines.append(f"- History (newest first, F=fail R=passed on retry P=pass): `{verdict.history}`")
        if ai.get("root_cause"):
            lines += ["", f"**Likely cause:** {ai['root_cause']}"]
        if ai.get("fix"):
            lines += [f"**Next step:** {ai['fix']}"]
        if ai.get("disagree"):
            lines += [f"**AI note (disagrees with verdict):** {ai['disagree']}"]
        lines += ["", "---"]
    return "\n".join(lines) + "\n"


def key_reason(verdict: ft.Verdict) -> str:
    """The piece of evidence that most likely decided the verdict, for the one-line Slack view."""
    for marker in ("different errors", "login page", "shared cause", "Also failing", "First failure",
                   "Page title", "in a row", "passed only on retry"):
        for r in verdict.reasons:
            if marker in r:
                return r
    return verdict.reasons[-1] if verdict.reasons else ""


def render_slack(scope: str, results: list[tuple]) -> str:
    counts = defaultdict(int)
    for group, verdict, _ in results:
        counts[verdict.verdict] += len(group)
    header = " | ".join(f"{ft.VERDICT_EMOJI[v]} {v}: *{counts[v]}*" for v in ft.VERDICT_ORDER if counts[v])
    out = [header, ""]
    used = len(header)
    for i, (group, verdict, ai) in enumerate(results):
        block = [f"{ft.VERDICT_EMOJI[verdict.verdict]} *{verdict.verdict}* ({verdict.confidence}) — {_names(group, 3)}"]
        block.append(f"> _{key_reason(verdict)}_")
        if ai.get("root_cause"):
            block.append(f"> {ai['root_cause']}")
        if ai.get("fix"):
            block.append(f"> *Next:* {ai['fix']}")
        text = "\n".join(block)
        if used + len(text) > SLACK_LIMIT:
            out.append(f"_+{len(results) - i} more group(s) in the ai-failure-report artifact_")
            break
        out += [text, ""]
        used += len(text)
    return "\n".join(out).strip() + "\n"


# --- main -------------------------------------------------------------------------------
def analyse(xml_path: str, summary_path: str = "metrics_out/run_summary.json",
            history_path: str | None = None) -> int:
    path = Path(xml_path)
    failures = parse_failures(path)
    if not failures:
        log(f"No failures in {path.name} — nothing to analyse.")
        return 0

    summary = load_run_summary(Path(summary_path))
    attach_run_detail(failures, summary)
    suite = summary.get("suite") or os.environ.get("SUITE_NAME") or os.environ.get("GITHUB_WORKFLOW", "")
    env = summary.get("env") or os.environ.get("DIMAGIQA_ENV") or path.stem.replace("test-results-", "")
    run_id = str((summary.get("github") or {}).get("run_id") or os.environ.get("GITHUB_RUN_ID", ""))
    now = datetime.now(timezone.utc)

    all_rows = load_history(history_path)
    history = ft.usable_history(all_rows, suite, env, exclude_run_id=run_id)
    log(f"{len(failures)} failure(s); suite={suite!r} env={env!r}; {len(history)} run(s) of per-test history")

    client = make_client()
    model = os.environ.get("AI_ANALYST_MODEL", "gpt-4o-mini") if client else None

    results = []
    for group in group_failures(failures):
        lead = group[0]
        cross_env = ft.other_env_failures(all_rows, suite, env, lead.key, now)
        verdict = ft.judge(lead, history, cross_env, cascade_size=len(group))
        results.append([group, verdict, {}])
    results.sort(key=lambda r: (ft.VERDICT_ORDER.index(r[1].verdict), -len(r[0])))

    for i, r in enumerate(results):
        if client and i < MAX_LLM_GROUPS:
            log(f"Explaining group {i + 1}/{len(results)}: {r[0][0].name} ({r[1].verdict})")
            r[2] = explain(client, model, r[0], r[1])

    REPORT_MD.write_text(render_markdown(path.stem, results, len(history), model), encoding="utf-8")
    REPORT_SLACK.write_text(render_slack(path.stem, results), encoding="utf-8")
    print(REPORT_MD.read_text(encoding="utf-8"))
    log(f"Report written -> {REPORT_MD} and {REPORT_SLACK.name}")
    return len(failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("junit_xml")
    parser.add_argument("--summary", default="metrics_out/run_summary.json")
    parser.add_argument("--history", help="local runs.jsonl instead of fetching the metrics branch")
    args = parser.parse_args()
    try:
        analyse(args.junit_xml, args.summary, args.history)
    except Exception as exc:  # never fail the CI job because of the analyst
        log(f"Analysis failed (non-fatal): {type(exc).__name__}: {exc}")
    sys.exit(0)
