"""
Failure triage: evidence-based verdicts for failed tests.

The verdict is decided here by rules over evidence, not by the LLM:
  * the error type (timing / infra / missing element / assertion / test-code error)
  * what happened on the pytest-rerunfailures retry in this run
  * the test's recent history on the same suite + environment (metrics/runs.jsonl)
  * whether the same test is failing on other environments too
  * whether many tests in this run fail with the same error (one root cause)

"Possible product bug" needs positive evidence: a failure that reproduces on retry
and is either new after a clean history, or an assertion/server error that keeps
failing. With no evidence either way the verdict is "Needs triage", never "bug".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

FLAKY = "Flaky"
ENVIRONMENT = "Environment / infra"
TEST_ISSUE = "Test needs update"
PRODUCT_BUG = "Possible product bug"
NEEDS_TRIAGE = "Needs triage"

# Most actionable first; used to order the report.
VERDICT_ORDER = [PRODUCT_BUG, NEEDS_TRIAGE, TEST_ISSUE, ENVIRONMENT, FLAKY]
VERDICT_EMOJI = {
    PRODUCT_BUG: ":beetle:",
    NEEDS_TRIAGE: ":mag:",
    TEST_ISSUE: ":hammer_and_wrench:",
    ENVIRONMENT: ":globe_with_meridians:",
    FLAKY: ":repeat:",
}

HISTORY_WINDOW = 30         # previous runs of the same suite + env to look at
MIN_HISTORY = 3             # fewer runs than this = "no history"
CASCADE_MIN_TESTS = 3       # this many tests with one signature = one shared root cause
OTHER_ENV_DAYS = 2          # other-environment failures within this many days count

# --- error categories -------------------------------------------------------
INFRA = "infra"
SERVER_ERROR = "server_error"
SESSION = "session"
UI_TIMING = "ui_timing"
WAIT_TIMEOUT = "wait_timeout"
MISSING_ELEMENT = "missing_element"
ASSERTION = "assertion"
CODE_ERROR = "test_code_error"
SETUP = "setup"
OTHER = "other"

_CATEGORY_PATTERNS = [
    (INFRA, r"ConnectionResetError|ConnectionRefusedError|RemoteDisconnected|Max retries exceeded"
            r"|ReadTimeout|ConnectTimeout|NewConnectionError|chrome not reachable|invalid session id"
            r"|session deleted|disconnected: |no such window|target window already closed|tab crashed"
            r"|browserstack|net::ERR_|SessionNotCreated|unable to connect to renderer"
            r"|timed out receiving message from renderer"),
    (SERVER_ERROR, r"\b50[0234]\b.{0,40}(error|server|gateway|unavailable)|Internal Server Error"
                   r"|Bad Gateway|Service Unavailable|Gateway Time-?out"),
    (UI_TIMING, r"StaleElementReference|ElementClickIntercepted|ElementNotInteractable"
                r"|MoveTargetOutOfBounds|element not interactable|is not clickable at point"),
    (WAIT_TIMEOUT, r"TimeoutException"),
    (MISSING_ELEMENT, r"NoSuchElementException|Unable to locate element"),
    (ASSERTION, r"AssertionError|^assert |\bassert\b.+(==|!=|\bin\b)"),
    (CODE_ERROR, r"\b(TypeError|AttributeError|NameError|KeyError|IndexError|ValueError"
                 r"|ZeroDivisionError|UnboundLocalError|ImportError|ModuleNotFoundError"
                 r"|InvalidArgumentException|InvalidSelectorException)\b"),
]


def categorize(error_text: str, kind: str = "failure", page_url: str = "", page_title: str = "") -> str:
    text = error_text or ""
    url = (page_url or "").lower()
    title = (page_title or "").lower()
    # By URL only: page titles like "Log in as" / a test of the login page itself are not a lost session.
    if re.search(r"/accounts/login/?(\?|$)", url):
        return SESSION
    if re.search(r"\b50[0234]\b|server error|bad gateway|unavailable", title):
        return SERVER_ERROR
    # The final exception decides; a TimeoutException caught earlier in the traceback and
    # turned into `assert False, "..."` is an assertion failure, not a timeout.
    for haystack in (exception_line(text), text):
        for category, pattern in _CATEGORY_PATTERNS:
            if re.search(pattern, haystack, re.IGNORECASE | re.MULTILINE):
                return category
    return SETUP if kind == "error" else OTHER


# --- signatures ---------------------------------------------------------------
# "E   selenium.common.exceptions.TimeoutException: Message: ..." / "AssertionError: Error present"
# (not a free-text line that merely starts with "Error ...").
_EXC_LINE = re.compile(r"^(?:E\s+)?((?:[\w]+\.)*\w*(?:Exception|Error)(?::.*)?)$", re.MULTILINE)


def exception_line(error_text: str) -> str:
    """The last 'SomeError: message' line of a traceback, or its last line."""
    text = _strip_driver_stacktrace(error_text or "")
    matches = _EXC_LINE.findall(text)
    if matches:
        return matches[-1].strip()
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    return lines[-1] if lines else ""


def _strip_driver_stacktrace(text: str) -> str:
    # Selenium messages end with a chromedriver "Stacktrace:" full of addresses.
    return re.split(r"\n\s*Stacktrace:", text, maxsplit=1)[0]


def normalize(sig: str) -> str:
    """Comparable form of an error line: no ids, numbers, addresses or driver stacktrace."""
    s = _strip_driver_stacktrace(sig or "").splitlines()[0] if sig else ""
    s = re.sub(r"^[\w./\\-]+\.py:\d+:\s*", "", s)          # "file.py:12: " prefix
    s = re.sub(r"^[\w.]+\.(?=\w+(Exception|Error)\b)", "", s)  # module path of the exception
    s = re.sub(r"0x[0-9a-fA-F]+", "#", s)
    s = re.sub(r"\d+", "#", s)
    s = re.sub(r"'[^']{24,}'|\"[^\"]{24,}\"", "'…'", s)     # long quoted values (ids, generated names)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s[:160]


def same_failure(sigs: list[str]) -> bool:
    norm = {normalize(s) for s in sigs if s}
    return len(norm) <= 1


# --- test ids -------------------------------------------------------------------
def junit_key(classname: str, name: str) -> str:
    return f"{classname}::{name}"


def nodeid_to_junit_key(nodeid: str) -> str:
    parts = nodeid.split("::")
    path = parts[0]
    module = path[:-3] if path.endswith(".py") else path
    module = module.replace("\\", "/").replace("/", ".")
    classname = ".".join([module] + parts[1:-1])
    return junit_key(classname, parts[-1])


# --- history --------------------------------------------------------------------
def _row_time(row: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(row.get("timestamp_utc", "").replace("Z", "+00:00"))
    except ValueError:
        return None


def _row_id(row: dict) -> str:
    return str((row.get("github") or {}).get("run_id") or row.get("run_id") or "")


def complete_row(row: dict) -> bool:
    """A test missing from a row's failure list counts as passed, so only trust rows where that
    holds: the per-test list wasn't cut at its cap, and every collected test got a result
    (an aborted or interrupted run leaves tests that never ran)."""
    if "tests" not in row or row.get("tests_truncated"):
        return False
    collected = row.get("collected")
    if collected is None:
        return True  # older rows: no collected count recorded
    ran = sum(int(row.get(k, 0) or 0) for k in ("passed", "failed", "skipped", "error", "xfail", "xpassed"))
    return ran >= int(collected)


def usable_history(rows: list[dict], suite: str, env: str, exclude_run_id: str = "") -> list[dict]:
    """Complete rows of the same suite+env with per-test detail, newest first, deduped by (run, env)."""
    seen, out = set(), []
    for row in rows:
        if row.get("suite") != suite or row.get("env") != env or not complete_row(row):
            continue
        key = (_row_id(row), row.get("env"))
        if key in seen or (exclude_run_id and key[0] == str(exclude_run_id)):
            continue
        seen.add(key)
        out.append(row)
    out.sort(key=lambda r: r.get("timestamp_utc", ""), reverse=True)
    return out[:HISTORY_WINDOW]


def test_status_in_row(row: dict, key: str) -> str:
    """'F' failed/errored, 'R' passed only on rerun, 'S' skipped, 'P' passed (absent from the list)."""
    for t in row.get("tests") or []:
        if nodeid_to_junit_key(t.get("id", "")) == key:
            if t.get("outcome") in ("failed", "error"):
                return "F"
            if t.get("outcome") == "skipped":
                return "S"
            return "R" if t.get("attempts", 1) > 1 else "P"
    return "P"


def other_env_failures(rows: list[dict], suite: str, env: str, key: str, now: datetime | None) -> list[str]:
    if now is None:
        return []
    envs = set()
    for row in rows:
        if row.get("suite") != suite or row.get("env") == env or "tests" not in row:
            continue
        t = _row_time(row)
        if t is None or abs(now - t) > timedelta(days=OTHER_ENV_DAYS):
            continue
        if test_status_in_row(row, key) == "F":
            envs.add(row.get("env"))
    return sorted(envs)


# --- evidence + verdict -----------------------------------------------------------
@dataclass
class Failure:
    key: str                     # junit classname::name
    name: str
    classname: str
    kind: str                    # "failure" | "error"
    message: str                 # junit message attribute
    traceback: str               # junit node text
    attempt_errors: list = field(default_factory=list)   # per-attempt crash lines (rerun summary)
    attempts: int = 1
    page_url: str = ""
    page_title: str = ""

    @property
    def error_line(self) -> str:
        return exception_line(self.message) or exception_line(self.traceback)


@dataclass
class Verdict:
    verdict: str
    confidence: str              # high | medium | low
    category: str
    reasons: list
    history: str = ""            # newest-first string like "FPPRP"


def judge(f: Failure, history_rows: list[dict], cross_env: list[str], cascade_size: int = 1) -> Verdict:
    category = categorize(f"{f.message}\n{f.traceback}", f.kind, f.page_url, f.page_title)
    reasons: list[str] = []

    # Runs where the test was skipped say nothing about it either way.
    statuses = [s for s in (test_status_in_row(r, f.key) for r in history_rows) if s != "S"]
    hist = "".join(statuses)
    n = len(statuses)
    fails = statuses.count("F")
    reruns = statuses.count("R")
    consecutive_prior_fails = len(hist) - len(hist.lstrip("F"))
    transitions = sum(1 for a, b in zip(hist, hist[1:]) if (a == "F") != (b == "F"))

    retried = f.attempts > 1
    retry_same = retried and same_failure(f.attempt_errors) if f.attempt_errors else retried
    if retried:
        reasons.append(
            f"Failed all {f.attempts} attempts with the same error" if retry_same
            else f"Failed {f.attempts} attempts with different errors"
        )
    else:
        reasons.append("Not retried in this run")

    if n:
        reasons.append(
            f"Last {n} run(s) on this env: {fails} failed, {reruns} passed only on retry"
            + (f", failing {consecutive_prior_fails} run(s) in a row before this one" if consecutive_prior_fails else "")
        )
    else:
        reasons.append("No per-test history for this suite/env yet")
    if cross_env:
        reasons.append(f"Also failing on: {', '.join(cross_env)}")
    if cascade_size >= CASCADE_MIN_TESTS:
        reasons.append(f"{cascade_size} tests in this run fail with the same error (shared cause)")
    if category == SESSION:
        reasons.append("Browser was on the login page when it failed")
    if f.page_title and category == SERVER_ERROR:
        reasons.append(f"Page title at failure: '{f.page_title}'")

    def v(verdict, confidence):
        return Verdict(verdict, confidence, category, reasons, hist)

    has_history = n >= MIN_HISTORY
    intermittent = has_history and (reruns > 0 or (fails > 0 and transitions >= 2)) and consecutive_prior_fails < 2
    persistent = consecutive_prior_fails >= 2
    new_failure = has_history and fails == 0 and reruns == 0

    # 1. Different error on retry: the test does not fail the same way twice. Not when it has
    #    been failing run after run: a broken page can time out on one attempt and miss an
    #    element on the next; the persistent rules below handle that.
    if retried and not retry_same and not persistent:
        return v(FLAKY, "medium")

    # 2. Infra / login / server-error pages. Something that breaks every run is not a
    #    transient environment problem (e.g. a page that always exceeds the load timeout).
    if category in (INFRA, SESSION) and persistent:
        return v(NEEDS_TRIAGE, "medium")
    if category in (INFRA, SESSION):
        return v(ENVIRONMENT, "high" if cascade_size >= CASCADE_MIN_TESTS else "medium")
    if category == SERVER_ERROR:
        if persistent or (cross_env and retry_same):
            return v(PRODUCT_BUG, "medium")
        return v(ENVIRONMENT, "medium")

    # 3. Errors in test code itself.
    if category == CODE_ERROR:
        return v(TEST_ISSUE, "high" if retry_same else "medium")

    # 4. History says this test flips between pass and fail.
    if intermittent:
        return v(FLAKY, "high" if n >= 8 else "medium")

    # 5. Many tests broken the same way at once and not intermittent: one shared cause
    #    (deploy changed a common page, test data gone, login broken...).
    if cascade_size >= CASCADE_MIN_TESTS and category in (WAIT_TIMEOUT, MISSING_ELEMENT, SETUP, OTHER):
        return v(NEEDS_TRIAGE if not persistent else TEST_ISSUE, "medium")

    # 6. Fails every run lately. An assertion failing two runs in a row (or on another env
    #    too) is the strongest signal of a product change we have.
    # (Retries that failed differently were already ruled flaky; suites without --reruns qualify too.)
    if category == ASSERTION and (consecutive_prior_fails >= 1 or (cross_env and retry_same)):
        return v(PRODUCT_BUG, "high" if (persistent and cross_env) else "medium")
    if persistent:
        if category in (WAIT_TIMEOUT, MISSING_ELEMENT, SETUP, UI_TIMING):
            return v(TEST_ISSUE, "medium")
        return v(NEEDS_TRIAGE, "medium")

    # 7. Pure UI timing errors with nothing pointing at a regression.
    if category == UI_TIMING and not cross_env:
        return v(FLAKY, "medium" if has_history else "low")

    # 8. First failure after a clean history. One failing run is not enough to call a bug:
    #    if it fails again next run, rule 6 flags it.
    if new_failure and retry_same:
        reasons.append("First failure after a clean history; flagged as a product bug if it fails again next run"
                       if category == ASSERTION else "First failure after a clean history")
        return v(NEEDS_TRIAGE, "medium")

    # Not enough evidence either way (no retries and/or no history): say so, don't guess.
    return v(NEEDS_TRIAGE, "low")
