import json
import sys
import urllib.request
from pathlib import Path

import pytest

from webtest.target import TargetError, find_static_root, start_target

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=5) as r:
        assert r.status == 200
        return r.read().decode("utf-8", errors="replace")


def test_find_static_root_root_and_dist(tmp_path):
    (tmp_path / "index.html").write_text("ok", encoding="utf-8")
    assert find_static_root(tmp_path) == tmp_path.resolve()

    proj = tmp_path / "proj"
    (proj / "dist").mkdir(parents=True)
    (proj / "dist" / "index.html").write_text("ok", encoding="utf-8")
    assert find_static_root(proj) == (proj / "dist").resolve()

    empty = tmp_path / "empty"
    empty.mkdir()
    assert find_static_root(empty) is None


def test_start_target_missing_dir_raises(tmp_path):
    with pytest.raises(TargetError):
        start_target(tmp_path / "not-exist")


def test_start_target_without_index_raises(tmp_path):
    with pytest.raises(TargetError) as ei:
        start_target(tmp_path)
    assert "index.html" in str(ei.value)


def test_start_static_target_serves_example():
    srv = start_target(EXAMPLES / "buggy-todo")
    try:
        assert srv.mode == "static"
        assert srv.base_url.startswith("http://127.0.0.1:")
        html = _get(srv.base_url)
        assert "BuggyTodo" in html
        assert _get(srv.base_url + "about.html").find("关于 BuggyTodo") >= 0
    finally:
        srv.stop()


def test_start_command_target_with_webtest_json(tmp_path):
    (tmp_path / "index.html").write_text("<h1>cmd target</h1>", encoding="utf-8")
    (tmp_path / "webtest.json").write_text(json.dumps({
        "command": [sys.executable, "-m", "http.server", "{port}", "--bind", "127.0.0.1"],
        "startup_timeout": 20,
    }), encoding="utf-8")
    srv = start_target(tmp_path, log_path=tmp_path / "srv.log")
    try:
        assert srv.mode == "command"
        assert "cmd target" in _get(srv.base_url)
    finally:
        srv.stop()


def test_webtest_json_without_port_raises(tmp_path):
    (tmp_path / "index.html").write_text("x", encoding="utf-8")
    (tmp_path / "webtest.json").write_text(json.dumps({
        "command": [sys.executable, "-m", "http.server"]
    }), encoding="utf-8")
    with pytest.raises(TargetError) as ei:
        start_target(tmp_path)
    assert "port" in str(ei.value)
