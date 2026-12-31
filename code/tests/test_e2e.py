"""端到端：真实启动 Chrome 对示例站点做探索，验证捕获、去重与报告。"""
import json
from pathlib import Path

import pytest

from webtest import store
from webtest.runner import execute_run

CODE_DIR = Path(__file__).resolve().parents[1]
BUGGY = CODE_DIR / "examples" / "buggy-todo"
CLEAN = CODE_DIR / "examples" / "clean-site"


def _run(tmp_path, target, steps, seed):
    run = store.create_run(tmp_path, str(target), steps=steps, seed=seed, headless=True)
    run, bugs = execute_run(run["id"], tmp_path, str(target), steps=steps, seed=seed, headless=True)
    return run, bugs, tmp_path / run["id"]


@pytest.fixture(scope="module")
def buggy_result(tmp_path_factory):
    d = tmp_path_factory.mktemp("runs")
    return _run(d, BUGGY, steps=40, seed=2026)


def test_buggy_site_run_completes(buggy_result):
    run, bugs, run_dir = buggy_result
    assert run["status"] == "done", run.get("error")
    assert run["summary"]["steps_done"] == 40
    assert run["report_ready"] is True
    assert (run_dir / "report.md").is_file()
    assert (run_dir / "report.html").is_file()


def test_buggy_site_catches_all_four_planted_bugs(buggy_result):
    _, bugs, _ = buggy_result
    assert len(bugs) == 4
    kinds = sorted(b["kind"] for b in bugs)
    assert kinds.count("js_error") == 3
    assert kinds.count("console_error") == 1
    titles = " ".join(b["title"] for b in bugs)
    assert "reading 'focus'" in titles
    assert "reading 'text'" in titles
    assert "reading 'length'" in titles
    assert "SyncService" in titles
    # 每次触发都计数、去重后不会出现重复编号
    assert len({b["signature"] for b in bugs}) == 4
    assert sum(b["count"] for b in bugs) >= 4


def test_bug_contains_evidence(buggy_result):
    _, bugs, _ = buggy_result
    for b in bugs:
        assert b["message"]
        assert b["url"].startswith("http://127.0.0.1:")
        assert b["id"].startswith("BUG-")
        assert isinstance(b["trail"], list) and len(b["trail"]) >= 1
    focus_bug = next(b for b in bugs if "reading 'focus'" in b["title"])
    assert focus_bug["stack"], "pageerror 应带堆栈"
    assert "app.js" in focus_bug["stack"]
    assert any("添加" in s or "new-todo" in s for s in focus_bug["trail"])


def test_report_mentions_each_bug(buggy_result):
    _, bugs, run_dir = buggy_result
    md = (run_dir / "report.md").read_text(encoding="utf-8")
    html = (run_dir / "report.html").read_text(encoding="utf-8")
    for b in bugs:
        assert b["id"] in md and b["id"] in html
    assert "复现步骤" in md
    assert "LLM 根因分析" in md


def test_clean_site_reports_no_bug(tmp_path):
    run, bugs, run_dir = _run(tmp_path, CLEAN, steps=12, seed=1)
    assert run["status"] == "done", run.get("error")
    assert bugs == []
    assert "未捕获到运行时错误" in (run_dir / "report.md").read_text(encoding="utf-8")


def test_bad_target_marks_run_error(tmp_path):
    run = store.create_run(tmp_path, str(tmp_path / "nope"), steps=5, seed=1, headless=True)
    run, bugs = execute_run(run["id"], tmp_path, str(tmp_path / "nope"), steps=5, seed=1, headless=True)
    assert run["status"] == "error"
    assert "目录不存在" in run["error"]
    assert bugs == []
