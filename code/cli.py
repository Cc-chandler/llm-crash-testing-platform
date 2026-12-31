"""WebTest 命令行入口（不启动 Web 界面也能完成一次完整测试）。

用法（在仓库根目录执行）：
  python code/cli.py run code/examples/buggy-todo --steps 40 --seed 2026
  python code/cli.py run D:\\my-web-app --steps 60
  python code/cli.py list
  python code/cli.py prompts <run_id>            # 为未分析的 Bug 生成 LLM 提示词
  python code/cli.py apply <run_id> <BUG-001> <resp.json>   # 回填大模型返回的 JSON
  python code/cli.py report <run_id>             # 重新渲染报告
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from webtest import llm, report, store  # noqa: E402
from webtest.runner import execute_run  # noqa: E402
from webtest.util import read_json, write_json  # noqa: E402

EXAMPLES = Path(__file__).resolve().parent / "examples"


def _print_bugs(bugs):
    if not bugs:
        print("  未发现 Bug。")
        return
    print(f"  {'编号':<8} {'类型':<10} {'严重性':<4} {'次数':<4} 标题")
    for b in bugs:
        title = b.get("title_llm") or b.get("title")
        print(f"  {b['id']:<8} {b['kind_label']:<10} {b.get('severity',''):<6} {b.get('count',1):<4} {title[:70]}")


def cmd_run(args):
    target = Path(args.target).expanduser().resolve()
    run = store.create_run(store.runs_root(), target, steps=args.steps, seed=args.seed,
                           headless=not args.headed)
    run_id = run["id"]
    print(f"运行编号：{run_id}\n待测目录：{target}\n")
    run, bugs = execute_run(run_id, store.runs_root(), target, steps=args.steps,
                            seed=args.seed, headless=not args.headed, log_cb=print)
    print("\n======== 结果 ========")
    print(f"状态：{run['status']}  耗时：{(run.get('summary') or {}).get('elapsed_sec', '?')} 秒")
    if run.get("error"):
        print("错误：" + run["error"])
    _print_bugs(bugs)
    print(f"\n报告：{store.run_dir_of(run_id) / 'report.html'}")
    return 0 if run["status"] == "done" else 1


def cmd_list(args):
    runs = store.list_runs()
    if not runs:
        print("还没有运行记录。")
        return 0
    for r in runs:
        print(f"{r['id']}  {r.get('status',''):<7}  bugs={r['bugs']:<3}  {r.get('target_name',''):<16} {r.get('created_at','')}")
    return 0


def cmd_prompts(args):
    run_dir = store.run_dir_of(args.run_id)
    run = read_json(run_dir / "run.json")
    if not run:
        print("找不到运行记录：" + args.run_id)
        return 1
    bugs = read_json(run_dir / "bugs.json", []) or []
    ids = [args.bug_id] if args.bug_id else [b["id"] for b in bugs if not b.get("analysis")]
    if not ids:
        print("所有 Bug 都已有分析结果。")
        return 0
    for bid in ids:
        bug = next((b for b in bugs if b["id"] == bid), None)
        if not bug:
            print("找不到 Bug：" + bid)
            continue
        text = llm.build_prompt(run, bug)
        path = llm.write_request(run_dir, bug, text)
        print(f"已生成提示词：{path}")
        if args.print:
            print("-" * 60)
            print(text)
    return 0


def cmd_apply(args):
    run_dir = store.run_dir_of(args.run_id)
    bugs = read_json(run_dir / "bugs.json", []) or []
    bug = next((b for b in bugs if b["id"] == args.bug_id), None)
    if not bug:
        print("找不到 Bug：" + args.bug_id)
        return 1
    if args.response_file == "-":
        text = sys.stdin.read()
    else:
        text = Path(args.response_file).read_text(encoding="utf-8")
    try:
        llm.apply_analysis(run_dir, bug, text)
    except ValueError as e:
        print("解析失败：" + str(e))
        return 1
    write_json(run_dir / "bugs.json", bugs)
    run = read_json(run_dir / "run.json")
    report.write_reports(run_dir, run, bugs)
    print(f"已回填 {args.bug_id} 的分析，报告已更新。")
    return 0


def cmd_report(args):
    run_dir = store.run_dir_of(args.run_id)
    run = read_json(run_dir / "run.json")
    bugs = read_json(run_dir / "bugs.json", []) or []
    if not run:
        print("找不到运行记录：" + args.run_id)
        return 1
    report.write_reports(run_dir, run, bugs)
    print("报告已重新生成：" + str(run_dir / "report.html"))
    return 0


def cmd_demo(args):
    args.target = str(EXAMPLES / "buggy-todo")
    return cmd_run(args)


def main():
    p = argparse.ArgumentParser(prog="webtest", description="WebTest 网页应用自动测试平台 CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_run_opts(sp):
        sp.add_argument("target", help="待测软件（Web 项目）所在目录")
        sp.add_argument("--steps", type=int, default=40, help="探索步数（默认 40）")
        sp.add_argument("--seed", type=int, default=None, help="随机种子（不填则随机）")
        sp.add_argument("--headed", action="store_true", help="显示浏览器窗口（默认无头）")

    r = sub.add_parser("run", help="运行一次测试")
    add_run_opts(r)
    r.set_defaults(func=cmd_run)

    d = sub.add_parser("demo", help="用内置示例 buggy-todo 跑一遍")
    add_run_opts(d)
    d.set_defaults(func=cmd_demo)

    sub.add_parser("list", help="列出历史运行").set_defaults(func=cmd_list)

    pr = sub.add_parser("prompts", help="生成 LLM 提示词")
    pr.add_argument("run_id")
    pr.add_argument("--bug", dest="bug_id", default=None)
    pr.add_argument("--print", action="store_true", help="直接打印提示词全文")
    pr.set_defaults(func=cmd_prompts)

    ap = sub.add_parser("apply", help="回填 LLM 分析结果")
    ap.add_argument("run_id")
    ap.add_argument("bug_id")
    ap.add_argument("response_file", help="大模型返回的 JSON 文件；用 - 表示从标准输入读取")
    ap.set_defaults(func=cmd_apply)

    rp = sub.add_parser("report", help="重新渲染报告")
    rp.add_argument("run_id")
    rp.set_defaults(func=cmd_report)

    args = p.parse_args()
    if args.cmd == "demo":
        args.target = str(EXAMPLES / "buggy-todo")
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
