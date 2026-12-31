"""一次完整测试运行的编排：识别目标类型 → 选择引擎 → 落盘 → 出报告。

目标模式（run["target_mode"]）：
  - "android"        目录内有 .apk → AndroidExplorer（adb + uiautomator2，真机/模拟器）
  - "static"/"command" 网页项目（index.html / webtest.json）→ Explorer（Playwright 驱动浏览器）
两套引擎输出同构的 Bug / summary 结构，报告、LLM 提示词、Web 界面共用同一套渲染。
"""
import traceback
from pathlib import Path

from . import report, store
from .android_engine import AndroidExplorer, has_apks
from .bugs import BugCollector
from .explorer import Explorer
from .target import start_target
from .util import now_iso, write_json


def execute_run(run_id, runs_dir, target_dir, steps=40, seed=None, headless=True,
                log_cb=None, should_stop=None):
    """执行一次运行；同步阻塞，CLI 直接调用，Web 端放在后台线程调用。"""
    runs_dir = Path(runs_dir)
    run_dir = runs_dir / run_id
    run = store.read_json(run_dir / "run.json", default=None)
    if run is None:
        raise RuntimeError(f"找不到运行记录：{run_id}")
    log_path = run_dir / "log.txt"

    def log(msg):
        line = f"{now_iso()} {msg}"
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
        if log_cb:
            try:
                log_cb(line)
            except Exception:
                pass

    target = None
    collector = BugCollector()
    is_android = has_apks(target_dir)
    try:
        run["status"] = "running"
        run["phase"] = "starting"
        write_json(run_dir / "run.json", run)
        is_single = str(target_dir).lower().endswith(".apk")
        log(f"待测 APK：{target_dir}" if is_single else f"目标目录：{target_dir}")
        log("检测到 .apk：使用 Android 执行引擎（adb + uiautomator2）" if is_android
            else "未检测到 .apk：使用网页执行引擎（Playwright）")

        def on_progress(step, total, info):
            prog = {"step": step, "total": total, "action": info.get("action", ""),
                    "url": info.get("url", ""), "bugs": info.get("bugs", 0)}
            run["progress"] = prog
            write_json(run_dir / "run.json", run)
            write_json(run_dir / "bugs.json", collector.bugs)
            log(f"[{step}/{total}] {prog['action']} ｜ {prog['url']} ｜ 已发现 {prog['bugs']} 个 bug")

        if is_android:
            run["target_mode"] = "android"
            run["phase"] = "scanning"
            write_json(run_dir / "run.json", run)
            ex = AndroidExplorer(
                target_dir, steps=steps, seed=seed, headless=headless,
                collector=collector, on_progress=on_progress, log=log,
                should_stop=should_stop, screenshot_dir=run_dir / "screenshots",
            )
            summary = ex.run()
            run["device"] = summary.get("device")
            run["android_sdk"] = summary.get("android_sdk")
            run["packages"] = summary.get("packages")
        else:
            target = start_target(Path(target_dir))
            run["base_url"] = target.base_url
            run["target_name"] = target.name
            run["target_mode"] = target.mode
            run["phase"] = "scanning"
            write_json(run_dir / "run.json", run)
            log(f"目标站点已就绪：{target.base_url}（模式 {target.mode}，根目录 {target.root}）")
            ex = Explorer(
                target.base_url, steps=steps, seed=seed, headless=headless,
                collector=collector, on_progress=on_progress, log=log,
                should_stop=should_stop, screenshot_dir=run_dir / "screenshots",
            )
            summary = ex.run()

        write_json(run_dir / "actions.json", ex.actions)
        run["summary"] = summary
        run["progress"] = {"step": summary.get("steps_done", steps), "total": steps,
                           "action": "完成", "url": "", "bugs": len(collector.bugs)}
        run["status"] = "done"
        run["phase"] = "done"
        if is_android:
            log(f"探索完成：步数 {summary.get('steps_done')}，应用 {len(summary.get('packages') or [])} 个，"
                f"耗时 {summary.get('elapsed_sec')} 秒，发现 Bug {summary.get('bugs_found')} 个")
        else:
            log(f"探索完成：步数 {summary.get('steps_done')}，访问页面 {len(summary.get('urls_visited') or [])} 个，"
                f"耗时 {summary.get('elapsed_sec')} 秒，发现 Bug {summary.get('bugs_found')} 个")
    except Exception as e:
        run["status"] = "error"
        run["phase"] = "error"
        run["error"] = f"{type(e).__name__}: {e}"
        log("运行失败：" + run["error"])
        log(traceback.format_exc())
    finally:
        if target is not None:
            try:
                target.stop()
            except Exception:
                pass
        write_json(run_dir / "bugs.json", collector.bugs)
        try:
            report.write_reports(run_dir, run, collector.bugs)
            run["report_ready"] = True
        except Exception as e:
            log("生成报告失败：" + str(e))
        write_json(run_dir / "run.json", run)
    return run, collector.bugs
