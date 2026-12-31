"""错误的归一化、签名去重与 Bug 收集器。

设计要点（与课件 L0 的评估术语对应）：
- 同一条错误会被探索过程反复触发（比如每次点「添加」都抛同样的异常），
  必须按「签名 signature」合并，否则报告会被重复项淹没；
- 签名 = 错误类型 + 归一化后的首行消息 + 堆栈顶部帧（文件名:行号），
  这样同一处代码抛的同类错误合并，而不同位置的错误不会被误合并。
"""
import hashlib
import re

from .util import now_iso

KIND_LABELS = {
    "js_error": "未捕获异常",
    "console_error": "控制台错误",
    "network_failed": "请求失败",
    "http_5xx": "服务端 5xx",
    "page_crash": "页面崩溃",
    "crash": "应用崩溃",
    "anr": "应用无响应（ANR）",
}

# 未标注 LLM 严重性时的默认级别（按「是否直接导致功能中断」粗分）
KIND_SEVERITY = {
    "js_error": "high",
    "http_5xx": "high",
    "page_crash": "high",
    "crash": "high",
    "anr": "high",
    "console_error": "medium",
    "network_failed": "medium",
}


def first_line(text: str) -> str:
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if ln:
            return ln[:300]
    return ""


def normalize_message(message: str) -> str:
    """把会随手变化的部分抹平，避免同一条错误因数值不同被拆成多条。"""
    s = first_line(message)
    s = re.sub(r"0x[0-9a-fA-F]+", "0x?", s)       # 十六进制地址
    s = re.sub(r"\b\d{5,}\b", "#", s)             # 长数字（时间戳、自增 ID 等）
    s = re.sub(r"\s+", " ", s).strip()
    return s


def top_frame(stack: str) -> str:
    """取堆栈里第一处「文件:行号」：先认 Java/Android 帧（at a.b.C.m(Foo.java:12)），
    再认 Web 帧（app.js:12:5）。拿不到返回空串。"""
    m = re.search(r"at\s+[\w.$<>]+\(([\w$]+\.(?:java|kt)):(\d+)\)", stack or "")
    if m:
        return f"{m.group(1)}:{m.group(2)}"
    for ln in (stack or "").splitlines():
        m = re.search(r"([^\s()]+?):(\d+):(\d+)", ln)
        if not m:
            continue
        path = m.group(1)
        if ("/" not in path) and ("\\" not in path) and not path.endswith(".js"):
            continue
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        return f"{name}:{m.group(2)}"
    return ""


def make_signature(kind: str, message: str, stack: str = "") -> str:
    raw = f"{kind}|{normalize_message(message)}|{top_frame(stack)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


def default_title(kind: str, message: str) -> str:
    t = normalize_message(message)
    return t[:120] if t else KIND_LABELS.get(kind, kind)


class BugCollector:
    """线程内收集错误事件，按签名合并成 Bug 列表。"""

    def __init__(self):
        self.bugs = []          # 有序的 Bug 字典列表（BUG-001 起编号）
        self.by_sig = {}        # signature -> bug
        self.pending_shots = []  # 新 Bug 待补截图的 id

    def add(self, kind, message, stack="", url="", page_title="", step=0, trail=None, extra=None):
        """记录一次错误事件；返回 (bug, is_new)。"""
        sig = make_signature(kind, message, stack)
        trail = list(trail or [])
        if sig in self.by_sig:
            b = self.by_sig[sig]
            b["count"] += 1
            if len(b["occurrences"]) < 5:
                b["occurrences"].append({"step": step, "url": url, "trail": trail})
            return b, False

        b = {
            "id": f"BUG-{len(self.bugs) + 1:03d}",
            "signature": sig,
            "kind": kind,
            "kind_label": KIND_LABELS.get(kind, kind),
            "title": default_title(kind, message),
            "title_llm": None,
            "message": (message or "").strip()[:4000],
            "stack": (stack or "").strip()[:8000],
            "url": url,
            "page_title": page_title,
            "step": step,
            "count": 1,
            "severity": KIND_SEVERITY.get(kind, "medium"),
            "severity_source": "default",
            "first_seen": now_iso(),
            "trail": trail,
            "occurrences": [],
            "screenshot": None,
            "analysis": None,
            "extra": extra or {},
        }
        self.bugs.append(b)
        self.by_sig[sig] = b
        self.pending_shots.append(b["id"])
        return b, True

    def get(self, bug_id):
        for b in self.bugs:
            if b["id"] == bug_id:
                return b
        return None

    def pop_pending_shots(self):
        out = list(self.pending_shots)
        self.pending_shots.clear()
        return out

    def set_screenshot(self, bug_id, rel_path):
        b = self.get(bug_id)
        if b is not None:
            b["screenshot"] = rel_path
