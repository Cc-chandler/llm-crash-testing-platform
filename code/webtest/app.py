"""WebTest Web 服务：REST API + 静态前端。

端点一览：
  GET  /                              平台页面
  GET  /api/health                    健康检查（含是否配置了 LLM API）
  GET  /api/examples                  内置示例待测目录
  GET  /api/runs                      历史运行
  POST /api/runs                      新建并启动一次测试
  GET  /api/runs/{id}                 运行状态 + bugs + 日志尾部
  GET  /api/runs/{id}/report.html     HTML 报告
  GET  /api/runs/{id}/report.md       Markdown 报告
  GET  /api/runs/{id}/screenshot/{b}  Bug 截图
  GET  /api/runs/{id}/llm/prompt/{b}  单条 Bug 的 LLM 提示词
  POST /api/runs/{id}/llm/prompts     为未分析 Bug 批量生成提示词文件
  POST /api/runs/{id}/llm/response    回填一段 LLM 返回的 JSON
  POST /api/runs/{id}/llm/analyze     用已配置的 OpenAI 兼容 API 批量分析
"""
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, android_engine, llm, report, store
from .runner import execute_run
from .util import read_json, write_json

BASE = Path(__file__).resolve().parent
CODE_DIR = BASE.parent
STATIC_DIR = BASE / "static"
EXAMPLES_DIR = CODE_DIR / "examples"

app = FastAPI(title="WebTest", version=__version__)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

EXAMPLE_DESC = {
    "buggy-todo": "含 4 个已知缺陷的任务清单站（网页）",
    "clean-site": "无缺陷对照站（网页，验证不误报）",
    "android-crashlab": "含 2 个可触发崩溃按钮的 Android 演示应用",
}


# ---------------------------------------------------------------- 运行管理

class RunManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop_events = {}

    def start(self, target_dir, steps, seed, headless):
        run = store.create_run(store.runs_root(), target_dir, steps=steps, seed=seed, headless=headless)
        ev = threading.Event()
        with self._lock:
            self._stop_events[run["id"]] = ev

        def work():
            try:
                execute_run(run["id"], store.runs_root(), target_dir,
                            steps=steps, seed=seed, headless=headless, should_stop=ev.is_set)
            finally:
                with self._lock:
                    self._stop_events.pop(run["id"], None)

        threading.Thread(target=work, name=f"webtest-{run['id']}", daemon=True).start()
        return run

    def cancel(self, run_id):
        with self._lock:
            ev = self._stop_events.get(run_id)
        if ev is None:
            return False
        ev.set()
        return True


manager = RunManager()


def _run_dir_or_404(run_id: str) -> Path:
    d = store.run_dir_of(run_id)
    if not d.is_dir():
        raise HTTPException(status_code=404, detail="找不到该运行记录")
    return d


def _load_run(run_id: str):
    run_dir = _run_dir_or_404(run_id)
    run = read_json(run_dir / "run.json")
    bugs = read_json(run_dir / "bugs.json", []) or []
    if run is None:
        raise HTTPException(status_code=404, detail="运行记录损坏")
    return run_dir, run, bugs


# ---------------------------------------------------------------- 模型

class RunCreate(BaseModel):
    target_dir: str
    steps: int = 40
    seed: int | None = None
    headless: bool = True


class PromptIn(BaseModel):
    bug_id: str | None = None


class ResponseIn(BaseModel):
    bug_id: str
    text: str


class AnalyzeIn(BaseModel):
    bug_id: str | None = None


# ---------------------------------------------------------------- 页面与静态

@app.get("/")
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health():
    st = android_engine.device_info()
    return {"ok": True, "version": __version__, "llm_api": bool(llm.api_config()),
            "device": {"adb": st["adb"], "connected": [d for d in st["devices"] if d["state"] == "device"],
                       "emulator": bool(st["emulator"]), "avd": st["avd"]}}


@app.get("/api/device")
def device():
    st = android_engine.device_info()
    return {"adb": st["adb"], "devices": st["devices"], "emulator": st["emulator"], "avd": st["avd"]}


@app.post("/api/device/start")
def device_start():
    """启动默认 AVD 并等它开机完成（模拟器已开时直接返回）。"""
    st = android_engine.device_info()
    ready = [d for d in st["devices"] if d["state"] == "device"]
    if ready:
        return {"ok": True, "serial": ready[0]["serial"], "already": True}
    if not st["emulator"]:
        raise HTTPException(status_code=400,
                            detail="找不到 emulator.exe：请先安装 Android SDK 的 emulator 与一个 AVD（见 readme「模拟器准备」）。")
    try:
        serial = android_engine.start_emulator(headless=True)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"ok": True, "serial": serial, "already": False}


@app.get("/api/examples")
def examples():
    out = []
    if EXAMPLES_DIR.is_dir():
        for d in sorted(EXAMPLES_DIR.iterdir()):
            if d.is_dir() and ((d / "index.html").is_file() or (d / "webtest.json").is_file()
                               or android_engine.has_apks(d)):
                out.append({"name": d.name, "path": str(d), "desc": EXAMPLE_DESC.get(d.name, "")})
    return out


# ---------------------------------------------------------------- 运行

@app.get("/api/runs")
def list_runs():
    return store.list_runs()


@app.post("/api/runs")
def create_run(body: RunCreate):
    target = body.target_dir.strip().strip('"').strip("'")
    if not target:
        raise HTTPException(status_code=400, detail="请填写待测软件所在目录")
    p = Path(target).expanduser()
    if not p.exists():
        raise HTTPException(status_code=400, detail=f"目录不存在：{p}")
    single_apk = p.is_file() and p.suffix.lower() == ".apk"
    if not p.is_dir() and not single_apk:
        if p.is_file():
            raise HTTPException(status_code=400, detail=(
                f"这是文件，不是目录：{p}。请填它所在的文件夹，或直接填 .apk 文件路径（只支持单个 .apk）。"))
        raise HTTPException(status_code=400, detail=f"不是目录：{p}")
    is_android = single_apk or android_engine.has_apks(p)
    is_web = (not single_apk) and ((p / "index.html").is_file() or (p / "webtest.json").is_file())
    if not is_android and not is_web:
        raise HTTPException(status_code=400,
                            detail="目录里既没有 .apk（Android 应用），也没有 index.html / webtest.json（网页项目）。"
                                   "请把待测 APK 放进该目录，或选择网页项目目录。")
    steps = max(1, min(500, int(body.steps or 40)))
    run = manager.start(str(p.resolve()), steps, body.seed, body.headless)
    return _detail(run["id"])


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return _detail(run_id)


def _detail(run_id: str):
    run_dir, run, bugs = _load_run(run_id)
    run["bugs"] = bugs
    run["log_tail"] = store.log_tail(run_dir, 80)
    run["llm_api"] = bool(llm.api_config())
    run["pending_llm"] = [b["id"] for b in bugs if not b.get("analysis")]
    run["report_ready"] = (run_dir / "report.html").is_file()
    return run


@app.post("/api/runs/{run_id}/cancel")
def cancel_run(run_id: str):
    _run_dir_or_404(run_id)
    return {"ok": manager.cancel(run_id)}


# ---------------------------------------------------------------- 报告

@app.get("/api/runs/{run_id}/report.html")
def report_html(run_id: str):
    run_dir = _run_dir_or_404(run_id)
    f = run_dir / "report.html"
    if not f.is_file():
        raise HTTPException(status_code=404, detail="报告尚未生成")
    return FileResponse(str(f), media_type="text/html; charset=utf-8")


@app.get("/api/runs/{run_id}/report.md")
def report_md(run_id: str):
    run_dir = _run_dir_or_404(run_id)
    f = run_dir / "report.md"
    if not f.is_file():
        raise HTTPException(status_code=404, detail="报告尚未生成")
    return FileResponse(str(f), media_type="text/markdown; charset=utf-8",
                        filename=f"webtest-{run_id}.md")


@app.get("/api/runs/{run_id}/screenshot/{bug_id}")
def screenshot(run_id: str, bug_id: str):
    run_dir = _run_dir_or_404(run_id)
    f = run_dir / "screenshots" / f"{Path(bug_id).name}.png"
    if not f.is_file():
        raise HTTPException(status_code=404, detail="没有截图")
    return FileResponse(str(f), media_type="image/png")


# ---------------------------------------------------------------- LLM 分析

def _ensure_finished(run):
    if run.get("status") not in ("done", "error"):
        raise HTTPException(status_code=409, detail="运行尚未结束，请等待探索完成后再做 LLM 分析")


@app.get("/api/runs/{run_id}/llm/prompt/{bug_id}")
def get_prompt(run_id: str, bug_id: str):
    run_dir, run, bugs = _load_run(run_id)
    bug = next((b for b in bugs if b["id"] == bug_id), None)
    if bug is None:
        raise HTTPException(status_code=404, detail="找不到该 Bug")
    prompt = llm.build_prompt(run, bug)
    f = llm.write_request(run_dir, bug, prompt)
    return {"bug_id": bug_id, "prompt": prompt, "path": str(f)}


@app.post("/api/runs/{run_id}/llm/prompts")
def make_prompts(run_id: str, body: PromptIn):
    run_dir, run, bugs = _load_run(run_id)
    _ensure_finished(run)
    ids = [body.bug_id] if body.bug_id else [b["id"] for b in bugs if not b.get("analysis")]
    items = []
    for bid in ids:
        bug = next((b for b in bugs if b["id"] == bid), None)
        if bug is None:
            continue
        text = llm.build_prompt(run, bug)
        f = llm.write_request(run_dir, bug, text)
        items.append({"bug_id": bid, "prompt": text, "path": str(f)})
    if not items:
        raise HTTPException(status_code=400, detail="没有需要分析的 Bug")
    return {"items": items}


@app.post("/api/runs/{run_id}/llm/response")
def save_response(run_id: str, body: ResponseIn):
    run_dir, run, bugs = _load_run(run_id)
    _ensure_finished(run)
    bug = next((b for b in bugs if b["id"] == body.bug_id), None)
    if bug is None:
        raise HTTPException(status_code=404, detail="找不到该 Bug")
    try:
        llm.apply_analysis(run_dir, bug, body.text)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"解析 LLM 返回失败：{e}")
    write_json(run_dir / "bugs.json", bugs)
    report.write_reports(run_dir, run, bugs)
    return {"ok": True, "bug": bug}


@app.post("/api/runs/{run_id}/llm/analyze")
def analyze_with_api(run_id: str, body: AnalyzeIn):
    run_dir, run, bugs = _load_run(run_id)
    _ensure_finished(run)
    if not llm.api_config():
        raise HTTPException(status_code=400,
                            detail="未配置 LLM API（环境变量 WEBTEST_LLM_API_KEY）。请使用「Agent 模式」：生成提示词 → 把提示词和结果粘贴回来。")
    ids = [body.bug_id] if body.bug_id else [b["id"] for b in bugs if not b.get("analysis")]
    done, errors = [], []
    for bid in ids:
        bug = next((b for b in bugs if b["id"] == bid), None)
        if bug is None:
            continue
        try:
            text = llm.analyze_with_api(llm.build_prompt(run, bug))
            llm.apply_analysis(run_dir, bug, text)
            done.append(bid)
        except Exception as e:  # 单条失败不影响其余
            errors.append({"bug_id": bid, "error": str(e)[:200]})
    write_json(run_dir / "bugs.json", bugs)
    report.write_reports(run_dir, run, bugs)
    return {"analyzed": done, "errors": errors}


@app.exception_handler(HTTPException)
def _http_exc(_request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
