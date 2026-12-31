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
