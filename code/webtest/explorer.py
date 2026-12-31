"""探索引擎：用 Playwright 驱动真实浏览器，对站点做随机交互并捕获运行时错误。

捕获口径（Q2 已定：只抓浏览器硬错误）：
  js_error        未捕获异常 / 未处理的 Promise 拒绝（pageerror）
  console_error   console.error 输出（过滤掉 "Failed to load resource" 这类重复的网络提示）
  network_failed  请求失败（排除导航引起的 net::ERR_ABORTED）
  http_5xx        服务端 5xx 响应
  page_crash      渲染进程崩溃（page crash）

不抓：404、样式差异、软性业务逻辑错误（这些属于需要「测试预言 Oracle」才能判定的问题）。
"""
import random
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Error as PWError
from playwright.sync_api import sync_playwright

from .util import now_iso

# 找到当前页面上所有可见、可交互的元素，打上 data-wt-idx 方便后续定位
SNAPSHOT_JS = """() => {
  document.querySelectorAll('[data-wt-idx]').forEach(e => e.removeAttribute('data-wt-idx'));
  const out = [];
  const els = document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, [role="button"], [onclick]');
  let i = 0;
  for (const el of els) {
    const r = el.getBoundingClientRect();
    const st = window.getComputedStyle(el);
    if (r.width <= 0 || r.height <= 0) continue;
    if (st.visibility === 'hidden' || st.display === 'none' || parseFloat(st.opacity) === 0) continue;
    if (el.disabled) continue;
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute('type') || '').toLowerCase();
    let kind = 'click';
    if (tag === 'input' && ['text','search','email','password','number','tel','url',''].includes(type)) kind = 'fill';
    else if (tag === 'textarea') kind = 'fill';
    else if (tag === 'select') kind = 'select';
    const raw = (el.innerText || el.value || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('title') || '').trim();
    const text = raw.replace(/\\s+/g, ' ').slice(0, 40);
    out.push({ idx: i, tag, type, kind, id: el.id || '', name: el.getAttribute('name') || '', text, href: el.getAttribute('href') || '' });
    el.setAttribute('data-wt-idx', i);
    i++;
  }
  return out;
}"""

# 随机选一个下拉选项并触发 change
SELECT_JS = """el => {
  const opts = Array.from(el.options || []);
  if (!opts.length) return false;
  const o = opts[Math.floor(Math.random() * opts.length)];
  el.value = o.value;
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
}"""

# 边界/特殊输入池：空串、普通文本、超长文本、HTML 片段等
FILL_VALUES = ["", "", "test", "测试任务", "hello world", "a" * 180, "12345", "<b>bold</b>"]


def _launch(p, headless: bool):
    """优先用系统已装的 Chrome / Edge，最后退回 Playwright 自带 Chromium。"""
    errors = []
    for kwargs in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
        try:
            return p.chromium.launch(headless=headless, **kwargs)
        except PWError as e:
            errors.append(f"{kwargs or 'bundled'} -> {str(e).splitlines()[0][:140]}")
    raise RuntimeError("无法启动浏览器。请安装 Chrome/Edge，或执行 `python -m playwright install chromium`。详情：" + " | ".join(errors))


class Explorer:
    def __init__(self, base_url, steps=40, seed=None, headless=True, collector=None,
                 on_progress=None, log=None, should_stop=None, screenshot_dir=None):
        self.base_url = base_url
        self.steps = int(steps)
        self.seed = seed if seed is not None else random.randint(1, 10 ** 6)
        self.headless = headless
        self.collector = collector
        self.on_progress = on_progress or (lambda *a, **k: None)
        self.log = log or (lambda *a, **k: None)
        self.should_stop = should_stop or (lambda: False)
        self.screenshot_dir = Path(screenshot_dir) if screenshot_dir else None

        self.current = {"step": 0, "trail": []}
        self.discovered = []      # 已发现但未访问的同源 URL
        self.visited = set()
        self.actions = []
        self._active = None
        self._last_action = ""
        # 正在执行的动作描述：错误可能在动作执行途中触发，记录证据时要把这一步也算进轨迹
        self._pending_action = None
        # 本轮「同一页面状态」下每个可交互元素被选中的次数：越常被点，权重越低，
        # 避免像纯均匀随机那样反复点同一个按钮、而有的按钮一次都点不到。
        self._pick_counts = {}

    # ---------- 事件处理（错误捕获） ----------

    def _instrument(self, page):
        page.on("pageerror", self._on_pageerror)
        page.on("console", self._on_console)
        page.on("requestfailed", self._on_requestfailed)
        page.on("response", self._on_response)
        page.on("crash", self._on_crash)
        page.on("dialog", self._on_dialog)

    def _record(self, kind, message, stack="", extra=None, page=None):
        page = page or self._active
        url, title = "", ""
        try:
            url = page.url
        except Exception:
            pass
        try:
            title = page.title()
        except Exception:
            pass
        trail = list(self.current["trail"])
        if self._pending_action:
            trail.append(self._pending_action)
        bug, is_new = self.collector.add(
            kind, message, stack=stack, url=url, page_title=title,
            step=self.current["step"], trail=trail, extra=extra)
        self.log(f"  [bug] {bug['id']} {bug['kind_label']}：{bug['title']}" + ("（新）" if is_new else f"（第 {bug['count']} 次）"))
        return bug

    def _on_pageerror(self, err):
        try:
            msg = getattr(err, "message", None) or str(err)
            stack = getattr(err, "stack", "") or ""
            self._record("js_error", msg, stack)
        except Exception:
            pass

    def _on_console(self, msg):
        try:
            if msg.type != "error":
                return
            text = msg.text or ""
            # 浏览器对 4xx/5xx 资源也会打一条 console.error，交给 response/requestfailed 统一记录，
            # 否则每个 404（例如 favicon）都会变成一个「Bug」，是噪声。
            if text.startswith("Failed to load resource"):
                return
            loc = msg.location or {}
            stack = ""
            if loc.get("url"):
                stack = f"    at {loc.get('url')}:{int(loc.get('lineNumber') or 0) + 1}:{int(loc.get('columnNumber') or 0) + 1}"
            self._record("console_error", text, stack)
        except Exception:
            pass

    def _on_requestfailed(self, req):
        try:
            failure = req.failure or ""
            if "ERR_ABORTED" in failure:   # 导航打断的请求属正常现象
                return
            self._record("network_failed", f"{failure} — {req.method} {req.url}", "",
                         extra={"request_url": req.url})
        except Exception:
            pass

    def _on_response(self, resp):
        try:
            if resp.status >= 500:
                self._record("http_5xx",
                             f"HTTP {resp.status} {resp.status_text or ''} — {resp.request.method} {resp.url}", "",
                             extra={"status": resp.status, "request_url": resp.url})
        except Exception:
            pass

    def _on_crash(self, page):
        print(f"{now_iso()} 页面崩溃：{getattr(page, 'url', '')}")
        try:
            self._record("page_crash", "页面渲染进程崩溃（page crash）", "", page=page)
        except Exception:
            pass

    def _on_dialog(self, dialog):
        try:
            self.log(f"  对话框（自动取消）：{dialog.type} - {(dialog.message or '')[:80]}")
            dialog.dismiss()
        except Exception:
            pass

    def _on_new_page(self, new_page):
        # 新标签页/弹窗：同样挂上错误监听，后续会切换过去操作
        try:
            self._instrument(new_page)
            self.log(f"  打开了新窗口/标签页：{new_page.url}")
        except Exception:
            pass

    # ---------- 探索主循环 ----------

    def run(self):
        rnd = random.Random(self.seed)
        started = time.time()
        last_step = 0
        self.log(f"开始探索：{self.base_url}（步数 {self.steps}，随机种子 {self.seed}，"
                 f"{'无头模式' if self.headless else '显示浏览器窗口'}）")

        with sync_playwright() as p:
            browser = _launch(p, self.headless)
            context = browser.new_context(viewport={"width": 1366, "height": 860},
                                          ignore_https_errors=True, locale="zh-CN")
            context.set_default_timeout(2500)
            page = context.new_page()
            self._active = page
            self._instrument(page)
            context.on("page", self._on_new_page)

            try:
                page.goto(self.base_url, wait_until="load", timeout=20000)
            except Exception as e:
                browser.close()
                raise RuntimeError(f"无法打开待测页面 {self.base_url}：{str(e).splitlines()[0][:200]}")

            self.visited.add(self._clean_url(page.url))
            self.log(f"已打开页面：{page.url}（标题：{self._safe_title(page)}）")

            try:
                for step in range(1, self.steps + 1):
                    if self.should_stop():
                        self.log("收到停止信号，提前结束探索")
                        break
                    self.current["step"] = step
                    last_step = step
                    self._active = self._ensure_page(context, page)
                    self._do_step(rnd)
                    self._flush_screenshots()
                    try:
                        cur_url = self._active.url
                    except Exception:
                        cur_url = ""
                    self.on_progress(step, self.steps, {
                        "action": self._last_action,
                        "url": cur_url,
                        "bugs": len(self.collector.bugs),
                    })
                    time.sleep(0.02)
            finally:
                summary = {
                    "steps_done": last_step,
                    "seed": self.seed,
                    "elapsed_sec": round(time.time() - started, 1),
                    "urls_visited": sorted(u for u in self.visited if u)[:100],
                    "actions_total": len(self.actions),
                    "bugs_found": len(self.collector.bugs),
                }
                try:
                    browser.close()
                except Exception:
                    pass
        return summary

    # ---------- 单步操作 ----------

    def _ensure_page(self, context, page):
        """返回一个可用的活动页面：优先最新打开的弹窗，否则原页面；被关了就新开。"""
        try:
            pages = [pg for pg in context.pages if not pg.is_closed()]
            if not pages:
                pg = context.new_page()
                self._instrument(pg)
                pg.goto(self.base_url, wait_until="load", timeout=15000)
                self.current["trail"] = []
                return pg
            if self._active is not None and not self._active.is_closed() and self._active in pages:
                return self._active
            return pages[-1]
        except Exception:
            try:
                pg = context.new_page()
                self._instrument(pg)
            except Exception:
                return page
            return pg

    def _do_step(self, rnd):
        page = self._active
        try:
            items = page.evaluate(SNAPSHOT_JS)
        except Exception:
            return
        if not isinstance(items, list):
            return

        # 收集同源链接，作为「直接跳转」的目标
        for it in items:
            href = it.get("href") or ""
            if href:
                absu = self._abs(href, page.url)
                if absu and absu not in self.visited and absu not in self.discovered:
                    self.discovered.append(absu)

        candidates = [it for it in items if it.get("kind") in ("click", "fill", "select")]
        r = rnd.random()

        if not candidates:
            self._goto_or_reload(page, rnd)
            return

        if r < 0.70 or not self.discovered:
            self._act_on(page, self._choose(rnd, candidates), rnd)
        elif r < 0.78:
            self._go_back(page)
        elif r < 0.88:
            self._reload(page)
        else:
            target = self.discovered.pop(rnd.randrange(len(self.discovered)))
            self._goto(page, target)

    def _key(self, it):
        if it.get("id"):
            return f'{it["kind"]}:{it["tag"]}#{it["id"]}'
        return f'{it["kind"]}:{it["tag"]}:{it.get("name", "")}:{(it.get("text") or "")[:16]}'

    def _choose(self, rnd, candidates):
        """按 1/(1+已选次数)^1.6 加权随机：优先点还没点过的元素，但保留随机性。"""
        weights = []
        for it in candidates:
            n = self._pick_counts.get(self._key(it), 0)
            weights.append(1.0 / ((1 + n) ** 1.6))
        it = rnd.choices(candidates, weights=weights, k=1)[0]
        k = self._key(it)
        self._pick_counts[k] = min(6, self._pick_counts.get(k, 0) + 1)
        return it

    def _act_on(self, page, it, rnd):
        loc = page.locator(f'[data-wt-idx="{it["idx"]}"]').first
        desc = self._describe(it)
        ok = False
        if it["kind"] == "click":
            self._pending_action = desc
            try:
                loc.click(timeout=2000)
                ok = True
            except PWError:
                try:
                    loc.click(force=True, timeout=1200)
                    ok = True
                except PWError:
                    ok = False
        elif it["kind"] == "fill":
            val = rnd.choice(FILL_VALUES)
            desc = f'填写 {desc} = "{val}"'
            self._pending_action = desc
            try:
                loc.fill(val, timeout=2000)
                ok = True
                if rnd.random() < 0.35:
                    desc2 = desc + " 并回车"
                    self._pending_action = desc2
                    try:
                        loc.press("Enter", timeout=1500)
                        desc = desc2
                    except PWError:
                        self._pending_action = desc
            except PWError:
                ok = False
        elif it["kind"] == "select":
            desc = f"选择 {desc} 的任一选项"
            self._pending_action = desc
            try:
                loc.evaluate(SELECT_JS)
                ok = True
            except PWError:
                ok = False

        self._last_action = desc + ("" if ok else "（失败，已跳过）")
        if not ok:
            self._pending_action = None
            self.log(f"  [{self.current['step']}] 操作失败已跳过：{desc}")
            return

        self._settle(page)
        self._pending_action = None
        try:
            cur = self._clean_url(page.url)
            self.visited.add(cur)
        except Exception:
            cur = ""
        self.current["trail"].append(desc)
        if len(self.current["trail"]) > 25:
            self.current["trail"] = self.current["trail"][-25:]
        self.actions.append({"seq": self.current["step"], "action": it["kind"], "desc": desc,
                             "ok": True, "url": cur})

    def _go_back(self, page):
        self._last_action = "浏览器后退"
        self._pending_action = "浏览器后退"
        try:
            page.go_back(timeout=3000)
            self._settle(page)
        except PWError:
            pass
        self._pending_action = None
        self.current["trail"] = ["浏览器后退"]
        self._pick_counts = {}
        try:
            self.visited.add(self._clean_url(page.url))
        except Exception:
            pass
        self.actions.append({"seq": self.current["step"], "action": "back", "desc": "浏览器后退",
                             "ok": True, "url": self._clean_url(page.url)})

    def _reload(self, page):
        self._last_action = "刷新页面"
        self._pending_action = "刷新页面"
        try:
            page.reload(timeout=5000)
            self._settle(page)
        except PWError:
            pass
        self._pending_action = None
        self.current["trail"] = ["刷新页面"]
        self._pick_counts = {}
        self.actions.append({"seq": self.current["step"], "action": "reload", "desc": "刷新页面",
                             "ok": True, "url": self._clean_url(page.url)})

    def _goto(self, page, url):
        self._last_action = f"打开 {url}"
        self._pending_action = f"直接打开 {url}"
        try:
            page.goto(url, wait_until="load", timeout=8000)
            self._settle(page)
        except PWError:
            pass
        self._pending_action = None
        self.current["trail"] = [f"直接打开 {url}"]
        self._pick_counts = {}
        self.visited.add(self._clean_url(url))
        self.actions.append({"seq": self.current["step"], "action": "goto", "desc": f"打开 {url}",
                             "ok": True, "url": self._clean_url(url)})

    def _goto_or_reload(self, page, rnd):
        if self.discovered and rnd.random() < 0.6:
            self._goto(page, self.discovered.pop(rnd.randrange(len(self.discovered))))
        elif rnd.random() < 0.5:
            self._go_back(page)
        else:
            self._reload(page)

    # ---------- 小工具 ----------

    def _settle(self, page):
        """给异步渲染/事件回调一点时间，同时把 Playwright 的事件队列抽干（错误回调在这里触发）。"""
        try:
            page.wait_for_timeout(random.randint(60, 160))
        except Exception:
            pass

    def _flush_screenshots(self):
        if not self.screenshot_dir:
            self.collector.pop_pending_shots()
            return
        for bug_id in self.collector.pop_pending_shots():
            path = self.screenshot_dir / f"{bug_id}.png"
            try:
                self._active.screenshot(path=str(path), timeout=3000)
                self.collector.set_screenshot(bug_id, f"screenshots/{bug_id}.png")
            except Exception:
                pass

    def _describe(self, it):
        tag = it.get("tag", "?")
        sel = tag + (f"#{it['id']}" if it.get("id") else "")
        text = (it.get("text") or "").strip()
        if text:
            return f"{sel} 「{text}」"
        if it.get("name"):
            return f"{sel}[name={it['name']}]"
        return sel

    def _abs(self, href, base):
        try:
            if href.startswith(("javascript:", "mailto:", "tel:", "#")):
                return None
            u = urljoin(base, href)
            pu, pb = urlparse(u), urlparse(base)
            if pu.scheme not in ("http", "https") or pu.netloc != pb.netloc:
                return None
            return u.split("#")[0]
        except Exception:
            return None

    @staticmethod
    def _clean_url(url):
        try:
            u = (url or "").split("#")[0]
            return "" if u.startswith("about:") else u
        except Exception:
            return url or ""

    @staticmethod
    def _safe_title(page):
        try:
            return (page.title() or "")[:60]
        except Exception:
            return ""
