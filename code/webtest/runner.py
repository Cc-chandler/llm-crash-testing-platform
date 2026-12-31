"""一次完整测试运行的编排：起站点 → 探索 → 落盘 → 出报告。"""
import traceback
from pathlib import Path

from . import report, store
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
    try:
        run["status"] = "running"
        run["phase"] = "starting"
        write_json(run_dir / "run.json", run)
        log(f"目标目录：{target_dir}")

        target = start_target(Path(target_dir))
        run["base_url"] = target.base_url
        run["target_name"] = target.name
        run["target_mode"] = target.mode
        run["phase"] = "scanning"
        write_json(run_dir / "run.json", run)
        log(f"目标站点已就绪：{target.base_url}（模式 {target.mode}，根目录 {target.root}）")

        def on_progress(step, total, info):
            prog = {"step": step, "total": total, "action": info.get("action", ""),
                    "url": info.get("url", ""), "bugs": info.get("bugs", 0)}
            run["progress"] = prog
            write_json(run_dir / "run.json", run)
            write_json(run_dir / "bugs.json", collector.bugs)
            log(f"[{step}/{total}] {prog['action']} ｜ {prog['url']} ｜ 已发现 {prog['bugs']} 个 bug")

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
