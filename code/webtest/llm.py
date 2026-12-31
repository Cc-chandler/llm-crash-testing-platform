"""LLM 分析层：把一条 Bug 的证据组织成提示词，交给大模型输出结构化根因分析。

两种提供者（provider）：
  agent  （默认，本项目采用）：「Agent 在环」——平台把提示词写成文件（llm/requests/BUG-xxx.md），
         由本项目的构建者（WorkBuddy 智能体）阅读证据、产出 JSON，再回填
         （llm/responses/BUG-xxx.json）。平台不调用任何外部 API、不消耗 token。
  api    （可选）：环境变量配置了 OpenAI 兼容接口时，可在界面一键分析。
"""
import json
import os
import re

import httpx

from .util import write_json

PROMPT_TEMPLATE = """你是一名资深 Web 前端质量工程师，正在协助一个自动化测试平台分析运行时错误。
请根据下面的证据，判断这个错误的根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 项目目录：{target_dir}
- 站点地址：{base_url}
- 出错页面：{url}
- 页面标题：{page_title}

【错误证据】
- 错误编号：{bug_id}
- 错误类型：{kind_label}（{kind}）
- 错误消息：
{message}
- 堆栈：
{stack}
- 首次触发：第 {step} 步
- 累计触发次数：{count}
- 触发前的操作序列（最后一条紧邻错误发生）：
{trail}

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针/未定义访问、类型错误、网络请求失败、服务端异常、资源加载失败等）",
  "root_cause": "根因分析，2-4 句，指出最可能的代码位置与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}}
"""


ANDROID_PROMPT_TEMPLATE = """你是一名资深 Android 质量工程师，正在协助一个自动化测试平台分析应用崩溃日志。
请根据下面的证据，判断这个错误是否真实缺陷，并给出根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 待测目录：{target_dir}
- 应用包名：{package}
- 测试设备：{device}
- 出错界面：{url}

【错误证据】
- 错误编号：{bug_id}
- 错误类型：{kind_label}（{kind}）
- 错误消息：
{message}
- logcat 崩溃日志：
{stack}
- 首次触发：第 {step} 步
- 累计触发次数：{count}
- 触发前的操作序列（最后一条紧邻错误发生）：
{trail}

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针、非法状态、资源缺失、ANR、权限问题、类型转换等）",
  "root_cause": "根因分析，2-4 句，指出最可能的类/方法与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}}
"""


def api_config():
    """读取 OpenAI 兼容接口配置；未配置返回 None。"""
    key = os.environ.get("WEBTEST_LLM_API_KEY", "").strip()
    if not key:
        return None
    return {
        "base_url": os.environ.get("WEBTEST_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        "api_key": key,
        "model": os.environ.get("WEBTEST_LLM_MODEL", "gpt-4o-mini"),
    }


def build_prompt(run, bug):
    trail = bug.get("trail") or []
    trail_txt = "\n".join(f"  {i + 1}. {t}" for i, t in enumerate(trail)) if trail else "  （无记录）"
    stack = bug.get("stack") or ""
    if run.get("target_mode") == "android":
        extra = bug.get("extra") or {}
        lines = stack.splitlines()
        stack_short = "\n".join(lines[:24]) + ("\n…（日志已截断，共 %d 行）" % len(lines) if len(lines) > 24 else "")
        return ANDROID_PROMPT_TEMPLATE.format(
            target_dir=run.get("target_dir", ""),
            package=extra.get("package", "") or "（未知包名）",
            device=extra.get("device") or run.get("device") or "（模拟器/真机）",
            url=bug.get("url", ""),
            bug_id=bug.get("id", ""),
            kind_label=bug.get("kind_label", ""),
            kind=bug.get("kind", ""),
            message=(bug.get("message", "") or "").strip(),
            stack=stack_short if stack.strip() else "（无 logcat 日志）",
            step=bug.get("step", "?"),
            count=bug.get("count", 1),
            trail=trail_txt,
        )
    return PROMPT_TEMPLATE.format(
        target_dir=run.get("target_dir", ""),
        base_url=run.get("base_url", ""),
        url=bug.get("url", ""),
        page_title=bug.get("page_title", "") or "（无）",
        bug_id=bug.get("id", ""),
        kind_label=bug.get("kind_label", ""),
        kind=bug.get("kind", ""),
        message=(bug.get("message", "") or "").strip(),
        stack=stack if stack.strip() else "（无堆栈）",
        step=bug.get("step", "?"),
        count=bug.get("count", 1),
        trail=trail_txt,
    )


def parse_response(text):
    """把大模型返回的文本解析成分析字典；失败抛 ValueError。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("响应为空")
    s = text.strip()
    # 去掉 ```json ... ``` 包裹
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", s)
    if m:
        s = m.group(1).strip()
    obj = None
    try:
        obj = json.loads(s)
    except Exception:
        i, j = s.find("{"), s.rfind("}")
        if i >= 0 and j > i:
            try:
                obj = json.loads(s[i:j + 1])
            except Exception:
                obj = None
    if not isinstance(obj, dict):
        raise ValueError("响应不是合法的 JSON 对象")
    if not obj.get("root_cause"):
        raise ValueError("缺少必要字段 root_cause")

    def pick(v, allowed, default):
        v = (str(v).strip().lower() if v is not None else "")
        return v if v in allowed else default

    steps = obj.get("reproduction_steps") or []
    if isinstance(steps, str):
        steps = [steps]
    steps = [str(x).strip() for x in steps if str(x).strip()]

    return {
        "title": (str(obj.get("title")).strip() if obj.get("title") else "")[:80],
        "severity": pick(obj.get("severity"), {"high", "medium", "low"}, "medium"),
        "category": (str(obj.get("category")).strip() if obj.get("category") else "")[:60],
        "root_cause": str(obj.get("root_cause")).strip(),
        "trigger_condition": (str(obj.get("trigger_condition")).strip() if obj.get("trigger_condition") else ""),
        "reproduction_steps": steps[:15],
        "suggested_fix": (str(obj.get("suggested_fix")).strip() if obj.get("suggested_fix") else ""),
        "confidence": pick(obj.get("confidence"), {"high", "medium", "low"}, "medium"),
    }


def write_request(run_dir, bug, prompt_text):
    path = run_dir / "llm" / "requests" / f"{bug['id']}.md"
    path.write_text(prompt_text, encoding="utf-8")
    return path


def apply_analysis(run_dir, bug, text):
    """解析 LLM 文本并回填到 bug 上，同时落盘 responses/BUG-xxx.json。"""
    analysis = parse_response(text)
    (run_dir / "llm" / "responses" / f"{bug['id']}.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    bug["analysis"] = analysis
    if analysis.get("title"):
        bug["title_llm"] = analysis["title"]
    bug["severity"] = analysis.get("severity", bug.get("severity", "medium"))
    bug["severity_source"] = "llm"
    return bug


def analyze_with_api(prompt):
    """调用 OpenAI 兼容的 /chat/completions；未配置时抛 RuntimeError。"""
    cfg = api_config()
    if not cfg:
        raise RuntimeError("未配置 WEBTEST_LLM_API_KEY，无法使用 API 模式")
    url = cfg["base_url"] + "/chat/completions"
    payload = {
        "model": cfg["model"],
        "temperature": 0.2,
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"}
    r = httpx.post(url, json=payload, headers=headers, timeout=90)
    r.raise_for_status()
    data = r.json()
    return data["choices"][0]["message"]["content"]
