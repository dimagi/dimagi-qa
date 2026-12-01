"""Tests for the Slack run card. Run: pytest common_utilities/tests -p no:html"""
from common_utilities import slack_notify as sn

SUMMARY = {
    "suite": "HQ Smoke Tests", "env": "staging", "total": 60, "passed": 55, "failed": 2, "error": 0,
    "skipped": 3, "duration_s": 1520,
    "tests": [
        {"id": "HQSmokeTests/testCases/test_05_roles.py::test_cleanup", "outcome": "failed", "attempts": 2},
        {"id": "HQSmokeTests/testCases/test_02_users.py::test_deactivate", "outcome": "failed", "attempts": 2},
        {"id": "HQSmokeTests/testCases/test_09_msg.py::test_sms", "outcome": "passed", "attempts": 2},
    ],
}
ARGS = dict(env="staging", workflow="HQ Smoke Tests", run_number="812", event="schedule", actor="kbo001",
            ref="master", sha="46239eae82fd", run_url="https://github.com/dimagi/dimagi-qa/actions/runs/1",
            artifact_url="https://github.com/dimagi/dimagi-qa/actions/runs/1/artifacts/9",
            commit_url="https://github.com/dimagi/dimagi-qa/commit/46239eae82fd")


def test_counts_split_first_pass_and_rerun():
    c = sn.counts_from(SUMMARY)
    assert (c["passed"], c["rerun"], c["failed"], c["skipped"]) == (54, 1, 2, 3)
    assert round(c["pass_rate"], 1) == 91.7  # (54 + 1) / 60


def test_failed_card_has_header_counts_failures_and_ai_line():
    msg = sn.build_message(SUMMARY, job_status="failure", ai_line=":beetle: Possible product bug: *1*", **ARGS)
    lines = msg.splitlines()
    assert lines[0] == ":x: :bar_chart: *[STAGING] HQ Smoke Tests — Run #812* (test summary chart)"
    assert ":alarm_clock: Scheduled trigger" in lines[1] and "*kbo001*" in lines[1]
    assert "<https://staging.commcarehq.org|staging.commcarehq.org>" in lines[2] and "25m" in lines[2]
    assert ":dart: *Pass rate 91.7%*" in msg and ":arrows_clockwise: Rerun *1*" in msg
    assert "`test_cleanup`, `test_deactivate`" in msg
    assert ":robot_face: *AI triage:* :beetle: Possible product bug: *1*" in msg
    assert "Download HTML report" in msg and "Dashboard" in msg


def test_green_run_has_no_failure_lines():
    green = dict(SUMMARY, failed=0, tests=[])
    msg = sn.build_message(green, job_status="success", ai_line="ignored", **ARGS)
    assert msg.startswith(":white_check_mark:")
    assert "Failed tests" not in msg and "AI triage" not in msg


def test_missing_summary_is_a_warning_not_a_green_check():
    msg = sn.build_message({}, job_status="success", **ARGS)
    assert msg.startswith(":warning:") and "No run summary found" in msg


def test_deploy_trigger_label_and_marker_used_for_threading():
    msg = sn.build_message(SUMMARY, job_status="failure", **dict(ARGS, event="repository_dispatch"))
    assert ":rocket: HQ deploy trigger" in msg
    assert sn.run_marker("staging", "HQ Smoke Tests", "812") in msg


def test_duration_format():
    assert sn.format_duration(45) == "0m 45s"
    assert sn.format_duration(1520) == "25m"
    assert sn.format_duration(13860) == "3h 51m"
    assert sn.format_duration(None) == ""
