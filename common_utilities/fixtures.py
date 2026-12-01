from datetime import datetime

import pytest
from py.xml import html

from selenium import webdriver
from selenium.common import TimeoutException, WebDriverException

from common_utilities.path_settings import PathSettings
from datetime import datetime, timezone
from pathlib import Path
from common_utilities.hq_login.login_page import LoginPage
import base64
import ast
import json
import os
import time

""""This file provides fixture functions for driver initialization"""

global driver
from collections import OrderedDict

failed_items = OrderedDict()

LOGIN_PAGE_LOAD_TIMEOUT = 120  # seconds
DEFAULT_PAGE_LOAD_TIMEOUT = 300  # Chrome/Selenium default
LOGIN_RETRY_DELAY = 15  # seconds


@pytest.fixture(scope="module", autouse=True)
def driver(settings, browser):
    web_driver = None
    chrome_options = webdriver.ChromeOptions()
    firefox_options = webdriver.FirefoxOptions()
    if settings.get("CI") == "true":
        if browser == "chrome":
            # chrome_options.add_argument('--no-sandbox')
            # chrome_options.add_argument('disable-extensions')
            # chrome_options.add_argument('--safebrowsing-disable-download-protection')
            # chrome_options.add_argument('--safebrowsing-disable-extension-blacklist')
            # chrome_options.add_argument('window-size=1920,1080')
            # chrome_options.add_argument("--disable-setuid-sandbox")
            # chrome_options.add_argument('--start-maximized')
            # chrome_options.add_argument('--disable-dev-shm-usage')
            # chrome_options.add_argument('--headless')
            # chrome_options.add_argument("--disable-notifications")
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--headless=new')  # or '--headless=chrome' for newer versions
            chrome_options.add_argument('--disable-notifications')
            chrome_options.add_argument('--disable-extensions')
            chrome_options.add_argument('--safebrowsing-disable-download-protection')
            chrome_options.add_argument('--safebrowsing-disable-extension-blacklist')
            chrome_options.add_argument('--window-size=1920,1080')  # sets consistent resolution
            chrome_options.add_argument('--force-device-scale-factor=1')  # fixes zoom/dpi issues

            chrome_options.add_experimental_option("prefs", {
                "download.default_directory": str(PathSettings.DOWNLOAD_PATH),
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "safebrowsing.enabled": True,
                "safebrowsing.disable_download_protection": True}
                                                   )
        elif browser == "firefox":
            firefox_options.add_argument('--headless')
            firefox_options.add_argument('--no-sandbox')
            firefox_options.add_argument('disable-extensions')
            firefox_options.add_argument('--safebrowsing-disable-download-protection')
            firefox_options.add_argument('--safebrowsing-disable-extension-blacklist')
            firefox_options.add_argument('window-size=1920,1080')
            firefox_options.add_argument("--disable-setuid-sandbox")
            firefox_options.add_argument('--start-maximized')
            firefox_options.add_argument('--disable-dev-shm-usage')
            firefox_options.add_argument('--headless')
            firefox_options.add_argument("--disable-notifications")
            firefox_options.set_preference("browser.download.dir", str(PathSettings.DOWNLOAD_PATH))
            firefox_options.set_preference("browser.helperApps.neverAsk.saveToDisk",
                                           "application/vnd.ms-excel,application/octet-stream,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                                           )
            firefox_options.set_preference("pdfjs.disabled", True)
            firefox_options.set_preference("browser.download.manager.showWhenStarting", False)
            firefox_options.set_preference("browser.download.panel.shown", False)
            firefox_options.set_preference("security.mixed_content.block_active_content", False
                                           )  # allow mixed content if needed
    # A hung login page (e.g. "Timed out receiving message from renderer") used to
    # leak the Chrome process and fail every test in the module. Quit the broken
    # browser and retry once with a fresh one; cap the login page load so a hang
    # costs LOGIN_PAGE_LOAD_TIMEOUT seconds instead of Chrome's 300 s default.
    login_attempts = 2
    for attempt in range(1, login_attempts + 1):
        if browser == "chrome":
            web_driver = webdriver.Chrome(options=chrome_options)
            print("Chrome version:", web_driver.capabilities['browserVersion'])
        elif browser == "firefox":
            web_driver = webdriver.Firefox(options=firefox_options)
        else:
            raise ValueError(f"Provide valid browser, got: {browser}")
        try:
            web_driver.set_page_load_timeout(LOGIN_PAGE_LOAD_TIMEOUT)
            login = LoginPage(web_driver, settings["url"])
            login.login(settings["login_username"], settings["login_password"])
            web_driver.set_page_load_timeout(DEFAULT_PAGE_LOAD_TIMEOUT)
            break
        except (TimeoutException, WebDriverException) as e:
            print(f"[WARN] Login attempt {attempt}/{login_attempts} failed: {type(e).__name__}: {e.msg if hasattr(e, 'msg') else e}")
            try:
                web_driver.quit()
            except WebDriverException as quit_error:
                print(f"[WARN] Could not quit the browser after the failed login: {quit_error}")
            if attempt == login_attempts:
                raise
            time.sleep(LOGIN_RETRY_DELAY)
    yield web_driver
    web_driver.quit()


def pytest_addoption(parser):
    """CLI args which can be used to run the tests with specified values."""
    parser.addoption("--browser", action="store", default='chrome', choices=['chrome', 'firefox'],
                     help='Your choice of browser to run tests.'
                     )
    parser.addoption("--appsite", action="store", choices=['CO', 'NY'],
                     help='Your choice of app site.'
                     )


@pytest.fixture(scope="module")
def browser(request):
    """Pytest fixture for browser"""
    return request.config.getoption("--browser")


@pytest.fixture(scope="session")
def appsite(pytestconfig):
    """Pytest fixture for app site"""
    return pytestconfig.getoption("--appsite")


@pytest.hookimpl(optionalhook=True)
def pytest_html_results_table_header(cells):
    # <th class="sortable result initial-sort asc inactive" col="result"><div class="sort-icon">vvv</div>Result</th>
    cells.insert(1, html.th('Tags', class_="sortable", col="tags"))
    cells.pop()


@pytest.hookimpl(optionalhook=True)
def pytest_html_results_table_row(report, cells):
    cells.insert(1, html.td(getattr(report, 'tags', '')))
    cells.pop()


def _capture_page_context(driver):
    try:
        return (driver.current_url or "")[:300], (driver.title or "")[:150]
    except Exception:
        return "", ""


# ---------------------------------------------------------------------------
# Per-test outcomes for the AI failure analyst.
# Registered as a hook in every conftest that does `from common_utilities.fixtures import *`.
# Under xdist this runs on the controller, which receives every worker report.
# Only tests that failed at least once (failed, errored, or passed on rerun) or were skipped
# are kept, so the run summary stays small. A test missing from the list passed; the analyst
# only relies on that for complete runs (collected == results, list not truncated).
# ---------------------------------------------------------------------------
_TEST_OUTCOMES = {}
_COLLECTED = {"count": None}
_WITH_RESULT = set()  # tests that reported at least one non-rerun phase
TEST_OUTCOMES_LIMIT = 300
_SESSION_START = time.time()  # module is imported when the suite's conftest loads


def _crash_signature(report):
    """One line describing where/why a report failed: 'path:line: Exception: message'."""
    crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)
    if crash is not None:
        message = (crash.message or "").strip().splitlines()
        first = message[0] if message else ""
        return f"{Path(str(crash.path)).name}:{crash.lineno}: {first}"[:300]
    text = getattr(report, "longreprtext", "") or ""
    lines = [l for l in text.strip().splitlines() if l.strip()]
    return (lines[-1] if lines else "")[:300]


def pytest_runtest_logreport(report):
    try:
        outcome = getattr(report, "outcome", "")
        if outcome != "rerun":
            _WITH_RESULT.add(report.nodeid)
        if report.skipped and not hasattr(report, "wasxfail") and report.nodeid not in _TEST_OUTCOMES:
            _TEST_OUTCOMES[report.nodeid] = {"id": report.nodeid, "outcome": "skipped", "attempts": 1, "errors": []}
            return
        failed_phase = outcome == "rerun" or report.failed
        rec = _TEST_OUTCOMES.get(report.nodeid)
        if rec is None and not failed_phase:
            return
        if rec is None:
            rec = _TEST_OUTCOMES[report.nodeid] = {
                "id": report.nodeid, "outcome": "passed", "attempts": 1, "errors": []
                }
        if outcome == "rerun":
            rec["attempts"] += 1
            rec["errors"].append(_crash_signature(report))
        elif report.failed:
            if rec["outcome"] == "passed":
                rec["outcome"] = "failed" if report.when == "call" else "error"
            rec["errors"].append(_crash_signature(report))
            if getattr(report, "page_url", ""):
                rec["page_url"] = report.page_url
                rec["page_title"] = getattr(report, "page_title", "")
    except Exception as e:
        print(f"[WARN] outcome recording failed (ignored): {type(e).__name__}: {e}")


def collected_test_outcomes(limit=TEST_OUTCOMES_LIMIT):
    """Tests that failed at least once or were skipped this session, failures first.
    outcome 'passed' + attempts > 1 = passed only on retry."""
    order = {"failed": 0, "error": 0, "passed": 1, "skipped": 2}
    return sorted(_TEST_OUTCOMES.values(), key=lambda r: order.get(r["outcome"], 3))[:limit]


def pytest_collection_finish(session):
    # Without xdist: the session collected the tests itself.
    _COLLECTED["count"] = max(_COLLECTED["count"] or 0, len(session.items))


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_node_collection_finished(node, ids):
    # With xdist the controller collects nothing; every worker reports the full id list.
    _COLLECTED["count"] = max(_COLLECTED["count"] or 0, len(ids))


def _capture_screenshot(driver):
    if not driver:
        return None
    try:
        # quick health check; fails fast if renderer is dead
        driver.execute_script("return 1")
        png = driver.get_screenshot_as_png()
        return base64.b64encode(png).decode("utf-8")
    except (TimeoutException, WebDriverException, Exception) as e:
        print(f"[WARN] Screenshot capture failed (ignored): {type(e).__name__}: {e}")
        return None


# @pytest.hookimpl(hookwrapper=True)
# def pytest_runtest_makereport(item):
#     pytest_html = item.config.pluginmanager.getplugin("html")
#     outcome = yield
#     report = outcome.get_result()
#     tags = ", ".join([m.name for m in item.iter_markers() if m.name != 'run'])
#     extra = getattr(report, 'extra', [])
#
#     if report.when == "call" or report.when == "teardown":
#         xfail = hasattr(report, 'wasxfail')
#         if (report.skipped and xfail) or (report.failed and not xfail):
#             print("reports skipped or failed")
#             file_name = report.nodeid.replace("::", "_") + ".png"
#             driver = item.funcargs.get("driver")
#             screen_img = _capture_screenshot(driver)
#
#             if screen_img:  # only attach if we actually got one
#                 html = (
#                         '<div><img src="data:image/png;base64,%s" alt="screenshot" '
#                         'style="width:600px;height:300px;" onclick="window.open(this.src)" align="right"/></div>'
#                         % screen_img
#                 )
#                 extra.append(pytest_html.extras.html(html))
#             else:
#                 extra.append(pytest_html.extras.html(
#                     "<div><em>[WARN] Screenshot unavailable (browser unresponsive)</em></div>"
#                     )
#                     )
#         report.extra = extra
#         report.tags = tags

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item):
    pytest_html = item.config.pluginmanager.getplugin("html")
    outcome = yield
    report = outcome.get_result()

    try:
        report.tags = ", ".join([m.name for m in item.iter_markers() if m.name != "run"])
        extra = getattr(report, "extra", [])

        # Skip intermediate rerun attempts (rerunfailures)
        if getattr(report, "outcome", None) == "rerun":
            report.extra = extra
            return

        # pytest-html reliably shows extras for CALL
        if report.when == "call":
            xfail = hasattr(report, "wasxfail")
            is_problem = (report.failed and not xfail) or (report.skipped and xfail)

            if is_problem:
                driver = item.funcargs.get("driver")
                screen_img = _capture_screenshot(driver)  # your SAFE helper
                if screen_img:
                    # Browser answered, so URL/title are cheap. The failure analyst uses them
                    # to spot login redirects and server error pages.
                    report.page_url, report.page_title = _capture_page_context(driver)

                if pytest_html and screen_img:
                    extra.append(pytest_html.extras.image(screen_img, mime_type="image/png", extension="png"))
                elif pytest_html:
                    extra.append(pytest_html.extras.html(
                        "<div><em>[WARN] Screenshot unavailable (browser unresponsive)</em></div>"
                        )
                        )

        report.extra = extra

    except Exception as e:
        print(f"[WARN] pytest_runtest_makereport failed (ignored): {type(e).__name__}: {e}")
        report.extra = getattr(report, "extra", [])


# def pytest_sessionfinish(session, exitstatus):
#     if not failed_items:
#         return
#
#     seen = set()
#     lines = []
#     for nodeid, item in failed_items.items():
#         if nodeid in seen:
#             continue
#         seen.add(nodeid)
#
#         try:
#             doc = item.function.__doc__ or "No reproduction steps provided."
#         except AttributeError:
#             doc = "No docstring available (non-function test case)"
#         lines.append(f"Test: {nodeid}\nRepro Steps:\n{doc.strip()}\n\n---")
#
#     with open("jira_ticket_body.txt", "w", encoding="utf-8") as f:
#         f.write(f"🔥 Automated Failure Report - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
#         f.write("\n".join(lines) if lines else "✅ All tests passed.")
#
def check_if_any_test_failed(json_path="final_failures.json") -> bool:
    """
    Returns True if any test has outcome 'failed' in the JSON report.
    """
    try:
        with open(json_path, "r") as f:
            data = json.load(f)
        return any(t.get("outcome") == "failed" for t in data.get("tests", []))
    except Exception as e:
        print(f"Error checking failures: {e}")
        return False


def generate_jira_summary_from_json_report(json_path="final_failures.json", output_path="jira_ticket_body.html"):
    """
    Extracts failed test cases from JSON report and gathers their docstrings for Jira summary in HTML format.
    """
    json_file = Path(json_path)
    if not json_file.exists():
        print(f"JSON report {json_path} not found.")
        return

    with open(json_file, "r") as f:
        report_data = json.load(f)

    failures = [
        test for test in report_data.get("tests", [])
        if test.get("outcome") == "failed"
        ]

    seen = set()
    unique_failures = []
    for test in failures:
        if test["nodeid"] not in seen:
            unique_failures.append(test)
            seen.add(test["nodeid"])

    def extract_docstring_from_file(nodeid):
        parts = nodeid.split("::")
        if not parts:
            return "Could not parse nodeid"

        filepath = parts[0]
        test_func = parts[-1]

        try:
            full_path = Path(filepath).resolve()
            with open(full_path, "r") as f:
                parsed = ast.parse(f.read())
                for node in ast.walk(parsed):
                    if isinstance(node, ast.FunctionDef) and node.name == test_func:
                        return ast.get_docstring(node) or "Not documented."
        except Exception as e:
            return f"Error reading docstring: {e}"

        return "Docstring not found."

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("<html><body style='font-family:Arial,sans-serif;'>\n")
        if not unique_failures:
            f.write("<p>✅ All testcases passed.</p>\n")
        else:
            f.write(
                f"<h2 style='color:red;'>🚨 Failed Test Cases with Reproducible Steps ({datetime.now().strftime('%Y-%m-%d %H:%M')})</h2>\n"
                )
            for test in unique_failures:
                doc = extract_docstring_from_file(test["nodeid"])
                f.write(f"<b>Test:</b> {test['nodeid']}<br>\n")
                f.write(f"<b>Repro Steps:</b><br>\n")
                f.write(f"{doc.strip().replace('\n', '<br>')}<br><hr>\n")
        f.write("</body></html>\n")

    print(f"Jira summary written to {output_path}")

def write_run_summary_json(
            stats: dict,
            output_path: str = "metrics_out/run_summary.json",
            *,
            suite_name: str | None = None,
            env_name: str | None = None,
            trigger_type: str | None = None,
            ):
        """
        Writes a single JSON summary for dashboards/collector pipelines.

        stats example:
          {"passed": 10, "failed": 1, "skipped": 2, "error": 0, "xfail": 0, "reruns": 3}
        """
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        # Prefer explicit env vars; fallback to your existing DIMAGIQA_ENV usage
        env = env_name or os.environ.get("DIMAGIQA_ENV") or os.environ.get("ENV") or "unknown_env"

        # For suite name: prefer env var so every workflow can set it
        suite = suite_name or os.environ.get("SUITE_NAME") or os.environ.get("GITHUB_WORKFLOW") or "unknown_suite"

        trigger = trigger_type or os.environ.get("TRIGGER_TYPE") or "unknown_trigger"

        passed = int(stats.get("passed", 0))
        failed = int(stats.get("failed", 0))
        skipped = int(stats.get("skipped", 0))
        error = int(stats.get("error", 0))
        xfail = int(stats.get("xfail", 0))
        xpassed = int(stats.get("xpassed", 0)) if "xpassed" in stats else 0
        reruns = int(stats.get("reruns", 0))

        # Total = final executed outcomes (reruns are tracked separately)
        total = passed + failed + skipped + error + xfail + xpassed
        status = "pass" if (failed == 0 and error == 0) else "fail"

        # GitHub run URL (set by Actions automatically)
        run_id = os.environ.get("GITHUB_RUN_ID", "")
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        server_url = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        run_url = f"{server_url}/{repo}/actions/runs/{run_id}" if (repo and run_id) else ""

        payload = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "suite": suite,
            "env": env,
            "trigger": trigger,
            "status": status,
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "error": error,
            "xfail": xfail,
            "xpassed": xpassed,
            "rerun_count": reruns,
            "duration_s": round(time.time() - _SESSION_START),
            "github": {
                "run_id": run_id,
                "run_url": run_url,
                "workflow": os.environ.get("GITHUB_WORKFLOW", ""),
                "sha": os.environ.get("GITHUB_SHA", ""),
                "ref": os.environ.get("GITHUB_REF_NAME", ""),
                "actor": os.environ.get("GITHUB_ACTOR", ""),
                },
            "links": {
                # The collector/dashboard can use these artifact names consistently
                "pytest_html_artifact": os.environ.get("PYTEST_HTML_ARTIFACT", "pytest-html-report"),
                "charts_dir": os.environ.get("CHARTS_DIR", "slack_charts"),
                },
            # Per-test detail for tests that failed at least once (read by ai_failure_analyst
            # from metrics/runs.jsonl to tell flaky tests from consistent failures).
            "tests": collected_test_outcomes(),
            "tests_truncated": len(_TEST_OUTCOMES) > TEST_OUTCOMES_LIMIT,
            "collected": _COLLECTED["count"],
            # Counted here rather than from the suite's stats: those miss xfailed tests.
            "results": len(_WITH_RESULT),
            }

        out.write_text(json.dumps(payload) + "\n", encoding="utf-8")
        print(f"✅ Run summary written: {out}")
