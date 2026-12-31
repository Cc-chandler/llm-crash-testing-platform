import json

import pytest

from webtest import llm


def _bug():
    return {
        "id": "BUG-001", "kind": "js_error", "kind_label": "未捕获异常",
        "title": "TypeError: Cannot read properties of null (reading 'focus')",
        "message": "TypeError: Cannot read properties of null (reading 'focus')",
        "stack": "at addTodo (http://127.0.0.1:5000/app.js:12:34)",
        "url": "http://127.0.0.1:5000/index.html", "page_title": "BuggyTodo",
        "step": 7, "count": 2, "severity": "high",
        "trail": ["填写 input#new-todo = \"\"", "点击 button#add-btn 「添加」"],
    }


def _run():
    return {"id": "run-x", "target_dir": "D:/proj/buggy-todo",
            "base_url": "http://127.0.0.1:5000/", "options": {"steps": 40}}


def test_build_prompt_contains_evidence():
    p = llm.build_prompt(_run(), _bug())
    assert "BUG-001" in p
    assert "Cannot read properties of null" in p
    assert "input#new-todo" in p
    assert "app.js:12" in p
    assert "D:/proj/buggy-todo" in p
    assert "root_cause" in p


def test_parse_plain_json():
    a = llm.parse_response(json.dumps({
        "title": "空输入提交时访问不存在的元素", "severity": "high", "category": "空指针",
        "root_cause": "getElementById('empty-tip') 返回 null 后直接 focus()",
        "trigger_condition": "输入为空时点击添加",
        "reproduction_steps": ["清空输入框", "点击添加"],
        "suggested_fix": "把 id 改成 empty-hint，或加空值判断",
        "confidence": "high",
    }, ensure_ascii=False))
    assert a["severity"] == "high"
    assert a["reproduction_steps"] == ["清空输入框", "点击添加"]


def test_parse_fenced_and_noisy_response():
    text = "分析如下：\n```json\n{\"root_cause\": \"x\", \"severity\": \"weird\", \"confidence\": \"low\"}\n```\n以上。"
    a = llm.parse_response(text)
    assert a["root_cause"] == "x"
    assert a["severity"] == "medium"        # 非法值回退为默认
    assert a["confidence"] == "low"


def test_parse_response_rejects_invalid():
    with pytest.raises(ValueError):
        llm.parse_response("不是 JSON")
    with pytest.raises(ValueError):
        llm.parse_response('{"title": "缺根因"}')


def test_apply_analysis_updates_bug_and_writes_file(tmp_path):
    bug = _bug()
    (tmp_path / "llm" / "responses").mkdir(parents=True)
    llm.apply_analysis(tmp_path, bug, '{"title": "新标题", "severity": "medium", '
                                       '"root_cause": "因为…", "reproduction_steps": ["a"]}')
    assert bug["title_llm"] == "新标题"
    assert bug["severity"] == "medium"
    assert bug["severity_source"] == "llm"
    assert bug["analysis"]["root_cause"] == "因为…"
    saved = json.loads((tmp_path / "llm" / "responses" / "BUG-001.json").read_text(encoding="utf-8"))
    assert saved["title"] == "新标题"
