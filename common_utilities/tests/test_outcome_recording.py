"""The per-test recorder in fixtures.py, run in a real pytest session (pytester)."""
import json

pytest_plugins = ["pytester"]


def test_records_failed_retried_skipped_and_collected(pytester):
    pytester.makeconftest("""
from common_utilities.fixtures import (pytest_runtest_logreport, pytest_collection_finish,
                                       write_run_summary_json)
def pytest_sessionfinish(session, exitstatus):
    tr = session.config.pluginmanager.get_plugin("terminalreporter")
    write_run_summary_json({k: len(tr.stats.get(k, [])) for k in ("passed", "failed", "skipped", "error")},
                           output_path="summary.json")
""")
    pytester.makepyfile(test_x="""
import pytest
from pathlib import Path
def test_ok(): pass
def test_fail(): assert 1 == 2
@pytest.mark.skip(reason="not here")
def test_skip(): pass
@pytest.mark.xfail(reason="known")
def test_known_bug(): assert False
def test_flaky():
    m = Path("marker")
    if not m.exists():
        m.write_text("x"); raise TimeoutError("first")
""")
    pytester.runpytest("-p", "no:html", "-p", "no:seleniumbase", "-p", "no:playwright", "-p", "rerunfailures", "--reruns", "1")
    s = json.loads((pytester.path / "summary.json").read_text())
    by = {t["id"].split("::")[-1]: t for t in s["tests"]}
    assert by["test_fail"]["outcome"] == "failed" and by["test_fail"]["attempts"] == 2
    assert by["test_flaky"]["outcome"] == "passed" and by["test_flaky"]["attempts"] == 2
    assert by["test_skip"]["outcome"] == "skipped"
    assert "test_ok" not in by
    assert s["collected"] == 5 and s["results"] == 5 and s["tests_truncated"] is False
