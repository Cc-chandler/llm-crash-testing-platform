"""Android 执行引擎：adb + uiautomator2 驱动模拟器/真机做动态探索。

对应课程 L1.1 / L1.8：
  APK（目录） → 安装 → 动态执行（随机 UI 事件）→ 崩溃/ANR 发生时捕获 logcat → Bug

与网页模式（explorer.py，Playwright 驱动浏览器）并列：runner.py 按「待测目录里有没有
.apk」选择其中一套引擎；两套引擎向 report.py / llm.py 输出同构的 Bug 结构。

设计要点（踩过的坑）：
  - 崩溃检测：只认 logcat crash 缓冲区里的 "FATAL EXCEPTION" / "ANR in" 且含目标包名，
    不把 "Start proc <pkg>" 之类启动日志误当崩溃；
  - 触发崩溃的动作也要进复现轨迹：action 在点击前写入 trail（_pending_action 思想同 Web 引擎）；
  - 权限弹窗（Android 13 首次启动会弹 POST_NOTIFICATIONS）必须点「允许」否则 App 进不去；
  - 非 ASCII 路径先复制到临时英文路径，规避 Windows 下 adb 对中文路径支持差的问题。
"""
from __future__ import annotations

import glob
import logging
import os
import random
import re
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ADB_DIR_CANDIDATES = [
    r"D:\platform-tools\platform-tools",
    r"C:\platform-tools\platform-tools",
    os.path.expanduser(r"~\AppData\Local\Android\Sdk\platform-tools"),
    r"C:\Android\Sdk\platform-tools",
]

EMULATOR_CANDIDATES = [
    os.path.expanduser(r"~\AppData\Local\Android\Sdk\emulator\emulator.exe"),
    r"C:\Android\Sdk\emulator\emulator.exe",
    r"D:\Android\Sdk\emulator\emulator.exe",
]

PERMISSION_BUTTON_IDS = (
    "com.android.permissioncontroller:id/permission_allow_button",
    "com.android.permissioncontroller:id/permission_allow_foreground_only_button",
    "com.android.permissioncontroller:id/permission_allow_one_time_button",
    "com.android.permissioncontroller:id/permission_allow_all_button",
)

PERMISSION_TEXTS = (
    "Allow", "ALLOW", "允许", "始终允许", "仅在使用该应用时允许",
    "While using the app", "Only this time", "仅限这一次", "允许所有",
)


# --------------------------------------------------------------------- adb 基础

def adb_dir():
    for d in ADB_DIR_CANDIDATES:
        if os.path.isfile(os.path.join(d, "adb.exe")):
            return d
    return None


def ensure_adb():
    """让 `adb` 出现在 PATH（uiautomator2 内部会调用 adb）。"""
    if shutil.which("adb"):
        return shutil.which("adb")
    d = adb_dir()
    if d:
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
        return os.path.join(d, "adb")
    return None


def adb(args, timeout=20):
    """执行 adb 命令（带超时，防 adb server 卡死时平台挂起）。"""
    exe = ensure_adb() or "adb"
    try:
        r = subprocess.run([exe] + list(args), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return r
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([exe] + list(args), 1, "", "timeout")


def list_devices():
    """返回 [{'serial': ..., 'state': 'device'|'offline'|'unauthorized'}]。"""
    r = adb(["devices"], timeout=10)
    out = []
    for line in (r.stdout or "").splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2:
            out.append({"serial": parts[0], "state": parts[1]})
    return out


def find_emulator():
    for p in EMULATOR_CANDIDATES:
        if os.path.isfile(p):
            return p
    return shutil.which("emulator")


def default_avd():
    av = os.environ.get("WEBTEST_AVD", "").strip()
    if av:
        return av
    emu = find_emulator()
    if emu:
        try:
            r = subprocess.run([emu, "-list-avds"], capture_output=True, text=True, timeout=15)
            names = [x.strip() for x in (r.stdout or "").splitlines() if x.strip() and not x.startswith("INFO")]
            if names:
                return names[0]
        except Exception:
            pass
    return "wt_api33"


def wait_for_device(serial_hint=None, timeout=240, log=None):
    """等设备进入 device 状态并完成开机（sys.boot_completed=1）。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        devs = list_devices()
        ready = [d for d in devs if d["state"] == "device"]
        if ready:
            serial = (serial_hint if serial_hint and any(d["serial"] == serial_hint for d in ready)
                      else ready[0]["serial"])
            b = adb(["-s", serial, "shell", "getprop", "sys.boot_completed"], timeout=8).stdout.strip()
            if b == "1":
                return serial
        time.sleep(2)
    return None


def start_emulator(log=None, headless=True, timeout=240):
    """没有可用设备时尝试启动 AVD；返回 serial，失败抛 RuntimeError。"""
    log = log or (lambda *_: None)
    emu = find_emulator()
    if not emu:
        raise RuntimeError(
            "未检测到 Android 设备，也未找到模拟器（emulator.exe）。"
            "请：①连接真机并打开 USB 调试；或 ②在 Android SDK 中安装 emulator 并创建 AVD。")
    avd = default_avd()
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.path.dirname(os.path.dirname(emu))
    env = dict(os.environ)
    env["ANDROID_SDK_ROOT"] = sdk
    env.setdefault("ANDROID_AVD_HOME", os.path.expanduser("~/.android/avd"))
    flags = ["-avd", avd, "-no-audio", "-no-boot-anim", "-no-snapshot",
             "-gpu", "swiftshader_indirect"]
    if headless:
        flags.insert(1, "-no-window")
    log(f"未检测到设备，启动模拟器 {avd}（约 30 秒）…")
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([emu] + flags, env=env, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, **kw)
    serial = wait_for_device(timeout=timeout, log=log)
    if not serial:
        raise RuntimeError(f"等待模拟器开机超时（{timeout}s）。可手动启动 AVD 后重试。")
    return serial


def ensure_device(log=None, headless=True, timeout=240):
    """返回 (serial, launched_by_us)。"""
    ensure_adb()
    devs = list_devices()
    ready = [d for d in devs if d["state"] == "device"]
    if ready:
        return ready[0]["serial"], False
    if any(d["state"] == "unauthorized" for d in devs):
        raise RuntimeError("检测到设备但尚未授权 USB 调试：请在手机上点『允许 USB 调试』后重试。")
    if any(d["state"] == "offline" for d in devs):
        serial = wait_for_device(timeout=60, log=log)
        if serial:
            return serial, False
    serial = start_emulator(log=log, headless=headless, timeout=timeout)
    return serial, True


def device_info():
    """给 Web 界面的设备状态条用（不抛异常）。"""
    ensure_adb()
    devs = list_devices()
    out = {"adb": ensure_adb() is not None, "devices": devs,
           "emulator": find_emulator(), "avd": default_avd()}
    return out


# --------------------------------------------------------------------- APK 工具

def _single_apk(target_dir):
    """用户直接填了一个 .apk 文件路径（而不是目录）时，返回该文件路径。"""
    p = str(target_dir)
    return p if p.lower().endswith(".apk") and os.path.isfile(p) else None


def has_apks(target_dir):
    if _single_apk(target_dir):
        return True
    try:
        return bool(glob.glob(os.path.join(str(target_dir), "*.apk")))
    except Exception:
        return False


def list_apks(target_dir):
    if _single_apk(target_dir):
        return [str(target_dir)]
    return sorted(glob.glob(os.path.join(str(target_dir), "*.apk")))


def get_package(apk_path):
    """Androguard 解析包名（静默 loguru 输出）。"""
    try:
        from loguru import logger as _lg
        _lg.remove()
    except Exception:
        pass
    logging.getLogger("androguard").setLevel(logging.CRITICAL)
    from androguard.core.apk import APK
    return APK(str(apk_path)).get_package()


def get_app_label(apk_path):
    try:
        from androguard.core.apk import APK
        return APK(str(apk_path)).get_app_name() or ""
    except Exception:
        return ""


def install_apk(d, apk_path):
    """安装 APK；非 ASCII 路径先复制到临时英文路径（Windows 下 adb 对中文路径支持差）。"""
    target = str(apk_path)
    if not target.isascii():
        tmp_dir = tempfile.mkdtemp(prefix="apk_")
        target = os.path.join(tmp_dir, "app_under_test.apk")
        shutil.copy(apk_path, target)
    d.app_install(target)
    return True


def resolve_launcher(pkg, serial=None):
    """解析应用的 LAUNCHER Activity（返回 "包名/Activity"），解析不到返回空串。"""
    r = adb(_sargs(serial, ["shell", "cmd", "package", "resolve-activity", "--brief",
                            "-c", "android.intent.category.LAUNCHER", pkg]), timeout=15)
    for ln in (r.stdout or "").splitlines():
        ln = ln.strip()
        if "/" in ln and " " not in ln:
            return ln
    return ""


def resolve_main_activity(pkg, serial=None):
    """LAUNCHER 别名被应用禁用时的兜底：从 dumpsys package 的 Resolver Table 里
    找一个带 android.intent.action.MAIN 的 Activity（优先名字以 MainActivity 结尾的）。"""
    r = adb(_sargs(serial, ["shell", "dumpsys", "package", pkg]), timeout=20)
    lines = (r.stdout or "").splitlines()
    best = ""
    for i, raw in enumerate(lines):
        parts = raw.strip().split()
        comp = next((x for x in parts if x.startswith(pkg + "/")), "")
        if not comp:
            continue
        block = []
        for ln2 in lines[i + 1:i + 10]:
            t = ln2.strip()
            if not t:
                break
            if t.startswith("Action:") or t.startswith("Category:"):
                block.append(t)
                continue
            break
        if any("android.intent.action.MAIN" in b for b in block):
            if comp.split("/")[-1].endswith("MainActivity"):
                return comp
            best = best or comp
    return best


def start_app(pkg, serial=None):
    """启动应用。优先用 am start 直接拉起解析到的 LAUNCHER Activity；
    有些应用会禁用桌面别名/图标（如 Clash 的「隐藏图标」），此时 monkey 解析不到入口会失败，
    所以不能只依赖 monkey：解析不到 LAUNCHER 时再从 dumpsys 里找 MAIN Activity。返回是否成功发起启动。"""
    comp = resolve_launcher(pkg, serial) or resolve_main_activity(pkg, serial)
    if comp:
        r = adb(_sargs(serial, ["shell", "am", "start", "-n", comp]), timeout=20)
        out = (r.stdout or "") + (r.stderr or "")
        if "Error" not in out:
            return True
    r = adb(_sargs(serial, ["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"]), timeout=20)
    return "Events injected: 1" in (r.stdout or "")


def clear_crash_buffer():
    adb(["logcat", "-c", "-b", "crash"], timeout=10)
    adb(["logcat", "-c", "-b", "system"], timeout=10)


# u2 的 click()/swipe() 在 3.x 里会等界面 idle（实测 ~10 秒/次），改用 adb shell input（约 0.4 秒）
def _sargs(serial, args):
    return (["-s", serial] if serial else []) + list(args)


def input_tap(x, y, serial=None):
    return adb(_sargs(serial, ["shell", "input", "tap", str(int(x)), str(int(y))]), timeout=10)


def input_swipe(x1, y1, x2, y2, dur_ms=180, serial=None):
    return adb(_sargs(serial, ["shell", "input", "swipe", str(int(x1)), str(int(y1)),
                               str(int(x2)), str(int(y2)), str(int(dur_ms))]), timeout=10)


def input_key(keycode, serial=None):
    return adb(_sargs(serial, ["shell", "input", "keyevent", str(keycode)]), timeout=10)


_CRASH_SPLIT = re.compile(r"(?=E AndroidRuntime.*FATAL EXCEPTION)")
_JAVA_EXC = re.compile(
    r"((?:java|android|kotlin|javax|org)\.[\w.$]+(?:Exception|Error|Throwable)[^\n]*)")


def detect_crash(package, log_text=None):
    """从 logcat crash/system 缓冲里找目标包的 FATAL EXCEPTION / ANR 块。
    只认真正的崩溃/ANR 块，避免把 "Start proc <pkg>"、输入分发超时提示误报成崩溃/ANR。"""
    if log_text is None:
        r = adb(["logcat", "-d", "-b", "crash", "-b", "system"], timeout=20)
        log_text = r.stdout or ""
    # 1) FATAL EXCEPTION 崩溃块
    blocks = _CRASH_SPLIT.split(log_text)
    crash_blocks = [b.strip() for b in blocks
                    if "FATAL EXCEPTION" in b and package in b]
    # 也兼容没有 "E AndroidRuntime" 前缀的块（个别 ROM / 系统 ANR 格式）
    if not crash_blocks:
        for m in re.finditer(r"(?:FATAL EXCEPTION)[\s\S]{0,4000}", log_text):
            seg = m.group(0)
            if package in seg:
                crash_blocks.append(seg.strip())
    if crash_blocks:
        return crash_blocks[-1]
    # 2) 真 ANR：只认 ActivityManager 的 "ANR in <包名>"。
    #    WindowManager 的 "ANR in Window{... Waited ... for FocusEvent}" 只是窗口焦点超时的
    #    系统提示（崩溃/切换窗口时很常见），后面通常紧跟 "Crashing app skipping ANR"，不算 ANR。
    pat = re.compile(r"ANR in\s+" + re.escape(package) + r"(?![\w.])")
    for m in pat.finditer(log_text):
        seg = log_text[m.start(): m.start() + 4000]
        if "skipping ANR" in seg[:500]:
            continue
        return seg.strip()
    return None


def crash_kind(block):
    if "FATAL EXCEPTION" in block:
        return "crash"
    if "ANR in" in block:
        return "anr"
    return "crash"


_LOGCAT_PREFIX = re.compile(r"^[EWIDV]\s+[\w.$]+:\s*")


def _clean_log_line(line):
    return _LOGCAT_PREFIX.sub("", (line or "").strip()).strip()


def crash_message(block, kind=None):
    """生成给 Bug 卡片/签名用的消息：'FATAL EXCEPTION: main | java.lang.NullPointerException: ...'"""
    kind = kind or crash_kind(block)
    lines = [_clean_log_line(l) for l in block.splitlines() if l.strip()]
    if kind == "anr":
        for l in lines:
            if "ANR in" in l:
                return l.split("ANR in", 1)[1].strip()[:300] or "ANR"
        return "ANR"
    fatal = next((l for l in lines if "FATAL EXCEPTION" in l), "")
    exc = ""
    m = _JAVA_EXC.search(block)
    if m:
        exc = _clean_log_line(m.group(1))
    if not exc:
        for l in lines:
            if "Caused by:" in l:
                exc = l.split("Caused by:", 1)[1].strip()
                break
    parts = [p for p in (fatal, exc) if p]
    if parts:
        return " | ".join(parts)[:500]
    return lines[0][:300] if lines else "FATAL EXCEPTION"


# --------------------------------------------------------------------- 界面树解析

def parse_clickables(xml_text):
    """dump_hierarchy() → 可点击控件列表（含中心点坐标与语义 key）。"""
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return []
    out = []
    for node in root.iter("node"):
        if node.get("clickable") != "true":
            continue
        b = node.get("bounds", "")
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", b or "")
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 - x1 < 8 or y2 - y1 < 8:
            continue
        text = re.sub(r"\s+", " ", node.get("text", "")).strip()
        desc = re.sub(r"\s+", " ", node.get("content-desc", "")).strip()
        rid = (node.get("resource-id", "") or "").strip()
        cls = (node.get("class", "") or "").strip()
        label = text or desc or (rid.split("/")[-1] if rid else "") or cls.split(".")[-1]
        key = f"text:{text}" if text else (f"desc:{desc}" if desc else (f"id:{rid}" if rid else f"cls:{cls}@{b}"))
        out.append({"x": (x1 + x2) // 2, "y": (y1 + y2) // 2, "label": label,
                    "key": key, "cls": cls, "bounds": b})
    return out


def filter_system_bars(widgets, screen_h):
    """剔除系统状态栏/导航栏上的按钮（Back / Home / Overview）。
    dump_hierarchy 会把底部导航栏也返回，不剔除的话探索会不停「点 Home」把 App 顶到后台。"""
    if not screen_h:
        return list(widgets)
    top = int(screen_h * 0.02)
    bottom = int(screen_h * 0.92)
    return [w for w in widgets if top < w["y"] < bottom]


# --------------------------------------------------------------------- 探索器

class AndroidExplorer:
    """对目录下所有 APK 做随机探索并捕获崩溃。接口与 explorer.Explorer 对齐。"""

    def __init__(self, target_dir, steps=40, seed=None, headless=True, collector=None,
                 on_progress=None, log=None, should_stop=None, screenshot_dir=None,
                 serial=None, avd=None):
        self.target_dir = str(target_dir)
        self.apks = list_apks(self.target_dir)
        self.steps = int(steps)
        self.seed = seed
        self.headless = bool(headless)
        self.collector = collector
        self.on_progress = on_progress or (lambda *a, **k: None)
        self.log = log or (lambda *_: None)
        self.should_stop = should_stop or (lambda: False)
        self.screenshot_dir = Path(screenshot_dir) if screenshot_dir else None
        if self.screenshot_dir:
            self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        self.serial = serial
        self.avd = avd
        self.rng = random.Random(seed) if seed is not None else random.Random()
        self.actions = []
        self.trail = []
        self.visited = set()
        self._weights = {}
        self.last_activity = ""
        self._front_pkg = ""
        self.current = {"step": 0, "trail": []}
        # 各项检测/处理的计数（写进 summary["checks"]，报告里逐项展示）
        self.checks = {
            "taps": 0, "swipes": 0, "backs": 0, "widgets_seen": 0,
            "permission_dialogs": 0, "crash_dialogs": 0, "restarts": 0,
            "crash_hits": 0, "anr_hits": 0, "skipped_not_front": 0,
        }

    # ---- 对外入口 ----
    def run(self):
        t0 = time.time()
        ensure_adb()
        if not self.apks:
            raise RuntimeError("待测目录里没有 .apk 文件")
        serial, launched = ensure_device(log=self.log, headless=self.headless)
        import uiautomator2 as u2
        self.d = d = u2.connect(serial)
        dev = {"serial": serial, "android": str(d.info.get("sdkInt", ""))}
        self.log(f"设备已连接：{serial}（Android API {dev['android']}）")

        n = len(self.apks)
        per = max(5, self.steps // n)
        total = per * n
        done = 0
        packages = []
        try:
            for apk in self.apks:
                if self.should_stop():
                    break
                name = Path(apk).name
                self.log(f"解析并安装 {name} …")
                try:
                    pkg = get_package(apk)
                except Exception as e:
                    self.log(f"跳过 {name}：解析包名失败 {type(e).__name__}: {e}")
                    continue
                packages.append(pkg)
                self.log(f"包名：{pkg}")
                try:
                    install_apk(d, apk)
                except Exception as e:
                    self.log(f"跳过 {name}：安装失败 {type(e).__name__}: {e}")
                    continue
                clear_crash_buffer()
                try:
                    start_app(pkg, serial=self.serial)
                except Exception as e:
                    self.log(f"启动失败：{e}")
                time.sleep(1.0)
                self._ensure_front(d, pkg, timeout=10.0)
                self._wait_ui(d, pkg=pkg)
                self._leave_permission_dialog(auto=True)
                self.trail = []
                self._weights = {}
                self.last_activity = ""
                self._front_pkg = pkg
                for i in range(per):
                    if self.should_stop():
                        break
                    done += 1
                    self.current["step"] = done
                    self._check_foreground(d, pkg, done)
                    self._leave_permission_dialog()
                    desc = self._do_action(d, pkg)
                    if not desc.startswith("（"):
                        self.trail.append(desc)
                        self.trail = self.trail[-14:]
                    self.actions.append({"seq": done, "action": "ui", "desc": desc,
                                         "ok": True, "package": pkg,
                                         "activity": self._short_activity(d)})
                    self.on_progress(done, total, {
                        "action": desc,
                        "url": self._progress_url(pkg),
                        "bugs": len(self.collector.bugs) if self.collector else 0,
                    })
                    time.sleep(self.rng.uniform(0.35, 0.75))
                try:
                    d.app_stop(pkg)
                except Exception:
                    pass
        finally:
            if self.screenshot_dir:
                try:
                    (self.screenshot_dir / "_last.png").unlink()
                except OSError:
                    pass
            if packages:
                for pkg in packages:
                    try:
                        self.d.app_stop(pkg)
                    except Exception:
                        pass
        summary = {
            "steps_done": done,
            "urls_visited": sorted(self.visited)[:100],
            "actions_total": len(self.actions),
            "bugs_found": len(self.collector.bugs) if self.collector else 0,
            "elapsed_sec": round(time.time() - t0, 1),
            "seed": self.seed,
            "device": serial,
            "android_sdk": str(d.info.get("sdkInt", "")),
            "packages": packages,
            "checks": dict(self.checks),
        }
        self.log(f"Android 探索完成：{done} 步，{len(packages)} 个应用，{summary['bugs_found']} 个 Bug，"
                 f"{summary['elapsed_sec']} 秒")
        return summary

    # ---- 内部步骤 ----
    def _progress_url(self, pkg):
        """进度条里展示的当前界面：应用不在前台时明确标注。"""
        try:
            cur = self.d.app_current() or {}
        except Exception:
            return pkg
        if cur.get("package") != pkg:
            return f"{pkg} · （应用不在前台）"
        return f"{pkg} · {self._short_activity(self.d)}"

    def _short_activity(self, d):
        try:
            cur = d.app_current() or {}
            act = cur.get("activity") or ""
            pkg = cur.get("package") or ""
            if act.startswith("."):
                return f"{pkg}{act}"
            return act or pkg
        except Exception:
            return ""

    def _check_foreground(self, d, pkg, step):
        """应用不在前台 → 先看是否权限弹窗；再抓崩溃日志；都不是则重新拉起。"""
        try:
            cur = d.app_current() or {}
        except Exception:
            return
        cp = cur.get("package") or ""
        act = cur.get("activity") or ""
        if cp == pkg:
            self.visited.add(act or cp)
            if act and "launcher" not in act:
                self.last_activity = act
            return
        if self._leave_permission_dialog():
            return
        block = detect_crash(pkg)
        if block:
            kind = crash_kind(block)
            self.checks["crash_hits" if kind == "crash" else "anr_hits"] += 1
            msg = crash_message(block, kind)
            # 崩溃后当前界面已是桌面/系统弹窗：出错界面用崩溃前最后停留的 Activity
            where = self.last_activity or (act if act and "launcher" not in (cp or "") else "") or "（崩溃后界面）"
            bug, is_new = self.collector.add(
                kind, msg, stack=block, url=f"{pkg} / {where}",
                page_title=pkg, step=step, trail=list(self.trail),
                extra={"package": pkg, "device": self.serial})
            self.log(f"[!] 捕获{'崩溃' if kind == 'crash' else ' ANR'}：{msg[:110]}")
            if is_new:
                self._shot(d, bug["id"])
            # 清掉已消费的日志，避免同一块日志在后续每一步被重复计一次
            clear_crash_buffer()
            self.trail = []
            self.last_activity = ""
            self._ensure_front(d, pkg)
            self._wait_ui(d, pkg=pkg)
        else:
            # 不是崩溃（按了返回键退出 / 开了别的应用）：重新拉起继续探索
            self.trail = []
            self.last_activity = ""
            self._ensure_front(d, pkg)
            self._wait_ui(d, pkg=pkg)

    @staticmethod
    def _looks_like_crash_dialog(widgets):
        """当前界面是不是「XX 屡次停止运行」的崩溃弹窗（不能当普通按钮点）。"""
        labels = {(w.get("label") or "").strip() for w in widgets}
        return bool(labels & {"Close app", "关闭应用", "App info", "应用信息"})

    def _dismiss_system_dialog(self):
        """崩溃/无响应提示弹窗（"XX 屡次停止运行"）：点「关闭应用」让它消失。"""
        try:
            xml = self.d.dump_hierarchy()
            root = ET.fromstring(xml)
        except Exception:
            return False
        for node in root.iter("node"):
            txt = (node.get("text") or "").strip()
            if txt in ("Close app", "关闭应用", "确定", "OK"):
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds", "") or "")
                if m:
                    x1, y1, x2, y2 = map(int, m.groups())
                    try:
                        input_tap((x1 + x2) // 2, (y1 + y2) // 2, serial=self.serial)
                    except Exception:
                        return False
                    time.sleep(0.5)
                    self.checks["crash_dialogs"] += 1
                    return True
        return False

    def _ensure_front(self, d, pkg, timeout=8.0):
        """确保目标包回到前台：崩溃弹窗点掉、桌面则重新拉起。返回是否成功。"""
        t0 = time.time()
        restarts = 0
        while time.time() - t0 < timeout:
            try:
                cur = d.app_current() or {}
            except Exception:
                cur = {}
            cp = cur.get("package") or ""
            if cp == pkg:
                return True
            if "permissioncontroller" in cp:
                self._leave_permission_dialog()
            if cp == "android":
                self._dismiss_system_dialog()
            if (restarts == 0 or time.time() - t0 > 2.5) and restarts < 2:
                restarts += 1
                self.checks["restarts"] += 1
                try:
                    start_app(pkg, serial=self.serial)
                except Exception:
                    pass
            time.sleep(0.4)
        return False

    def _widgets(self, d):
        """当前界面的可点击控件（已剔除系统导航栏）。"""
        try:
            xml = d.dump_hierarchy()
        except Exception:
            return []
        try:
            _, h = d.window_size()
        except Exception:
            h = 0
        return filter_system_bars(parse_clickables(xml), h)

    def _wait_ui(self, d, timeout=8, pkg=None):
        """等 App 的界面就绪（Splash 往往只有系统导航栏，没有可点控件）。
        给了 pkg 时还要求目标应用确实在前台，避免把桌面的图标当成 App 控件去点。"""
        t0 = time.time()
        while time.time() - t0 < timeout:
            if pkg:
                try:
                    cp = (d.app_current() or {}).get("package") or ""
                except Exception:
                    cp = ""
                if cp != pkg:
                    time.sleep(0.4)
                    continue
            ws = self._widgets(d)
            if ws:
                return ws
            time.sleep(0.5)
        return []

    def _pre_shot(self, d):
        """每步操作前留一帧，崩溃后截图若已回到桌面就用这一帧顶替。"""
        if not self.screenshot_dir:
            return
        try:
            d.screenshot(str(self.screenshot_dir / "_last.png"))
        except Exception:
            pass

    def _shot(self, d, bug_id):
        if not self.screenshot_dir:
            return
        try:
            path = self.screenshot_dir / f"{bug_id}.png"
            last = self.screenshot_dir / "_last.png"
            in_app = True
            try:
                in_app = (d.app_current() or {}).get("package") == self._front_pkg
            except Exception:
                pass
            if not in_app and last.is_file():
                # 崩溃后界面已经消失：用崩溃前最后一帧作为截图
                shutil.copyfile(last, path)
            else:
                d.screenshot(str(path))
            if path.is_file():
                self.collector.set_screenshot(bug_id, f"screenshots/{bug_id}.png")
        except Exception as e:
            self.log(f"截图失败：{type(e).__name__}: {e}")

    def _leave_permission_dialog(self, auto=False):
        """处理系统权限弹窗：点『允许』，否则 App 会被挡在门外。返回是否处理了。
        不看 app_current 报的前台是谁（弹窗/桌面/应用三者经常对不上），直接看当前控件树里
        有没有权限控制器的允许按钮。"""
        d = self.d
        try:
            xml = d.dump_hierarchy()
            root = ET.fromstring(xml)
        except Exception:
            return False
        target = None
        label = ""
        for node in root.iter("node"):
            rid = (node.get("resource-id") or "").strip()
            txt = (node.get("text") or "").strip()
            npkg = node.get("package") or ""
            # 只点系统权限控制器里的按钮，避免误点被测应用里的 "Allow"
            if "permissioncontroller" not in npkg:
                continue
            if rid in PERMISSION_BUTTON_IDS or txt in PERMISSION_TEXTS:
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds", "") or "")
                if m:
                    x1, y1, x2, y2 = map(int, m.groups())
                    target = ((x1 + x2) // 2, (y1 + y2) // 2)
                    label = txt or rid.split("/")[-1]
                    break
        if not target:
            return False
        input_tap(target[0], target[1], serial=self.serial)
        self.checks["permission_dialogs"] += 1
        self._note_system_action(f"授予系统权限（{label}）")
        time.sleep(0.6)
        return True

    def _note_system_action(self, desc):
        self.trail.append(desc)
        self.trail = self.trail[-14:]
        step = self.current.get("step", 0)
        self.actions.append({"seq": step, "action": "system", "desc": desc, "ok": True,
                             "package": "permissioncontroller", "activity": ""})
        self.log(f"[{step}] 系统弹窗：{desc}")

    def _do_action(self, d, pkg):
        """一次 UI 动作：加权点击控件 / 滑动 / 返回键。"""
        try:
            cur = d.app_current() or {}
            if cur.get("package") != pkg:
                # 应用不在前台（刚崩完还没拉起来 / 被弹窗挡住）：不点，交给下一步重拉
                self.checks["skipped_not_front"] += 1
                return "（应用不在前台，跳过本次操作）"
            if cur.get("activity"):
                self.last_activity = cur["activity"]
        except Exception:
            pass
        self._pre_shot(d)
        widgets = self._widgets(d)
        self.checks["widgets_seen"] += len(widgets)
        if self._looks_like_crash_dialog(widgets):
            self._dismiss_system_dialog()
            self._note_system_action("关闭系统崩溃提示弹窗")
            return "（关闭系统崩溃提示弹窗）"
        r = self.rng.random()
        if widgets and r < 0.88:
            w = self._pick(widgets)
            self._weights[w["key"]] = self._weights.get(w["key"], 0) + 1
            desc = f"点击「{w['label'][:28]}」"
            self.checks["taps"] += 1
            try:
                input_tap(w["x"], w["y"], serial=self.serial)
            except Exception as e:
                desc += f"（失败：{type(e).__name__}）"
            return desc
        if r < 0.94:
            w, h = d.window_size()
            x1, y1 = self.rng.randint(int(w * 0.25), int(w * 0.75)), self.rng.randint(int(h * 0.55), int(h * 0.75))
            x2, y2 = self.rng.randint(int(w * 0.25), int(w * 0.75)), self.rng.randint(int(h * 0.25), int(h * 0.45))
            self.checks["swipes"] += 1
            try:
                input_swipe(x1, y1, x2, y2, 180, serial=self.serial)
            except Exception:
                pass
            return "上滑（滚动列表）"
        self.checks["backs"] += 1
        try:
            input_key(4, serial=self.serial)
        except Exception:
            pass
        return "按返回键"

    def _pick(self, widgets):
        ws = []
        total = 0.0
        for w in widgets:
            c = self._weights.get(w["key"], 0)
            wt = 1.0 / ((1 + c) ** 1.6)
            ws.append(wt)
            total += wt
        x = self.rng.random() * total
        acc = 0.0
        for w, wt in zip(widgets, ws):
            acc += wt
            if x <= acc:
                return w
        return widgets[-1]
