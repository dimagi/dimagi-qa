"""Unit tests for the failure triage rules. Run: pytest common_utilities/tests -p no:html"""
from datetime import datetime, timedelta, timezone

from common_utilities import failure_triage as ft

KEY = "HQSmokeTests.testCases.test_05_roles::test_role"
NODEID = "HQSmokeTests/testCases/test_05_roles.py::test_role"
TIMEOUT = "selenium.common.exceptions.TimeoutException: Message: \nStacktrace:\n#0 0x55d1 <unknown>"
NO_ELEMENT = "selenium.common.exceptions.NoSuchElementException: Message: no such element: Unable to locate element"
ASSERT = "AssertionError: assert 'Saved' == 'Error'"


def failure(message, attempts=2, errors=None, kind="failure", **kw):
    return ft.Failure(key=KEY, name="test_role", classname=KEY.split("::")[0], kind=kind,
                      message=message, traceback=message, attempts=attempts,
                      attempt_errors=errors if errors is not None else [message] * attempts, **kw)


def history(*statuses, suite="HQ Smoke Tests", env="staging"):
    """statuses newest first: 'P' pass, 'F' fail, 'R' passed on retry."""
    now = datetime.now(timezone.utc)
    rows = []
    for i, s in enumerate(statuses):
        tests = []
        if s == "F":
            tests = [{"id": NODEID, "outcome": "failed", "attempts": 2, "errors": [TIMEOUT]}]
        elif s == "R":
            tests = [{"id": NODEID, "outcome": "passed", "attempts": 2, "errors": [TIMEOUT]}]
        rows.append({"suite": suite, "env": env, "github": {"run_id": str(1000 - i)},
                     "timestamp_utc": (now - timedelta(days=i + 1)).isoformat(), "tests": tests})
    return rows


def test_nodeid_maps_to_junit_key():
    assert ft.nodeid_to_junit_key(NODEID) == KEY
    assert ft.nodeid_to_junit_key("a/b/test_x.py::TestC::test_y[p]") == "a.b.test_x.TestC::test_y[p]"


def test_normalize_drops_ids_and_driver_stacktrace():
    a = ft.normalize("x.py:10: TimeoutException: waited 30s for item 12345\nStacktrace:\n#0 0xdead")
    b = ft.normalize("y.py:99: TimeoutException: waited 45s for item 999")
    assert a == b


def test_intermittent_history_is_flaky_even_if_retry_failed():
    v = ft.judge(failure(TIMEOUT), ft.usable_history(history("P", "R", "P", "F", "P", "P"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.FLAKY


def test_different_errors_on_retry_is_flaky():
    v = ft.judge(failure(ASSERT, errors=[TIMEOUT, ASSERT]), [], [])
    assert v.verdict == ft.FLAKY


def test_new_timeout_with_clean_history_is_triage_not_bug():
    v = ft.judge(failure(TIMEOUT), ft.usable_history(history("P", "P", "P", "P"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.NEEDS_TRIAGE


def test_first_assertion_failure_is_triage_not_bug():
    v = ft.judge(failure(ASSERT), ft.usable_history(history("P", "P", "P", "P"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.NEEDS_TRIAGE


def test_assertion_failing_two_runs_in_a_row_is_possible_bug():
    v = ft.judge(failure(ASSERT), ft.usable_history(history("F", "P", "P", "P"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.PRODUCT_BUG


def test_new_assertion_also_failing_on_other_env_is_possible_bug():
    v = ft.judge(failure(ASSERT), ft.usable_history(history("P", "P", "P"), "HQ Smoke Tests", "staging"), ["production"])
    assert v.verdict == ft.PRODUCT_BUG


def test_custom_assert_message_wrapping_a_timeout_is_an_assertion():
    tb = ("    wait.until(...)\nE   selenium.common.exceptions.TimeoutException: Message:\n"
          "During handling...\n    assert False, \"Error message was present\"\n"
          "E   AssertionError: Error message was present")
    assert ft.exception_line(tb) == "AssertionError: Error message was present"
    assert ft.categorize(tb) == ft.ASSERTION


def test_browser_timeout_every_run_is_not_environment():
    renderer = "TimeoutException: Message: timeout: Timed out receiving message from renderer: 300"
    v = ft.judge(failure(renderer), ft.usable_history(history("F", "F", "F"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.NEEDS_TRIAGE


def test_timeout_without_retry_or_history_is_triage_not_flaky():
    v = ft.judge(failure(TIMEOUT, attempts=1), [], [])
    assert v.verdict == ft.NEEDS_TRIAGE


def test_persistent_missing_element_is_test_issue():
    v = ft.judge(failure(NO_ELEMENT), ft.usable_history(history("F", "F", "F", "P"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.TEST_ISSUE


def test_no_history_assertion_is_not_called_a_bug():
    v = ft.judge(failure(ASSERT), [], [])
    assert v.verdict == ft.NEEDS_TRIAGE


def test_login_page_is_environment():
    v = ft.judge(failure(TIMEOUT, page_url="https://staging.commcarehq.org/accounts/login/"), [], [])
    assert v.verdict == ft.ENVIRONMENT


def test_driver_crash_is_environment():
    v = ft.judge(failure("WebDriverException: Message: chrome not reachable"), [], [])
    assert v.verdict == ft.ENVIRONMENT


def test_test_code_error_is_test_issue():
    v = ft.judge(failure("AttributeError: 'NoneType' object has no attribute 'click'"), [], [])
    assert v.verdict == ft.TEST_ISSUE


def test_stale_element_without_history_is_flaky():
    v = ft.judge(failure("StaleElementReferenceException: Message: stale element"), [], [])
    assert v.verdict == ft.FLAKY


def test_other_env_failures_found_within_window():
    rows = history("F", env="production")
    assert ft.other_env_failures(rows, "HQ Smoke Tests", "staging", KEY, datetime.now(timezone.utc)) == ["production"]


def test_history_dedupes_and_excludes_current_run():
    rows = history("F", "P") + history("F")
    hist = ft.usable_history(rows, "HQ Smoke Tests", "staging", exclude_run_id="1000")
    assert [r["github"]["run_id"] for r in hist] == ["999"]


def test_rows_without_per_test_detail_are_ignored():
    rows = history("F", "P")
    del rows[0]["tests"]
    assert len(ft.usable_history(rows, "HQ Smoke Tests", "staging")) == 1


# --- review fixes (PR #440) ---------------------------------------------------------

def test_persistent_failure_with_different_retry_errors_is_not_flaky():
    v = ft.judge(failure(NO_ELEMENT, errors=[TIMEOUT, NO_ELEMENT]),
                 ft.usable_history(history("F", "F", "F", "P"), "HQ Smoke Tests", "staging"), [])
    assert v.verdict == ft.TEST_ISSUE


def test_skipped_runs_do_not_count_as_clean_history():
    rows = history("P", "P", "P", "P")
    for row in rows:
        row["tests"] = [{"id": NODEID, "outcome": "skipped", "attempts": 1}]
    v = ft.judge(failure(ASSERT), ft.usable_history(rows, "HQ Smoke Tests", "staging"), [])
    assert "No per-test history" in " ".join(v.reasons)


def test_incomplete_and_truncated_runs_are_ignored_as_history():
    rows = history("P", "P", "P")
    rows[0].update(collected=60, passed=20, failed=0, skipped=0)   # aborted: 20 of 60 ran
    rows[1]["tests_truncated"] = True
    rows[2].update(collected=60, passed=58, failed=0, skipped=2)   # complete
    assert [r["github"]["run_id"] for r in ft.usable_history(rows, "HQ Smoke Tests", "staging")] == ["998"]


def test_login_detection_uses_the_url_only():
    assert ft.categorize(TIMEOUT, page_url="https://www.commcarehq.org/accounts/login/") == ft.SESSION
    assert ft.categorize(TIMEOUT, page_url="https://www.commcarehq.org/a/x/settings/users/",
                         page_title="Log in as user") == ft.WAIT_TIMEOUT
