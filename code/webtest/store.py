"""运行产物（run）的落盘与读取。

每次测试运行一个目录：code/runs/<run_id>/
  run.json            运行元信息与进度
  bugs.json           去重后的 Bug 列表
  actions.json        每一步探索动作
  log.txt             运行日志
  screenshots/        新 Bug 首次触发时的截图
  llm/requests/       LLM 提示词（Agent 模式生成）
  llm/responses/      LLM 返回的 JSON 分析
  report.md / report.html  最终报告
"""
from pathlib import Path

from .util import new_run_id, now_iso, read_json, write_json


def runs_root() -> Path:
    return Path(__file__).resolve().parent.parent / "runs"


def run_dir_of(run_id: str, runs_dir=None) -> Path:
    return Path(runs_dir or runs_root()) / run_id


def create_run(runs_dir, target_dir, steps=40, seed=None, headless=True):
    run_id = new_run_id()
    run_dir = Path(runs_dir) / run_id
    for sub in ("screenshots", "llm/requests", "llm/responses"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    run = {
        "id": run_id,
        "created_at": now_iso(),
        "target_dir": str(target_dir),
        "target_name": Path(target_dir).name,
        "target_mode": None,
        "base_url": None,
        "options": {"steps": int(steps), "seed": seed, "headless": bool(headless)},
        "status": "queued",
        "phase": "queued",
        "error": None,
        "report_ready": False,
        "progress": {"step": 0, "total": int(steps), "url": "", "action": "", "bugs": 0},
        "summary": None,
    }
    write_json(run_dir / "run.json", run)
    write_json(run_dir / "bugs.json", [])
    write_json(run_dir / "actions.json", [])
    (run_dir / "log.txt").write_text("", encoding="utf-8")
    return run


def list_runs(runs_dir=None):
    """按时间倒序列出所有运行（给 Web 端左侧历史列表用）。"""
    root = Path(runs_dir or runs_root())
    if not root.exists():
        return []
    out = []
    for d in root.iterdir():
        if not d.is_dir():
            continue
        r = read_json(d / "run.json")
        if not r:
            continue
        bugs = read_json(d / "bugs.json", []) or []
        item = {k: r.get(k) for k in ("id", "created_at", "target_dir", "target_name",
                                      "status", "phase", "progress", "summary", "error")}
        item["bugs"] = len(bugs)
        item["bug_titles"] = [b.get("title_llm") or b.get("title") for b in bugs[:3]]
        item["has_analysis"] = any(b.get("analysis") for b in bugs)
        out.append(item)
    out.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return out


def log_tail(run_dir, n=60) -> str:
    try:
        lines = (Path(run_dir) / "log.txt").read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n:])
    except Exception:
        return ""
