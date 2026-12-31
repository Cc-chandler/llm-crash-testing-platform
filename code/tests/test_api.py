"""Web API 测试：用 FastAPI TestClient，不占用真实端口。"""
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from webtest import store
from webtest.app import app

CODE_DIR = Path(__file__).resolve().parents[1]
CLEAN = CODE_DIR / "examples" / "clean-site"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # 把运行产物隔离到临时目录，避免污染真实 runs/
    monkeypatch.setattr(store, "runs_root", lambda: tmp_path)
    return TestClient(app)


def test_index_and_health(client):
    r = client.get("/")
    assert r.status_code == 200 and "WebTest" in r.text
    h = client.get("/api/health").json()
    assert h["ok"] is True
    assert "llm_api" in h


def test_examples_listed(client):
    names = [e["name"] for e in client.get("/api/examples").json()]
    assert "buggy-todo" in names and "clean-site" in names


def test_create_run_rejects_missing_dir(client, tmp_path):
    r = client.post("/api/runs", json={"target_dir": str(tmp_path / "nope"), "steps": 5})
    assert r.status_code == 400
    assert "目录不存在" in r.json()["detail"]

    r = client.post("/api/runs", json={"target_dir": "   "})
    assert r.status_code == 400


def test_run_clean_site_via_api(client):
    r = client.post("/api/runs", json={"target_dir": str(CLEAN), "steps": 4, "seed": 3})
    assert r.status_code == 200
    run_id = r.json()["id"]

    detail = None
    for _ in range(120):
        detail = client.get(f"/api/runs/{run_id}").json()
        if detail["status"] in ("done", "error"):
            break
        time.sleep(0.5)
    assert detail is not None and detail["status"] == "done", detail and detail.get("error")
    assert detail["bugs"] == []
    assert detail["report_ready"] is True
    assert client.get(f"/api/runs/{run_id}/report.html").status_code == 200
    assert "WebTest" in client.get(f"/api/runs/{run_id}/report.html").text
    assert client.get(f"/api/runs/{run_id}/report.md").status_code == 200

    runs = client.get("/api/runs").json()
    assert any(x["id"] == run_id for x in runs)


def test_llm_agent_loop_endpoints(client, tmp_path):
    """构造一个已完成的运行，走通：取提示词 → 回填 JSON → 报告更新。"""
    run = store.create_run(store.runs_root(), "D:/demo/buggy-todo", steps=10, seed=1, headless=True)
    run_dir = store.run_dir_of(run["id"])
    bug = {
        "id": "BUG-001", "signature": "abc123", "kind": "js_error", "kind_label": "未捕获异常",
        "title": "TypeError: x", "title_llm": None, "message": "TypeError: x", "stack": "",
        "url": "http://127.0.0.1:1/", "page_title": "t", "step": 2, "count": 1,
        "severity": "high", "severity_source": "default", "trail": ["点击 button#a"],
        "occurrences": [], "screenshot": None, "analysis": None, "extra": {},
    }
    run.update({"status": "done", "phase": "done", "base_url": "http://127.0.0.1:1/"})
    (run_dir / "bugs.json").write_text(json.dumps([bug], ensure_ascii=False), encoding="utf-8")
    (run_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")

    p = client.get(f"/api/runs/{run['id']}/llm/prompt/BUG-001").json()
    assert "BUG-001" in p["prompt"]
    assert Path(p["path"]).is_file()

    bad = client.post(f"/api/runs/{run['id']}/llm/response",
                      json={"bug_id": "BUG-001", "text": "不是 JSON"})
    assert bad.status_code == 400

    good = client.post(f"/api/runs/{run['id']}/llm/response", json={
        "bug_id": "BUG-001",
        "text": '{"title": "空指针", "severity": "low", "root_cause": "因为 x 是 null", '
                '"reproduction_steps": ["点一下"], "suggested_fix": "判空"}',
    })
    assert good.status_code == 200
    saved = json.loads((run_dir / "bugs.json").read_text(encoding="utf-8"))[0]
    assert saved["analysis"]["root_cause"] == "因为 x 是 null"
    assert saved["severity"] == "low"
    md = (run_dir / "report.md").read_text(encoding="utf-8")
    assert "因为 x 是 null" in md
    assert (run_dir / "llm" / "responses" / "BUG-001.json").is_file()

    # 再次批量生成提示词：已分析的 Bug 不应再出现
    r = client.post(f"/api/runs/{run['id']}/llm/prompts", json={})
    assert r.status_code == 400

    # 未配置 API 时，analyze 给出明确提示
    an = client.post(f"/api/runs/{run['id']}/llm/analyze", json={})
    assert an.status_code == 400
    assert "WEBTEST_LLM_API_KEY" in an.json()["detail"]
