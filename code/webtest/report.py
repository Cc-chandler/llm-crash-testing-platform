"""报告层：把 run + bugs（+ 动作记录）渲染成 Markdown 与自包含 HTML。

报告结构（两种模式共用）：
  一、检测项与结果   每一项检测的方法 / 覆盖 / 命中 / 结论（未发现 / 已处理 N 次 / 发现 N 个）
  二、探索覆盖       按界面（网页：页面）聚合动作数；动作记录明细
  三、Bug 详情       每条 Bug 的堆栈、复现步骤、截图、LLM 根因分析
"""
import html
import json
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
        "packages": run.get("packages") or [],
        "sdk": run.get("android_sdk") or "",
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


# ---------------- 检测项 / 覆盖 ----------------

def _check_rows(run, bugs, actions=None):
    """每一项检测：检测项 / 方法（数据源）/ 覆盖 / 结果 / status（pass|found|info）。"""
    s = run.get("summary") or {}
    ck = s.get("checks") or {}
    android = run.get("target_mode") == "android"
    by_kind = {}
    for b in bugs:
        by_kind.setdefault(b.get("kind"), []).append(b.get("id", ""))
    steps = s.get("steps_done", (run.get("progress") or {}).get("step", 0))
    cov = _coverage(run, actions or [])
    visited = len(cov) if cov else len(s.get("urls_visited") or [])
    rows = []

    known = bool(ck)  # 旧运行没有 checks 统计（本次改动之前跑的）
    if android:
        unit = "个界面"
        for kind, name, method in (
            ("crash", "应用崩溃（未捕获异常）", "logcat crash 缓冲 · FATAL EXCEPTION（须含被测包名）"),
            ("anr", "应用无响应（ANR）", "logcat system 缓冲 · ANR in <包名>（排除窗口焦点超时 / skipping ANR）"),
        ):
            ids = by_kind.get(kind) or []
            hits = ck.get("crash_hits" if kind == "crash" else "anr_hits", 0)
            if ids:
                res = f"发现 {len(ids)} 个（{'、'.join(ids)}）" + (f"，累计命中 {hits} 次" if hits else "")
            else:
                res = "未发现"
            rows.append({"item": name, "method": method, "scope": f"{steps} 步 · {visited} {unit}",
                         "result": res, "status": "found" if ids else "pass"})
        pd = ck.get("permission_dialogs", 0)
        rows.append({"item": "系统权限弹窗拦截",
                     "method": "控件树 · permissioncontroller 的「允许」按钮 → 自动点击",
                     "scope": "启动后 + 每步操作前",
                     "result": (f"自动处理 {pd} 次" if pd else "未出现") if known else "未统计（旧运行）",
                     "status": "info"})
        cd = ck.get("crash_dialogs", 0)
        rows.append({"item": "系统崩溃提示弹窗",
                     "method": "控件树 · Close app / App info → 点「关闭应用」（不点「应用信息」）",
                     "scope": "每步操作前",
                     "result": (f"自动关闭 {cd} 次" if cd else "未出现") if known else "未统计（旧运行）",
                     "status": "info"})
        rs = ck.get("restarts", 0)
        rows.append({"item": "异常退出后的恢复",
                     "method": "前台包名检测 → 自动重新拉起应用并等界面就绪",
                     "scope": "每步操作前",
                     "result": (f"重新拉起 {rs} 次" if rs else "未触发") if known else "未统计（旧运行）",
                     "status": "info"})
        taps, swipes, backs = ck.get("taps", 0), ck.get("swipes", 0), ck.get("backs", 0)
        ws = ck.get("widgets_seen", 0)
        if known:
            scope = f"点击 {taps} 次 · 上滑 {swipes} 次 · 返回 {backs} 次"
            if ws:
                scope += f" · 扫描可点控件 {ws} 个"
        else:
            scope = f"{steps} 步 · {visited} {unit}"
        rows.append({"item": "界面探索覆盖",
                     "method": "dump_hierarchy 可点击控件（剔除系统导航栏）· 加权随机点击 / 上滑 / 返回",
                     "scope": scope, "result": f"{steps} 步 · {visited} {unit}", "status": "info"})
    else:
        unit = "个页面"
        for kind, name, method in (
            ("js_error", "未捕获 JS 异常", "pageerror 事件（含未处理的 Promise 拒绝）"),
            ("console_error", "控制台错误", "console.error 输出（过滤 Failed to load resource 这类网络提示）"),
            ("network_failed", "请求失败", "requestfailed（排除导航引起的 net::ERR_ABORTED）"),
            ("http_5xx", "服务端 5xx", "response.status ≥ 500"),
            ("page_crash", "页面崩溃", "渲染进程崩溃（page crash）"),
        ):
            ids = by_kind.get(kind) or []
            rows.append({"item": name, "method": method, "scope": f"{steps} 步 · {visited} {unit}",
                         "result": f"发现 {len(ids)} 个（{'、'.join(ids)}）" if ids else "未发现",
                         "status": "found" if ids else "pass"})
        at = s.get("actions_total", 0)
        rows.append({"item": "页面探索覆盖",
                     "method": "页面可见可交互元素快照 · 随机点击 / 输入 / 选择 / 后退 / 刷新",
                     "scope": f"执行动作 {at} 次", "result": f"{steps} 步 · {visited} {unit}", "status": "info"})
    return rows


def _coverage(run, actions):
    """按界面（网页：页面）聚合动作数，返回 [(名称, 动作数)]，多的在前。"""
    s = run.get("summary") or {}
    visited = s.get("urls_visited") or []
    key = "activity" if run.get("target_mode") == "android" else "url"
    pkgs = run.get("packages") or []
    pkg = pkgs[0] if pkgs else ""

    def norm(k):
        # uiautomator2 有时给 ".MainActivity"、有时给 "包名.MainActivity"：统一成带包名的
        if run.get("target_mode") == "android" and k.startswith(".") and pkg:
            return pkg + k
        return k

    counts = {}
    for a in actions or []:
        k = norm(a.get(key) or "")
        if not k:
            continue
        # 崩溃瞬间前台已退回桌面，记到的 launcher 不是被测应用的界面
        if run.get("target_mode") == "android" and "launcher" in k.lower():
            continue
        counts[k] = counts.get(k, 0) + 1
    rows = []
    for v in visited:
        v = norm(v)
        if run.get("target_mode") == "android" and "launcher" in v.lower():
            continue
        if any(v == name for name, _ in rows):
            continue
        rows.append((v, counts.get(v, 0)))
    seen = {v for v, _ in rows}
    for k, n in counts.items():
        if k not in seen:
            rows.append((k, n))
    rows.sort(key=lambda x: (-x[1], x[0]))
    return rows


def _verdict(run, bugs, checks, covered=None):
    f = _run_facts(run, bugs)
    what = "崩溃 / ANR" if f["android"] else "运行时错误"
    unit = "个界面" if f["android"] else "个页面"
    covered = f["visited"] if covered is None else covered
    if f["total"] == 0:
        return (f"完成 {f['steps_done']} 步探索、覆盖 {covered} {unit}，"
                f"{len(checks)} 项检测均未触发{what}。")
    return (f"完成 {f['steps_done']} 步探索、覆盖 {covered} {unit}，"
            f"发现 {f['total']} 个问题（高 {f['high']} / 中 {f['medium']} / 低 {f['low']}）。")


# ---------------- Markdown ----------------

def render_markdown(run, bugs, actions=None):
    f = _run_facts(run, bugs)
    actions = actions or []
    cov = _coverage(run, actions)
    covered = len(cov) if cov else f["visited"]
    checks = _check_rows(run, bugs, actions)
    L = []
    L.append("# WebTest · Android 应用自动测试报告\n" if f["android"] else "# WebTest 自动测试报告\n")
    L.append("## 一、运行概览\n")
    L.append(f"- 运行编号：`{f['id']}`")
    L.append(f"- 待测目录：`{f['target']}`")
    if f["android"]:
        L.append(f"- 测试设备：`{f['device']}`（Android API {f['sdk'] or '?'}）")
        L.append(f"- 被测应用：{', '.join(f['packages']) or '—'}")
    else:
        L.append(f"- 待测站点：{f['base_url']}")
    L.append(f"- 开始时间：{f['created_at']}")
    L.append(f"- 探索步数：{f['steps_done']} / {f['steps']}（随机种子 {f['seed']}）")
    L.append(f"- 覆盖界面数：{covered}" if f["android"] else f"- 访问页面数：{covered}")
    L.append(f"- 耗时：{f['elapsed']} 秒")
    L.append(f"- 发现 Bug：{f['total']} 个（高 {f['high']} / 中 {f['medium']} / 低 {f['low']}）\n")
    L.append(f"> **结论**：{_verdict(run, bugs, checks, covered)}\n")

    L.append("## 二、检测项与结果\n")
    L.append("| 检测项 | 检测方法（数据源） | 覆盖 | 结果 |")
    L.append("|---|---|---|---|")
    for r in checks:
        L.append(f"| {_md_escape(r['item'])} | {_md_escape(r['method'])} | {_md_escape(r['scope'])} | {_md_escape(r['result'])} |")
    L.append("")

    L.append("## 三、探索覆盖\n")
    if cov:
        L.append("| " + ("界面" if f["android"] else "页面") + " | 动作数 |")
        L.append("|---|---|")
        for name, n in cov:
            L.append(f"| `{_md_escape(name)}` | {n} |")
    else:
        L.append("（没有动作记录）")
    L.append("")
    if actions:
        L.append("<details><summary>动作记录（共 " + str(len(actions)) + " 条）</summary>\n")
        L.append("| 步 | 动作 | " + ("界面" if f["android"] else "页面") + " |")
        L.append("|---|---|---|")
        for a in actions[:300]:
            where = a.get("activity") or a.get("url") or ""
            L.append(f"| {a.get('seq', '')} | {_md_escape(a.get('desc', ''))} | `{_md_escape(where)}` |")
        if len(actions) > 300:
            L.append(f"\n（仅列前 300 条，共 {len(actions)} 条）")
        L.append("\n</details>\n")

    if f["total"] == 0:
        L.append("## 四、Bug 详情\n")
        if f["android"]:
            L.append("> 本次探索未捕获到应用崩溃 / ANR（logcat 中的 FATAL EXCEPTION / ANR in）。")
        else:
            L.append("> 本次探索未捕获到运行时错误（pageerror / console.error / 请求失败 / 5xx / 页面崩溃）。")
        L.append("> 注意：这只说明「未发现硬错误」，不等于软件没有缺陷（测试不充分）。\n")
        return "\n".join(L)

    L.append("## 四、Bug 汇总\n")
    L.append("| 编号 | 标题 | 类型 | 严重性 | 触发次数 | 状态 |")
    L.append("|---|---|---|---|---|---|")
    for b in _sorted_bugs(bugs):
        title = b.get("title_llm") or b.get("title")
        status = "已分析" if b.get("analysis") else "待分析"
        L.append(f"| {b['id']} | {_md_escape(title)} | {b['kind_label']} | {_sev(b.get('severity'))} | {b.get('count', 1)} | {status} |")
    L.append("")

    L.append("## 五、Bug 详情\n")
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
            L.append(f"**LLM 根因分析**：待分析（生成 `llm/requests/{b['id']}.md` 后交给大模型）")
        L.append("")
    return "\n".join(L)


# ---------------- HTML ----------------

def _h(s):
    return html.escape(str(s or ""))


_CSS = """
:root { --ink:#1f2328; --muted:#6b7280; --line:#e5e7eb; --bg:#f6f7f9; --card:#fff; --accent:#2f6fed;
        --high:#d93025; --medium:#e37400; --low:#5f6368; --ok:#1a7f37; --okbg:#e6f4ea; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:14px/1.65 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; }
.wrap { max-width: 1020px; margin: 0 auto; padding: 28px 20px 60px; }
header h1 { margin:0 0 4px; font-size:22px; }
header .sub { color:var(--muted); font-size:13px; }
h2 { font-size:16px; margin:26px 0 10px; }
.facts { display:grid; grid-template-columns: repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin:18px 0 14px; }
.fact { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 12px; }
.fact .k { color:var(--muted); font-size:12px; }
.fact .v { font-size:17px; font-weight:600; margin-top:2px; word-break:break-all; }
.fact .v.small { font-size:12px; font-weight:500; }
.verdict { border-radius:10px; padding:12px 16px; margin:6px 0 4px; border:1px solid var(--line); background:var(--card); }
.verdict b { display:block; font-size:14.5px; }
.verdict span { color:var(--muted); font-size:12.5px; }
.verdict.pass { border-left:4px solid var(--ok); background:#f4faf5; }
.verdict.pass b { color:var(--ok); }
.verdict.fail { border-left:4px solid var(--high); background:#fdf6f5; }
.verdict.fail b { color:var(--high); }
table.grid { width:100%; border-collapse:collapse; background:var(--card); border:1px solid var(--line); border-radius:10px; overflow:hidden; }
table.grid th { text-align:left; font-size:12px; color:var(--muted); font-weight:600; background:#fafbfc; padding:8px 12px; border-bottom:1px solid var(--line); }
table.grid td { padding:9px 12px; border-bottom:1px solid #f0f1f3; vertical-align:top; font-size:13px; }
table.grid tr:last-child td { border-bottom:none; }
.ck-name { font-weight:600; white-space:nowrap; }
.ck-method { color:#4b5563; font-size:12.5px; }
.pill { display:inline-block; border-radius:999px; padding:2px 10px; font-size:12.5px; white-space:nowrap; }
.pill.pass { background:var(--okbg); color:var(--ok); }
.pill.found { background:#fdecea; color:var(--high); font-weight:600; }
.pill.info { background:#eef1f5; color:#374151; }
.mono { font-family:Consolas,monospace; font-size:12.5px; word-break:break-all; }
.num { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
.bar { background:#eef1f5; border-radius:4px; height:8px; min-width:60px; }
.bar i { display:block; height:8px; border-radius:4px; background:var(--accent); }
details.acts { margin-top:10px; }
details.acts summary { cursor:pointer; color:var(--accent); font-size:13px; margin:6px 0; }
details.acts table.grid { margin-top:6px; }
.bug { background:var(--card); border:1px solid var(--line); border-left:4px solid var(--medium); border-radius:10px; padding:16px 18px; margin:14px 0; }
.bug.sev-high { border-left-color:var(--high); }
.bug.sev-low { border-left-color:var(--low); }
.bug-head { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
.bug-head h3 { margin:0; font-size:16px; flex:1 1 240px; }
.bid { font-family:Consolas,monospace; font-weight:700; color:var(--accent); }
.badge { font-size:12px; background:#eef1f5; color:#333; border-radius:999px; padding:2px 9px; }
.b-sev-high { background:#fdecea; color:var(--high); }
.b-sev-medium { background:#fef1e0; color:var(--medium); }
.b-sev-low { background:#eceff1; color:var(--low); }
.meta { color:var(--muted); font-size:12px; margin:8px 0; word-break:break-all; }
.msg { background:#1e1e1e; color:#f3f3f3; border-radius:8px; padding:10px 12px; overflow:auto; font:12.5px/1.55 Consolas,monospace; white-space:pre-wrap; word-break:break-word; margin:8px 0; }
pre { background:#f3f4f6; border-radius:8px; padding:10px 12px; overflow:auto; font:12px/1.5 Consolas,monospace; }
details summary { cursor:pointer; color:var(--accent); font-size:13px; margin:6px 0; }
.block h4 { margin:14px 0 4px; font-size:13px; color:#374151; }
.trail { margin:4px 0; padding-left:22px; }
.analysis { border:1px solid #dfe6f5; background:#f7f9fe; border-radius:8px; padding:12px 14px; margin-top:12px; }
.ai-head { font-weight:700; color:#1d4ed8; margin-bottom:6px; }
.conf { font-weight:400; color:var(--muted); font-size:12px; margin-left:6px; }
.kv { display:grid; grid-template-columns: 74px 1fr; gap:8px; margin:6px 0; }
.kv span { color:var(--muted); font-size:12.5px; }
.kv p { margin:0; }
.pending { margin-top:12px; color:var(--muted); font-size:13px; border:1px dashed var(--line); border-radius:8px; padding:9px 12px; }
.shot img { max-width:100%; border:1px solid var(--line); border-radius:8px; margin-top:6px; }
.shot { margin-top:12px; font-size:12px; color:var(--muted); }
.empty { background:var(--card); border:1px dashed var(--line); border-radius:10px; padding:18px; text-align:center; color:var(--muted); }
.empty span { font-size:12px; }
footer { margin-top:28px; color:var(--muted); font-size:12px; }
"""


def _bug_cards(run, bugs):
    f = _run_facts(run, bugs)
    cards = []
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
    return "".join(cards)


def render_html(run, bugs, actions=None):
    f = _run_facts(run, bugs)
    actions = actions or []
    cov = _coverage(run, actions)
    covered = len(cov) if cov else f["visited"]
    checks = _check_rows(run, bugs, actions)
    unit = "界面" if f["android"] else "页面"

    # 结论条
    v_cls = "pass" if f["total"] == 0 else "fail"
    v_sub = ("注意：这只说明「未发现硬错误」，不等于软件没有缺陷（覆盖不充分时可能漏检）。"
             if f["total"] == 0 else "下方依次为各检测项命中情况、探索覆盖与每条 Bug 的详情。")
    verdict = (f'<div class="verdict {v_cls}"><b>结论：{_h(_verdict(run, bugs, checks, covered))}</b>'
               f'<span>{_h(v_sub)}</span></div>')

    # 检测项表
    ck_rows = []
    for r in checks:
        ck_rows.append(
            '<tr>'
            f'<td class="ck-name">{_h(r["item"])}</td>'
            f'<td class="ck-method">{_h(r["method"])}</td>'
            f'<td>{_h(r["scope"])}</td>'
            f'<td><span class="pill {r["status"]}">{_h(r["result"])}</span></td>'
            '</tr>')
    checks_html = (
        '<h2>一、检测项与结果</h2>'
        '<table class="grid checks"><thead><tr>'
        '<th>检测项</th><th>检测方法（数据源）</th><th>覆盖</th><th>结果</th>'
        '</tr></thead><tbody>' + "".join(ck_rows) + '</tbody></table>')

    # 探索覆盖
    if cov:
        mx = max([n for _, n in cov] + [1])
        cov_rows = "".join(
            f'<tr><td class="mono">{_h(name)}</td><td class="num">{n}</td>'
            f'<td><div class="bar"><i style="width:{max(2, int(100 * n / mx))}%"></i></div></td></tr>'
            for name, n in cov)
        cov_html = (
            f'<h2>二、探索覆盖（{len(cov)} 个{unit}，按动作数排序）</h2>'
            '<table class="grid"><thead><tr>'
            f'<th>{unit}</th><th class="num">动作数</th><th style="width:34%">占比</th>'
            '</tr></thead><tbody>' + cov_rows + '</tbody></table>')
    else:
        cov_html = (f'<h2>二、探索覆盖</h2>'
                    '<div class="empty">没有动作记录（actions.json 为空）</div>')

    # 动作记录
    if actions:
        shown = actions[:300]
        act_rows = "".join(
            f'<tr><td class="num">{_h(a.get("seq", ""))}</td>'
            f'<td>{_h(a.get("desc", ""))}</td>'
            f'<td class="mono">{_h(a.get("activity") or a.get("url") or "")}</td></tr>'
            for a in shown)
        more = f"（仅列前 300 条，共 {len(actions)} 条）" if len(actions) > 300 else ""
        acts_html = (
            f'<details class="acts"><summary>探索动作记录（共 {len(actions)} 条，点开查看）</summary>'
            '<table class="grid"><thead><tr>'
            f'<th class="num" style="width:52px">步</th><th>动作</th><th>{unit}</th>'
            '</tr></thead><tbody>' + act_rows + '</tbody></table>'
            f'<p class="muted" style="color:var(--muted);font-size:12px">{_h(more)}</p></details>')
    else:
        acts_html = ""

    # Bug 区
    if f["total"] == 0:
        if f["android"]:
            empty_txt = ("本次探索未捕获到应用崩溃 / ANR（logcat 中的 FATAL EXCEPTION / ANR in）。"
                         "<br><span>注意：这只说明「未发现硬错误」，不等于软件没有缺陷。</span>")
        else:
            empty_txt = ("本次探索未捕获到运行时错误（pageerror / console.error / 请求失败 / 5xx / 页面崩溃）。"
                         "<br><span>注意：这只说明「未发现硬错误」，不等于软件没有缺陷。</span>")
        bugs_html = f'<h2>三、Bug 详情</h2><div class="empty">{empty_txt}</div>'
    else:
        bugs_html = '<h2>三、Bug 详情</h2>' + _bug_cards(run, bugs)

    pkg = ("、".join(f["packages"]) if f["android"] else "")
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WebTest 测试报告 · {_h(f['id'])}</title>
<style>{_CSS}</style></head><body><div class="wrap">
<header>
  <h1>{'WebTest · Android 应用自动测试报告' if f['android'] else 'WebTest 自动测试报告'}</h1>
  <div class="sub">运行编号 {_h(f['id'])} ｜ 生成于 {_h(f['created_at'])}</div>
</header>
<div class="facts">
  <div class="fact"><div class="k">待测目录</div><div class="v small">{_h(f['target'])}</div></div>
  {('<div class="fact"><div class="k">测试设备</div><div class="v small">' + _h(f['device'] or '—') + '</div></div>') if f['android'] else ('<div class="fact"><div class="k">待测站点</div><div class="v small">' + _h(f['base_url']) + '</div></div>')}
  {('<div class="fact"><div class="k">被测应用</div><div class="v small">' + _h(pkg or '—') + '</div></div>') if f['android'] else ''}
  <div class="fact"><div class="k">探索步数</div><div class="v">{f['steps_done']} / {f['steps']}</div></div>
  <div class="fact"><div class="k">{'覆盖界面数' if f['android'] else '访问页面数'}</div><div class="v">{covered}</div></div>
  <div class="fact"><div class="k">耗时</div><div class="v">{f['elapsed']} s</div></div>
  <div class="fact"><div class="k">发现 Bug</div><div class="v">{f['total']}</div></div>
  <div class="fact"><div class="k">高 / 中 / 低</div><div class="v">{f['high']} / {f['medium']} / {f['low']}</div></div>
</div>
{verdict}
{checks_html}
{cov_html}
{acts_html}
{bugs_html}
<footer><a href="/">← 返回测试平台</a> · WebTest · {'网页版 Android 应用自动测试平台' if f['android'] else '网页应用自动测试平台'} · 输入待测目录 → 动态执行 → 捕获运行时错误 → LLM 根因分析</footer>
</div></body></html>"""


def _load_actions(run_dir):
    try:
        p = Path(run_dir) / "actions.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8")) or []
    except Exception:
        pass
    return []


def write_reports(run_dir, run, bugs):
    run_dir = Path(run_dir)
    actions = _load_actions(run_dir)
    md = render_markdown(run, bugs, actions)
    ht = render_html(run, bugs, actions)
    (run_dir / "report.md").write_text(md, encoding="utf-8")
    (run_dir / "report.html").write_text(ht, encoding="utf-8")
    return run_dir / "report.md", run_dir / "report.html"
