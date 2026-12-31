from webtest.bugs import BugCollector, make_signature, normalize_message, top_frame


def test_top_frame_extracts_file_and_line():
    stack = (
        "TypeError: Cannot read properties of null (reading 'focus')\n"
        "    at addTodo (http://127.0.0.1:5000/app.js:12:34)\n"
        "    at HTMLButtonElement.onclick (http://127.0.0.1:5000/index.html:30:45)"
    )
    assert top_frame(stack) == "app.js:12"


def test_top_frame_empty_when_no_stack():
    assert top_frame("") == ""
    assert top_frame("TypeError: boom") == ""


def test_normalize_masks_volatile_parts():
    a = normalize_message("Error at 0x00AB12CD after 123456 items")
    b = normalize_message("Error at 0xFF9911 after 987654 items")
    assert a == b
    assert "0x" in a


def test_signature_is_stable_and_location_sensitive():
    s1 = make_signature("js_error", "TypeError: x is null", "    at f (http://h/a.js:10:3)")
    s2 = make_signature("js_error", "TypeError: x is null", "    at f (http://h/a.js:10:99)")
    s3 = make_signature("js_error", "TypeError: x is null", "    at f (http://h/a.js:20:3)")
    assert s1 == s2          # 同一处代码，列号不同仍算同一 Bug
    assert s1 != s3          # 不同行号算不同 Bug
    assert len(s1) == 10


def test_collector_merges_same_error_and_keeps_first_trail():
    c = BugCollector()
    b1, new1 = c.add("js_error", "TypeError: boom", "    at f (http://h/a.js:10:3)",
                     url="http://h/", step=1, trail=["点击 button#x"])
    b2, new2 = c.add("js_error", "TypeError: boom", "    at f (http://h/a.js:10:3)",
                     url="http://h/", step=5, trail=["点击 button#y"])
    assert new1 is True and new2 is False
    assert b1 is b2
    assert len(c.bugs) == 1
    assert c.bugs[0]["count"] == 2
    assert c.bugs[0]["trail"] == ["点击 button#x"]        # 保留首次触发时的轨迹
    assert c.bugs[0]["id"] == "BUG-001"


def test_collector_separates_different_kinds_and_lines():
    c = BugCollector()
    c.add("js_error", "TypeError: boom", "    at f (http://h/a.js:10:3)")
    c.add("console_error", "TypeError: boom", "    at http://h/a.js:10:3")
    c.add("js_error", "TypeError: boom", "    at g (http://h/a.js:22:1)")
    assert len(c.bugs) == 3
    assert [b["id"] for b in c.bugs] == ["BUG-001", "BUG-002", "BUG-003"]


def test_screenshot_pending_queue():
    c = BugCollector()
    c.add("js_error", "boom", "")
    assert c.pop_pending_shots() == ["BUG-001"]
    assert c.pop_pending_shots() == []
    c.set_screenshot("BUG-001", "screenshots/BUG-001.png")
    assert c.get("BUG-001")["screenshot"] == "screenshots/BUG-001.png"
