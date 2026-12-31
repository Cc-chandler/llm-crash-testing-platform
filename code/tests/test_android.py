"""Android 模式的单元测试：崩溃解析、签名去重、报告/提示词适配。"""
from webtest import android_engine as ae
from webtest import llm, report
from webtest.bugs import BugCollector, make_signature, top_frame

CRASH_BLOCK = """E AndroidRuntime: FATAL EXCEPTION: main
E AndroidRuntime: Process: com.demo.app, PID: 4321
E AndroidRuntime: java.lang.NullPointerException: Attempt to invoke virtual method 'int java.lang.String.length()' on a null object reference
E AndroidRuntime: \tat com.demo.app.MainActivity.onClick(MainActivity.java:42)
E AndroidRuntime: \tat android.view.View.performClick(View.java:7448)
"""

ANR_BLOCK = """E ActivityManager: ANR in com.demo.app (com.demo.app/.MainActivity)
E ActivityManager: Reason: Input dispatching timed out
"""


def test_has_apks(tmp_path):
    assert ae.has_apks(tmp_path) is False
    (tmp_path / "a.apk").write_bytes(b"x")
    assert ae.has_apks(tmp_path) is True


def test_detect_crash_matches_only_real_crash():
    log = "I ActivityTaskManager: Start proc 123:com.demo.app/u0a1 for activity\n" + CRASH_BLOCK
    blk = ae.detect_crash("com.demo.app", log_text=log)
    assert blk and "FATAL EXCEPTION" in blk

    # 只有启动日志、没有崩溃块：不能误报
    fake = "I ActivityTaskManager: Start proc 123:com.demo.app/u0a1 for activity com.demo.app/.Main"
    assert ae.detect_crash("com.demo.app", log_text=fake) is None


def test_detect_anr_and_kind():
    blk = ae.detect_crash("com.demo.app", log_text=ANR_BLOCK)
    assert blk and ae.crash_kind(blk) == "anr"
    assert ae.crash_kind(CRASH_BLOCK) == "crash"


def test_crash_message_is_specific():
    msg = ae.crash_message(CRASH_BLOCK)
    assert "FATAL EXCEPTION: main" in msg
    assert "NullPointerException" in msg
    anr_msg = ae.crash_message(ANR_BLOCK)
    assert "com.demo.app" in anr_msg


def test_java_top_frame_and_signature():
    assert top_frame(CRASH_BLOCK) == "MainActivity.java:42"
    sig = make_signature("crash", ae.crash_message(CRASH_BLOCK), CRASH_BLOCK)
    # 同一处崩溃（PID/时间变了）签名一致
    same = CRASH_BLOCK.replace("PID: 4321", "PID: 9999")
    assert make_signature("crash", ae.crash_message(same), same) == sig
    # 不同行号 -> 不同签名
    other = CRASH_BLOCK.replace("MainActivity.java:42", "MainActivity.java:99")
    assert make_signature("crash", ae.crash_message(other), other) != sig


def test_collector_dedupes_crashes():
    c = BugCollector()
    b1, new1 = c.add("crash", ae.crash_message(CRASH_BLOCK), stack=CRASH_BLOCK,
                     url="com.demo.app / .MainActivity", step=3, trail=["点击「确定」"])
    b2, new2 = c.add("crash", ae.crash_message(CRASH_BLOCK), stack=CRASH_BLOCK,
                     url="com.demo.app / .MainActivity", step=7, trail=[])
    assert new1 is True and new2 is False
    assert len(c.bugs) == 1 and b1["count"] == 2
    assert b1["kind_label"] == "应用崩溃" and b1["severity"] == "high"


def test_android_prompt_and_report():
    c = BugCollector()
    b, _ = c.add("crash", ae.crash_message(CRASH_BLOCK), stack=CRASH_BLOCK,
                 url="com.demo.app / .MainActivity", page_title="com.demo.app",
                 step=5, trail=["点击「提交」", "点击「确定」"],
                 extra={"package": "com.demo.app", "device": "emulator-5554"})
    run = {"id": "run-test", "target_dir": r"D:\apk-samples", "target_mode": "android",
           "device": "emulator-5554", "android_sdk": "33",
           "packages": ["com.demo.app"], "options": {"steps": 40},
           "summary": {"steps_done": 40, "urls_visited": [".MainActivity"], "elapsed_sec": 12.3,
                       "bugs_found": 1}}
    prompt = llm.build_prompt(run, b)
    assert "com.demo.app" in prompt and "emulator-5554" in prompt and "logcat" in prompt
    md = report.render_markdown(run, c.bugs)
    assert "Android 应用自动测试报告" in md and "测试设备" in md and "出错界面" in md
    ht = report.render_html(run, c.bugs)
    assert "Android 应用自动测试报告" in ht and "覆盖界面数" in ht


def test_focus_timeout_anr_not_counted():
    """WindowManager 的窗口焦点超时提示（崩溃后很常见）不能当成应用 ANR。"""
    log = """12-31 16:08:59.091   607   709 I WindowManager: ANR in Window{d312493 u0 com.demo.app/com.demo.app.MainActivity}. Reason:d312493 com.demo.app/com.demo.app.MainActivity (server) is not responding. Waited 5026ms for FocusEvent(hasFocus=false)
12-31 16:08:59.346   607 12356 I ActivityManager: Crashing app skipping ANR: com.android.server.am.ProcessErrorStateRecord@e48526b Input dispatching timed out
12-31 16:08:59.346   607 12356 D ActivityManager: Completed ANR of com.demo.app in 163ms, latency 1ms
"""
    assert ae.detect_crash("com.demo.app", log_text=log) is None


def test_single_apk_file_path_supported(tmp_path):
    """用户直接填一个 .apk 文件（不是目录）也应能识别；非 .apk 文件不算。"""
    apk = tmp_path / "demo.apk"
    apk.write_bytes(b"PK")
    assert ae.has_apks(apk) is True
    assert ae.list_apks(apk) == [str(apk)]
    assert ae.has_apks(tmp_path) is True
    other = tmp_path / "note.txt"
    other.write_text("x", encoding="utf-8")
    assert ae.has_apks(other) is False


def test_report_shows_checks_and_coverage():
    """报告要逐项列出检测项与结果，并按界面聚合动作数。"""
    run = {"id": "run-ck", "target_dir": r"D:/apk-samples", "target_mode": "android",
           "device": "emulator-5554", "android_sdk": "33", "packages": ["com.demo.app"],
           "options": {"steps": 40},
           "summary": {"steps_done": 40,
                       "urls_visited": ["com.demo.app.MainActivity", "com.demo.app.SettingsActivity"],
                       "elapsed_sec": 30.0, "bugs_found": 0,
                       "checks": {"taps": 35, "swipes": 3, "backs": 2, "widgets_seen": 120,
                                  "permission_dialogs": 1, "crash_dialogs": 0, "restarts": 0,
                                  "crash_hits": 0, "anr_hits": 0, "skipped_not_front": 0}}}
    actions = [{"seq": 1, "desc": "点击「登录」", "activity": "com.demo.app.MainActivity"},
               {"seq": 2, "desc": "点击「设置」", "activity": "com.demo.app.MainActivity"},
               {"seq": 3, "desc": "点击「关于」", "activity": "com.demo.app.SettingsActivity"}]
    ht = report.render_html(run, [], actions)
    for kw in ("检测项与结果", "应用崩溃", "应用无响应", "系统权限弹窗拦截", "自动处理 1 次",
               "界面探索覆盖", "点击 35 次", "探索覆盖", "探索动作记录", "com.demo.app.SettingsActivity"):
        assert kw in ht, kw
    assert "未发现" in ht and "均未触发" in ht
    md = report.render_markdown(run, [], actions)
    assert "检测项与结果" in md and "探索覆盖" in md and "点击 35 次" in md


def test_start_app_falls_back_to_main_activity(monkeypatch):
    """LAUNCHER 别名被应用禁用（monkey 解析不到入口）时，要能退回 am start MainActivity。"""
    calls = []

    class R:
        def __init__(self, out):
            self.stdout = out
            self.stderr = ""

    def fake_adb(args, timeout=20):
        joined = " ".join(args)
        calls.append(joined)
        if "resolve-activity" in joined:
            return R("No activity found\n")
        if "dumpsys package" in joined:
            return R("Resolver Table:/n  android.intent.action.MAIN:/n"
                     "    6b53b41 com.demo.app/com.demo.app.MainActivity filter 1\n"
                     "      Action: \"android.intent.action.MAIN\"\n"
                     "      Category: \"android.intent.category.LAUNCHER\"\n")
        if "am start" in joined:
            return R("Starting: Intent { cmp=com.demo.app/com.demo.app.MainActivity }\n")
        return R("")

    monkeypatch.setattr(ae, "adb", fake_adb)
    assert ae.start_app("com.demo.app", serial="emulator-5554") is True
    assert any("am start" in c and "com.demo.app/com.demo.app.MainActivity" in c for c in calls)


def test_start_app_falls_back_to_main_activity(monkeypatch):
    """LAUNCHER 别名被应用禁用（monkey 解析不到入口）时，要能退回 am start MainActivity。"""
    calls = []

    class R:
        def __init__(self, out):
            self.stdout = out
            self.stderr = ""

    def fake_adb(args, timeout=20):
        joined = " ".join(args)
        calls.append(joined)
        if "resolve-activity" in joined:
            return R("No activity found\n")
        if "dumpsys package" in joined:
            return R("Resolver Table:/n  android.intent.action.MAIN:/n"
                     "    6b53b41 com.demo.app/com.demo.app.MainActivity filter 1\n"
                     "      Action: \"android.intent.action.MAIN\"\n"
                     "      Category: \"android.intent.category.LAUNCHER\"\n")
        if "am start" in joined:
            return R("Starting: Intent { cmp=com.demo.app/com.demo.app.MainActivity }\n")
        return R("")

    monkeypatch.setattr(ae, "adb", fake_adb)
    assert ae.start_app("com.demo.app", serial="emulator-5554") is True
    assert any("am start" in c and "com.demo.app/com.demo.app.MainActivity" in c for c in calls)
