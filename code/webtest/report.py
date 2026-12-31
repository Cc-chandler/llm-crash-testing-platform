"""报告层：把 run + bugs 渲染成 Markdown 与自包含 HTML。"""
import html
from pathlib import Path

SEV_LABELS = {"high": "高", "medium": "中", "low": "低"}
SEV_ORDER = {"high": 0, "medium": 1, "low": 2}


def _sev(sev):
    return SEV_LABELS.get(sev or "medium", "中")


def _sorted_bugs(bugs):
    return sorted(bugs, key=lambda b: (SEV_ORDER.get(b.get("severity"), 1), b.get("id", "")))


def _counts(bugs):
    c = {"high": 0, "medium": 0, "low": 0}
    for b in bugs:
        c[b.get("severity", "medium")] = c.get(b.get("severity", "medium"), 0) + 1
    return c


def _run_facts(run, bugs):
    s = run.get("summary") or {}
    c = _counts(bugs)
    return {
        "id": run.get("id", ""),
        "target": run.get("target_dir", ""),
        "base_url": run.get("base_url", "") or "",
        "device": run.get("device", "") or "",
        "android": run.get("target_mode") == "android",
        "created_at": run.get("created_at", ""),
        "status": run.get("status", ""),
        "steps": (run.get("options") or {}).get("steps", 0),
        "steps_done": s.get("steps_done", (run.get("progress") or {}).get("step", 0)),
        "visited": len(s.get("urls_visited") or []),
        "elapsed": s.get("elapsed_sec", 0),
        "seed": s.get("seed", (run.get("options") or {}).get("seed")),
        "total": len(bugs),
        "high": c.get("high", 0),
        "medium": c.get("medium", 0),
        "low": c.get("low", 0),
    }


def _md_escape(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


# ---------------- Markdown ----------------

def render_markdown(run, bugs):
    f = _run_facts(run, bugs)
    L = []
    L.append("# WebTest · Android 应用自动测试报告\n" if f["android"] else "# WebTest 自动测试报告\n")
    L.append("## 一、运行概览\n")
    L.append(f"- 运行编号：`{f['id']}`")
    L.append(f"- 待测目录：`{f['target']}`")
    if f["android"]:
        L.append(f"- 测试设备：`{f['device']}`（Android API {run.get('android_sdk') or '?'}）")
        L.append(f"- 被测应用：{', '.join(run.get('packages') or []) or '—'}")
    else:
        L.append(f"- 待测站点：{f['base_url']}")
    L.append(f"- 开始时间：{f['created_at']}")
    L.append(f"- 探索步数：{f['steps_done']} / {f['steps']}（随机种子 {f['seed']}）")
    L.append(f"- 覆盖界面数：{f['visited']}" if f["android"] else f"- 访问页面数：{f['visited']}")
    L.append(f"- 耗时：{f['elapsed']} 秒")
    L.append(f"- 发现 Bug：{f['total']} 个（高 {f['high']} / 中 {f['medium']} / 低 {f['low']}）\n")

    if f["total"] == 0:
        L.append("## 二、结果\n")
        if f["android"]:
            L.append("> 本次探索未捕获到应用崩溃 / ANR（logcat 中的 FATAL EXCEPTION / ANR in）。")
        else:
            L.append("> 本次探索未捕获到运行时错误（pageerror / console.error / 请求失败 / 5xx / 页面崩溃）。")
        L.append("> 注意：这只说明「未发现硬错误」，不等于软件没有缺陷（测试不充分）。\n")
        return "\n".join(L)

    L.append("## 二、Bug 汇总\n")
    L.append("| 编号 | 标题 | 类型 | 严重性 | 触发次数 | 状态 |")
    L.append("|---|---|---|---|---|---|")
    for b in _sorted_bugs(bugs):
        title = b.get("title_llm") or b.get("title")
        status = "已分析" if b.get("analysis") else "待分析"
        L.append(f"| {b['id']} | {_md_escape(title)} | {b['kind_label']} | {_sev(b.get('severity'))} | {b.get('count', 1)} | {status} |")
    L.append("")

    L.append("## 三、Bug 详情\n")
    for b in _sorted_bugs(bugs):
        title = b.get("title_llm") or b.get("title")
        L.append(f"### {b['id']} · {title}\n")
        L.append(f"- **类型**：{b['kind_label']}（`{b['kind']}`）")
        L.append(f"- **严重性**：{_sev(b.get('severity'))}")
        L.append(f"- **签名**：`{b.get('signature', '')}`")
        L.append(f"- **{'出错界面' if f['android'] else '出错页面'}**：{b.get('url', '')}")
        L.append(f"- **首次触发**：第 {b.get('step', '?')} 步；累计触发 {b.get('count', 1)} 次")
        if b.get("screenshot"):
            L.append(f"- **截图**：![{b['id']}]({b['screenshot']})")
        L.append("")
        L.append("**错误信息**\n")
        L.append("```")
        L.append((b.get("message") or "").strip())
        L.append("```\n")
        if (b.get("stack") or "").strip():
            L.append("**堆栈**\n")
            L.append("```")
            L.append(b["stack"].strip())
            L.append("```\n")
        trail = b.get("trail") or []
        L.append("**复现步骤（出错前探索引擎的操作序列）**\n")
        if trail:
            for i, t in enumerate(trail, 1):
                L.append(f"{i}. {t}")
        else:
            L.append("（无记录）")
        L.append("")
        a = b.get("analysis")
        if a:
            L.append("**LLM 根因分析**\n")
            L.append(f"- 结论：{a.get('title') or '—'}")
            L.append(f"- 分类：{a.get('category') or '—'}；置信度：{a.get('confidence') or '—'}")
            L.append(f"- 根因：{a.get('root_cause') or '—'}")
            L.append(f"- 触发条件：{a.get('trigger_condition') or '—'}")
            L.append(f"- 修复建议：{a.get('suggested_fix') or '—'}")
            steps = a.get("reproduction_steps") or []
            if steps:
                L.append("- 最小复现步骤：")
                for i, s in enumerate(steps, 1):
                    L.append(f"  {i}. {s}")
        else:
            L.append("**LLM 根因分析**：待分析（生成 `llm/requests/" + b["id"] + ".md` 后交给大模型）")
        L.append("")
    return "\n".join(L)


# ---------------- HTML ----------------

def _h(s):
    return html.escape(str(s or ""))


def render_html(run, bugs):
    f = _run_facts(run, bugs)
    cards = []
    if not bugs:
        if f["android"]:
            cards.append('<div class="empty">本次探索未捕获到应用崩溃 / ANR（logcat 中的 FATAL EXCEPTION / ANR in）。'
                         '<br><span>注意：这只说明「未发现硬错误」，不等于软件没有缺陷。</span></div>')
        else:
            cards.append('<div class="empty">本次探索未捕获到运行时错误（pageerror / console.error / 请求失败 / 5xx / 页面崩溃）。'
                         '<br><span>注意：这只说明「未发现硬错误」，不等于软件没有缺陷。</span></div>')
    for b in _sorted_bugs(bugs):
        sev = b.get("severity") or "medium"
        title = b.get("title_llm") or b.get("title")
        analysis_html = '<div class="pending">待 LLM 分析</div>'
        a = b.get("analysis")
        if a:
            steps = a.get("reproduction_steps") or []
            steps_html = ("<ol>" + "".join(f"<li>{_h(x)}</li>" for x in steps) + "</ol>") if steps else "<p>—</p>"
            analysis_html = f"""
            <div class="analysis">
              <div class="ai-head">LLM 根因分析 <span class="conf">置信度 {_h(a.get('confidence') or '—')}</span></div>
              <div class="kv"><span>根因</span><p>{_h(a.get('root_cause'))}</p></div>
              <div class="kv"><span>触发条件</span><p>{_h(a.get('trigger_condition') or '—')}</p></div>
              <div class="kv"><span>修复建议</span><p>{_h(a.get('suggested_fix') or '—')}</p></div>
              <div class="kv"><span>复现步骤</span><div>{steps_html}</div></div>
            </div>"""
        trail = b.get("trail") or []
        trail_html = ("<ol class='trail'>" + "".join(f"<li>{_h(t)}</li>" for t in trail) + "</ol>") if trail else "<p class='muted'>无记录</p>"
        stack = (b.get("stack") or "").strip()
        stack_html = f"<details><summary>堆栈</summary><pre>{_h(stack)}</pre></details>" if stack else ""
        shot = f'<div class="shot">触发时截图：<br><img src="{_h(b["screenshot"])}" alt="{_h(b["id"])} 截图"></div>' if b.get("screenshot") else ""
        cards.append(f"""
        <section class="bug sev-{sev}">
          <div class="bug-head">
            <span class="bid">{_h(b['id'])}</span>
            <h3>{_h(title)}</h3>
            <span class="badge b-sev-{sev}">严重性 {_sev(sev)}</span>
            <span class="badge">{_h(b['kind_label'])}</span>
            <span class="badge">触发 {b.get('count', 1)} 次</span>
          </div>
          <div class="meta">{'出错界面' if f['android'] else '出错页面'}：{_h(b.get('url'))} ｜ 首次触发：第 {b.get('step', '?')} 步 ｜ 签名：{_h(b.get('signature'))}</div>
          <pre class="msg">{_h((b.get('message') or '').strip())}</pre>
          {stack_html}
          <div class="block"><h4>复现步骤（出错前探索引擎的操作）</h4>{trail_html}</div>
          {analysis_html}
          {shot}
        </section>""")

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WebTest 测试报告 · {_h(f['id'])}</title>
<style>
:root {{ --ink:#1f2328; --muted:#6b7280; --line:#e5e7eb; --bg:#f6f7f9; --card:#fff; --accent:#2f6fed;
        --high:#d93025; --medium:#e37400; --low:#5f6368; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:14px/1.65 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; }}
.wrap {{ max-width: 980px; margin: 0 auto; padding: 28px 20px 60px; }}
header h1 {{ margin:0 0 4px; font-size:22px; }}
header .sub {{ color:var(--muted); font-size:13px; }}
.facts {{ display:grid; grid-template-columns: repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin:18px 0 22px; }}
.fact {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 12px; }}
.fact .k {{ color:var(--muted); font-size:12px; }}
.fact .v {{ font-size:17px; font-weight:600; margin-top:2px; word-break:break-all; }}
.fact .v.small {{ font-size:12px; font-weight:500; }}
.bug {{ background:var(--card); border:1px solid var(--line); border-left:4px solid var(--medium); border-radius:10px; padding:16px 18px; margin:14px 0; }}
.bug.sev-high {{ border-left-color:var(--high); }}
.bug.sev-low {{ border-left-color:var(--low); }}
.bug-head {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px; }}
.bug-head h3 {{ margin:0; font-size:16px; flex:1 1 240px; }}
.bid {{ font-family:Consolas,monospace; font-weight:700; color:var(--accent); }}
.badge {{ font-size:12px; background:#eef1f5; color:#333; border-radius:999px; padding:2px 9px; }}
.b-sev-high {{ background:#fdecea; color:var(--high); }}
.b-sev-medium {{ background:#fef1e0; color:var(--medium); }}
.b-sev-low {{ background:#eceff1; color:var(--low); }}
.meta {{ color:var(--muted); font-size:12px; margin:8px 0; word-break:break-all; }}
.msg {{ background:#1e1e1e; color:#f3f3f3; border-radius:8px; padding:10px 12px; overflow:auto; font:12.5px/1.55 Consolas,monospace; white-space:pre-wrap; word-break:break-word; margin:8px 0; }}
pre {{ background:#f3f4f6; border-radius:8px; padding:10px 12px; overflow:auto; font:12px/1.5 Consolas,monospace; }}
details summary {{ cursor:pointer; color:var(--accent); font-size:13px; margin:6px 0; }}
.block h4 {{ margin:14px 0 4px; font-size:13px; color:#374151; }}
.trail {{ margin:4px 0; padding-left:22px; }}
.analysis {{ border:1px solid #dfe6f5; background:#f7f9fe; border-radius:8px; padding:12px 14px; margin-top:12px; }}
.ai-head {{ font-weight:700; color:#1d4ed8; margin-bottom:6px; }}
.conf {{ font-weight:400; color:var(--muted); font-size:12px; margin-left:6px; }}
.kv {{ display:grid; grid-template-columns: 74px 1fr; gap:8px; margin:6px 0; }}
.kv span {{ color:var(--muted); font-size:12.5px; }}
.kv p {{ margin:0; }}
.pending {{ margin-top:12px; color:var(--muted); font-size:13px; border:1px dashed var(--line); border-radius:8px; padding:9px 12px; }}
.shot img {{ max-width:100%; border:1px solid var(--line); border-radius:8px; margin-top:6px; }}
.shot {{ margin-top:12px; font-size:12px; color:var(--muted); }}
.empty {{ background:var(--card); border:1px dashed var(--line); border-radius:10px; padding:24px; text-align:center; color:var(--muted); }}
.empty span {{ font-size:12px; }}
footer {{ margin-top:28px; color:var(--muted); font-size:12px; }}
</style></head><body><div class="wrap">
<header>
  <h1>{'WebTest · Android 应用自动测试报告' if f['android'] else 'WebTest 自动测试报告'}</h1>
  <div class="sub">运行编号 {_h(f['id'])} ｜ 生成于 {_h(f['created_at'])}</div>
</header>
<div class="facts">
  <div class="fact"><div class="k">待测目录</div><div class="v small">{_h(f['target'])}</div></div>
  {('<div class="fact"><div class="k">测试设备</div><div class="v small">' + _h(f['device'] or '—') + '</div></div>') if f['android'] else ('<div class="fact"><div class="k">待测站点</div><div class="v small">' + _h(f['base_url']) + '</div></div>')}
  <div class="fact"><div class="k">探索步数</div><div class="v">{f['steps_done']} / {f['steps']}</div></div>
  <div class="fact"><div class="k">{'覆盖界面数' if f['android'] else '访问页面数'}</div><div class="v">{f['visited']}</div></div>
  <div class="fact"><div class="k">发现 Bug</div><div class="v">{f['total']}</div></div>
  <div class="fact"><div class="k">高 / 中 / 低</div><div class="v">{f['high']} / {f['medium']} / {f['low']}</div></div>
</div>
{''.join(cards)}
<footer>WebTest · {'网页版 Android 应用自动测试平台' if f['android'] else '网页应用自动测试平台'} · 输入待测目录 → 动态执行 → 捕获运行时错误 → LLM 根因分析</footer>
</div></body></html>"""


def write_reports(run_dir, run, bugs):
    run_dir = Path(run_dir)
    md = render_markdown(run, bugs)
    ht = render_html(run, bugs)
    (run_dir / "report.md").write_text(md, encoding="utf-8")
    (run_dir / "report.html").write_text(ht, encoding="utf-8")
    return run_dir / "report.md", run_dir / "report.html"
