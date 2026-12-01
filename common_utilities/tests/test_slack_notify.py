"""Tests for the Slack run card. Run: pytest common_utilities/tests -p no:html"""
from common_utilities import slack_notify as sn

SUMMARY = {
    "suite": "HQ Smoke Tests", "env": "staging", "total": 60, "passed": 55, "failed": 2, "error": 0,
    "skipped": 3, "rerun_count": 4, "duration_s": 1520,
    "timestamp_utc": "2026-12-01T05:10:00+00:00",
    "tests": [
        {"id": "HQSmokeTests/testCases/test_05_roles.py::test_cleanup", "outcome": "failed", "attempts": 2},
        {"id": "HQSmokeTests/testCases/test_02_users.py::test_deactivate", "outcome": "failed", "attempts": 2},
        {"id": "HQSmokeTests/testCases/test_09_msg.py::test_sms", "outcome": "passed", "attempts": 2},
    ],
}
ARGS = dict(env="staging", workflow="HQ Smoke Tests", run_number="812", event="schedule", actor="kbo001",
            ref="master", run_url="https://github.com/dimagi/dimagi-qa/actions/runs/1",
            artifact_url="https://github.com/dimagi/dimagi-qa/actions/runs/1/artifacts/9")


def test_counts_match_the_chart():
    c = sn.counts_from(SUMMARY)
    assert (c["total"], c["passed"], c["failed"], c["skipped"], c["rerun"]) == (60, 55, 2, 3, 4)


def test_failed_card_matches_requested_layout():
    msg = sn.build_message(SUMMARY, job_status="failure", ai_line=":beetle: Possible product bug: *1*", **ARGS)
    assert msg.splitlines() == [
        ":x: :bar_chart: *[STAGING] HQ Smoke Tests — Run #812* (test summary chart)",
        ":alarm_clock: Scheduled trigger · :bust_in_silhouette: *kbo001* · :seedling: *master* · :stopwatch: *25m*",
        ":test_tube: 60 tests → :white_check_mark: 55 | :x: 2 | "
        ":black_right_pointing_double_triangle_with_vertical_bar: 3 | :arrows_clockwise: 4 reruns",
        "",
        ":red_circle: Failed: `test_cleanup`, `test_deactivate`",
        ":robot_face: AI triage: :beetle: Possible product bug: *1* — details in thread :thread:",
        ":link: Run: <https://github.com/dimagi/dimagi-qa/actions/runs/1|View on GitHub> · "
        "Report: <https://github.com/dimagi/dimagi-qa/actions/runs/1/artifacts/9|Download> · "
        "<https://dimagi.github.io/dimagi-qa/|Dashboard>",
    ]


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
    assert ":rocket: HQ deploy/release trigger" in msg
    assert sn.run_marker("staging", "HQ Smoke Tests", "812") in msg


def test_duration_format():
    assert sn.format_duration(45) == "0m 45s"
    assert sn.format_duration(1520) == "25m"
    assert sn.format_duration(13860) == "3h 51m"
    assert sn.format_duration(None) == ""
