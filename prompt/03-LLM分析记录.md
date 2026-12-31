# 运行时 LLM 分析记录（提示词 → 返回 JSON）

本文件记录平台运行时「Agent 在环」模式的完整证据：提示词由平台的 `llm.build_prompt()` 生成并落盘到 `code/runs/<run_id>/llm/requests/BUG-xxx.md`；本 Agent 阅读证据后返回 JSON，经 `POST /api/runs/{id}/llm/response` 回填（落盘到 `llm/responses/BUG-xxx.json`）。大模型 = WorkBuddy 内置智能体（本 Agent）。

## 一、Android 模式（本次交付的演示）

- 运行编号：`run-20261231-231949-ec73`
- 待测目录：`code/examples/android-crashlab`（内含 `CrashLab.apk`，包名 `com.webtest.crashlab`）
- 设备：`emulator-5554`（AVD `wt_api33`，Android API 33）
- 参数：20 步、随机种子 2026、无头模式；耗时 90.3 秒
- 检测项统计（`summary.checks`）：点击 18 次、上滑 1 次、扫描可点控件 59 个、崩溃命中 8 次、自动关闭系统崩溃提示弹窗 1 次、异常退出后重新拉起 9 次、权限弹窗 0 次、ANR 0 次
- 结果：2 个 Bug，均已被 LLM 分析（`pending_llm = []`）
- 原始产物：`samples/demo-run-android/`（`report.html` / `report.md` / `bugs.json` / `screenshots/` / `llm/`）

### 汇总

| 编号 | 类型 | 触发次数 | 出错界面 | 严重性（LLM） | LLM 标题 |
|---|---|---|---|---|---|
| BUG-001 | crash（应用崩溃） | 3 | com.webtest.crashlab / .MainActivity | high | 点击「触发空指针」时对 null 字符串调用 length() 导致崩溃 |
| BUG-002 | crash（应用崩溃） | 5 | com.webtest.crashlab / .MainActivity | high | 点击「触发数组越界」写入下标 10 导致崩溃 |

---

### BUG-001 · 点击「触发空指针」时对 null 字符串调用 length() 导致崩溃

**平台证据摘要**：`应用崩溃`（`crash`）；错误消息 `FATAL EXCEPTION: main | java.lang.NullPointerException: Attempt to invoke virtual method 'int java.lang.String.length()' on a null object reference`；出错的 Java 堆栈顶帧 `MainActivity.java:45`；首次触发第 2 步，累计 3 次；出错界面 `com.webtest.crashlab / .MainActivity`；触发序列：点击「触发空指针」。

#### 提示词（发给大模型，即 `llm/requests/BUG-001.md`）

```text
你是一名资深 Android 质量工程师，正在协助一个自动化测试平台分析应用崩溃日志。
请根据下面的证据，判断这个错误是否真实缺陷，并给出根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 待测目录：C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\android-crashlab
- 应用包名：com.webtest.crashlab
- 测试设备：emulator-5554
- 出错界面：com.webtest.crashlab / .MainActivity

【错误证据】
- 错误编号：BUG-001
- 错误类型：应用崩溃（crash）
- 错误消息：
FATAL EXCEPTION: main | java.lang.NullPointerException: Attempt to invoke virtual method 'int java.lang.String.length()' on a null object reference
- logcat 崩溃日志：
E AndroidRuntime: FATAL EXCEPTION: main
12-31 16:13:49.867 14916 14916 E AndroidRuntime: Process: com.webtest.crashlab, PID: 14916
12-31 16:13:49.867 14916 14916 E AndroidRuntime: java.lang.NullPointerException: Attempt to invoke virtual method 'int java.lang.String.length()' on a null object reference
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at com.webtest.crashlab.MainActivity$2.onClick(MainActivity.java:45)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.view.View.performClick(View.java:7506)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.view.View.performClickInternal(View.java:7483)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.view.View.-$$Nest$mperformClickInternal(Unknown Source:0)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.view.View$PerformClick.run(View.java:29334)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.os.Looper.loop(Looper.java:288)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at android.app.ActivityThread.main(ActivityThread.java:7872)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at java.lang.reflect.Method.invoke(Native Method)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at com.android.internal.os.RuntimeInit$MethodAndArgsCaller.run(RuntimeInit.java:548)
12-31 16:13:49.867 14916 14916 E AndroidRuntime: 	at com.android.internal.os.ZygoteInit.main(ZygoteInit.java:936)
12-31 16:13:49.879   607  6970 W ActivityTaskManager:   Force finishing activity com.webtest.crashlab/.MainActivity
12-31 16:13:50.048   607   629 I ActivityManager: Showing crash dialog for package com.webtest.crashlab u0
12-31 16:13:50.056   607   629 W Looper  : Slow dispatch took 111ms android.ui h=com.android.server.am.ActivityManagerService$UiHandler c=null m=1
12-31 16:13:50.191   607   629 D CoreBackPreview: Window{ef5d6d0 u0 Application Error: com.webtest.crashlab}: Setting back callback OnBackInvokedCallbackInfo{mCallback=android.window.WindowOnBackInvokedDispatcher$OnBackInvokedCallbackWrapper@b794685, mPriority=0}
12-31 16:13:50.225   607   629 W Looper  : Slow dispatch took 168ms android.ui h=com.android.server.am.ActivityManagerService$UiHandler c=com.android.server.am.ErrorDialogController$$ExternalSyntheticLambda3@8cc601 m=0
12-31 16:13:50.399   607   631 W ActivityTaskManager: Activity top resumed state loss timeout for ActivityRecord{2d07b03 u0 com.webtest.crashlab/.MainActivity} t97 f}}
12-31 16:13:50.435   607   631 W ActivityTaskManager: Activity pause timeout for ActivityRecord{2d07b03 u0 com.webtest.crashlab/.MainActivity} t97 f}}
12-31 16:13:50.851   607   607 W AccessibilityManagerService:  wait for adding window timeout: 455
- 首次触发：第 2 步
- 累计触发次数：3
- 触发前的操作序列（最后一条紧邻错误发生）：
  1. 点击「触发空指针」

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针、非法状态、资源缺失、ANR、权限问题、类型转换等）",
  "root_cause": "根因分析，2-4 句，指出最可能的类/方法与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}
```

#### 大模型返回（JSON，即 `llm/responses/BUG-001.json`）

```json
{
  "title": "点击「触发空指针」时对 null 字符串调用 length() 导致崩溃",
  "severity": "high",
  "category": "空指针（NullPointerException）",
  "root_cause": "堆栈顶帧在 com.webtest.crashlab.MainActivity$2.onClick(MainActivity.java:45)：点击「触发空指针」后，s 被赋值为 null，紧接着调用 s.length() 触发 NullPointerException，未被捕获导致进程 FATAL EXCEPTION 退出。",
  "trigger_condition": "在主界面点击「触发空指针」按钮。",
  "reproduction_steps": [
    "安装并启动 CrashLab（com.webtest.crashlab）",
    "在主界面点击「触发空指针」按钮",
    "应用立即崩溃退出，logcat 输出 FATAL EXCEPTION: main 与 NullPointerException 栈"
  ],
  "suggested_fix": "对可能为空的字符串先判空（s != null 再调用 length()），或在进入 onClick 时做参数校验；重要回调内加统一异常兜底，避免直接崩溃。",
  "confidence": "high"
}
```

#### 回填后的效果

- 标题：`FATAL EXCEPTION: main | java.lang.NullPointerException: Atte…` → `点击「触发空指针」时对 null 字符串调用 length() 导致崩溃`
- 严重性：high（来源：llm）；分类：空指针（NullPointerException）；置信度：high
- 平台把 `analysis` 写入 `bugs.json`，刷新 `report.md` / `report.html` 与界面卡片，`pending_llm` 中移除 BUG-001

---

### BUG-002 · 点击「触发数组越界」写入下标 10 导致崩溃

**平台证据摘要**：`应用崩溃`（`crash`）；错误消息 `FATAL EXCEPTION: main | java.lang.ArrayIndexOutOfBoundsException: length=3; index=10`；出错的 Java 堆栈顶帧 `MainActivity.java:55`；首次触发第 5 步，累计 5 次；出错界面 `com.webtest.crashlab / .MainActivity`；触发序列：点击「正常操作」 → 点击「触发数组越界」。

#### 提示词（发给大模型，即 `llm/requests/BUG-002.md`）

```text
你是一名资深 Android 质量工程师，正在协助一个自动化测试平台分析应用崩溃日志。
请根据下面的证据，判断这个错误是否真实缺陷，并给出根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 待测目录：C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\android-crashlab
- 应用包名：com.webtest.crashlab
- 测试设备：emulator-5554
- 出错界面：com.webtest.crashlab / .MainActivity

【错误证据】
- 错误编号：BUG-002
- 错误类型：应用崩溃（crash）
- 错误消息：
FATAL EXCEPTION: main | java.lang.ArrayIndexOutOfBoundsException: length=3; index=10
- logcat 崩溃日志：
E AndroidRuntime: FATAL EXCEPTION: main
12-31 16:14:05.335 15122 15122 E AndroidRuntime: Process: com.webtest.crashlab, PID: 15122
12-31 16:14:05.335 15122 15122 E AndroidRuntime: java.lang.ArrayIndexOutOfBoundsException: length=3; index=10
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at com.webtest.crashlab.MainActivity$3.onClick(MainActivity.java:55)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.view.View.performClick(View.java:7506)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.view.View.performClickInternal(View.java:7483)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.view.View.-$$Nest$mperformClickInternal(Unknown Source:0)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.view.View$PerformClick.run(View.java:29334)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.os.Looper.loop(Looper.java:288)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at android.app.ActivityThread.main(ActivityThread.java:7872)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at java.lang.reflect.Method.invoke(Native Method)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at com.android.internal.os.RuntimeInit$MethodAndArgsCaller.run(RuntimeInit.java:548)
12-31 16:14:05.335 15122 15122 E AndroidRuntime: 	at com.android.internal.os.ZygoteInit.main(ZygoteInit.java:936)
12-31 16:14:05.355   607  6358 W ActivityTaskManager:   Force finishing activity com.webtest.crashlab/.MainActivity
12-31 16:14:05.488   607   959 I ActivityManager: Process com.webtest.crashlab (pid 15122) has died: fg  TOP 
12-31 16:14:05.510   607  1811 I WindowManager: WIN DEATH: Window{6c8859d u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity}
12-31 16:14:05.598   607   632 W WindowManager: Failed to deliver inset state change to w=Window{6c8859d u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity EXITING}
12-31 16:14:05.598   607   632 W WindowManager: android.os.DeadObjectException
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.BinderProxy.transactNative(Native Method)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.BinderProxy.transact(BinderProxy.java:584)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.view.IWindow$Stub$Proxy.insetsControlChanged(IWindow.java:473)
…（日志已截断，共 66 行）
- 首次触发：第 5 步
- 累计触发次数：5
- 触发前的操作序列（最后一条紧邻错误发生）：
  1. 点击「正常操作」
  2. 点击「触发数组越界」

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针、非法状态、资源缺失、ANR、权限问题、类型转换等）",
  "root_cause": "根因分析，2-4 句，指出最可能的类/方法与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}
```

#### 大模型返回（JSON，即 `llm/responses/BUG-002.json`）

```json
{
  "title": "点击「触发数组越界」写入下标 10 导致崩溃",
  "severity": "high",
  "category": "数组越界（ArrayIndexOutOfBoundsException）",
  "root_cause": "堆栈顶帧在 com.webtest.crashlab.MainActivity$3.onClick(MainActivity.java:55)：创建长度为 3 的 int 数组后执行 a[10] = 1，下标 10 超出数组长度 3，抛 ArrayIndexOutOfBoundsException: length=3; index=10，进程崩溃。",
  "trigger_condition": "在主界面点击「触发数组越界」按钮。",
  "reproduction_steps": [
    "安装并启动 CrashLab（com.webtest.crashlab）",
    "在主界面点击「触发数组越界」按钮",
    "应用立即崩溃退出，logcat 输出 FATAL EXCEPTION: main 与 ArrayIndexOutOfBoundsException 栈"
  ],
  "suggested_fix": "写入前校验下标（0 <= i < a.length）或使用 ArrayList 等带边界检查的集合；为数组操作补充单元测试覆盖边界值。",
  "confidence": "high"
}
```

#### 回填后的效果

- 标题：`FATAL EXCEPTION: main | java.lang.ArrayIndexOutOfBoundsExcep…` → `点击「触发数组越界」写入下标 10 导致崩溃`
- 严重性：high（来源：llm）；分类：数组越界（ArrayIndexOutOfBoundsException）；置信度：high
- 平台把 `analysis` 写入 `bugs.json`，刷新 `report.md` / `report.html` 与界面卡片，`pending_llm` 中移除 BUG-002

---

## 二、网页模式（历史演示记录，同一平台、同一套 LLM 闭环）

> 运行编号：`run-20261231-113624-12ea`；待测站点：`code/examples/buggy-todo`（40 步，seed 2026，无头模式，约 14 秒）；原始产物见 `samples/demo-run/`。

### 汇总

| 编号 | 类型 | 触发次数 | 严重性（LLM） | LLM 标题 |
|---|---|---|---|---|
| BUG-001 | 未捕获异常 | 3 | high | 导出 JSON 时读取空值 length 抛空指针异常 |
| BUG-002 | 控制台错误 | 2 | medium | 同步云端失败只打 console.error，界面无任何反馈 |
| BUG-003 | 未捕获异常 | 2 | high | 任务列表为空时点击「统计」读取 undefined.text 崩溃 |
| BUG-004 | 未捕获异常 | 1 | high | 空输入提交时访问不存在的提示元素 focus 崩溃 |

---

### BUG-001 · 导出 JSON 时读取空值 length 抛空指针异常

**平台证据摘要**：错误消息 `Cannot read properties of null (reading 'length')`；堆栈顶帧 `at HTMLButtonElement.exportJson (http://127.0.0.1:60797/app.js:79:22)`；首次触发第 2 步；复现轨迹：button 「已完成」 → button#export-btn 「导出 JSON」

#### 提示词（发给大模型）

```text
你是一名资深 Web 前端质量工程师，正在协助一个自动化测试平台分析运行时错误。
请根据下面的证据，判断这个错误的根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 项目目录：C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\buggy-todo
- 站点地址：http://127.0.0.1:60797/
- 出错页面：http://127.0.0.1:60797/
- 页面标题：BuggyTodo · 任务清单

【错误证据】
- 错误编号：BUG-001
- 错误类型：未捕获异常（js_error）
- 错误消息：
Cannot read properties of null (reading 'length')
- 堆栈：
TypeError: Cannot read properties of null (reading 'length')
    at HTMLButtonElement.exportJson (http://127.0.0.1:60797/app.js:79:22)
- 首次触发：第 2 步
- 累计触发次数：3
- 触发前的操作序列（最后一条紧邻错误发生）：
  1. button 「已完成」
  2. button#export-btn 「导出 JSON」

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针/未定义访问、类型错误、网络请求失败、服务端异常、资源加载失败等）",
  "root_cause": "根因分析，2-4 句，指出最可能的代码位置与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}
```

#### 大模型返回（JSON）

```json
{
  "title": "导出 JSON 时读取空值 length 抛空指针异常",
  "severity": "high",
  "category": "空指针/未定义访问（TypeError）",
  "root_cause": "app.js:79 的 exportJson 中，raw = JSON.parse(localStorage.getItem('todos'))。应用从未把 todos 写入 localStorage，getItem 返回 null，JSON.parse(null) 结果为 null，随后访问 raw.length 抛出 TypeError。",
  "trigger_condition": "页面加载后直接点击「导出 JSON」按钮。",
  "reproduction_steps": [
    "打开站点首页",
    "无需任何前置操作，直接点击「导出 JSON」",
    "控制台抛出 TypeError，导出功能完全不可用"
  ],
  "suggested_fix": "读取时兜底为空数组 const raw = JSON.parse(localStorage.getItem('todos') || '[]')，并对无数据的情况给出界面提示。",
  "confidence": "high"
}
```

#### 回填后的效果

- 标题：`Cannot read properties of null (reading 'length')` → `导出 JSON 时读取空值 length 抛空指针异常`
- 严重性：high（来源：llm）
- 报告与界面同步刷新，`pending_llm` 中移除 BUG-001

---

### BUG-002 · 同步云端失败只打 console.error，界面无任何反馈

**平台证据摘要**：错误消息 `SyncService: 未配置云端端点，同步失败 (code=E_NO_ENDPOINT)`；堆栈顶帧 ``；首次触发第 13 步；复现轨迹：直接打开 http://127.0.0.1:60797/index.html → button#sync-btn 「同步云端」

#### 提示词（发给大模型）

```text
你是一名资深 Web 前端质量工程师，正在协助一个自动化测试平台分析运行时错误。
请根据下面的证据，判断这个错误的根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 项目目录：C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\buggy-todo
- 站点地址：http://127.0.0.1:60797/
- 出错页面：http://127.0.0.1:60797/index.html
- 页面标题：BuggyTodo · 任务清单

【错误证据】
- 错误编号：BUG-002
- 错误类型：控制台错误（console_error）
- 错误消息：
SyncService: 未配置云端端点，同步失败 (code=E_NO_ENDPOINT)
- 堆栈：
at http://127.0.0.1:60797/app.js:84:11
- 首次触发：第 13 步
- 累计触发次数：2
- 触发前的操作序列（最后一条紧邻错误发生）：
  1. 直接打开 http://127.0.0.1:60797/index.html
  2. button#sync-btn 「同步云端」

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针/未定义访问、类型错误、网络请求失败、服务端异常、资源加载失败等）",
  "root_cause": "根因分析，2-4 句，指出最可能的代码位置与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}
```

#### 大模型返回（JSON）

```json
{
  "title": "同步云端失败只打 console.error，界面无任何反馈",
  "severity": "medium",
  "category": "错误处理缺失/控制台错误",
  "root_cause": "app.js:84 的 syncCloud() 没有实现真正的同步请求，只在控制台输出「未配置云端端点，同步失败 (code=E_NO_ENDPOINT)」，也没有向用户提示。用户点击「同步云端」后界面毫无变化，失败被静默吞掉。",
  "trigger_condition": "点击「同步云端」按钮。",
  "reproduction_steps": [
    "打开站点首页",
    "点击「同步云端」",
    "控制台出现错误日志，但页面没有任何提示或状态变化"
  ],
  "suggested_fix": "对未配置端点的情况给出界面提示（toast 或禁用按钮并说明原因），或补齐同步接口与失败重试；不要把失败只留在控制台。",
  "confidence": "high"
}
```

#### 回填后的效果

- 标题：`SyncService: 未配置云端端点，同步失败 (code=E_NO_ENDPOINT)` → `同步云端失败只打 console.error，界面无任何反馈`
- 严重性：medium（来源：llm）
- 报告与界面同步刷新，`pending_llm` 中移除 BUG-002

---

### BUG-003 · 任务列表为空时点击「统计」读取 undefined.text 崩溃

**平台证据摘要**：错误消息 `Cannot read properties of undefined (reading 'text')`；堆栈顶帧 `at HTMLButtonElement.showStats (http://127.0.0.1:60797/app.js:67:63)`；首次触发第 17 步；复现轨迹：a 「回到任务清单」 → button 「未完成」 → button#stats-btn 「统计」

#### 提示词（发给大模型）

```text
你是一名资深 Web 前端质量工程师，正在协助一个自动化测试平台分析运行时错误。
请根据下面的证据，判断这个错误的根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 项目目录：C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\buggy-todo
- 站点地址：http://127.0.0.1:60797/
- 出错页面：http://127.0.0.1:60797/index.html
- 页面标题：BuggyTodo · 任务清单

【错误证据】
- 错误编号：BUG-003
- 错误类型：未捕获异常（js_error）
- 错误消息：
Cannot read properties of undefined (reading 'text')
- 堆栈：
TypeError: Cannot read properties of undefined (reading 'text')
    at HTMLButtonElement.showStats (http://127.0.0.1:60797/app.js:67:63)
- 首次触发：第 17 步
- 累计触发次数：2
- 触发前的操作序列（最后一条紧邻错误发生）：
  1. 直接打开 http://127.0.0.1:60797/index.html
  2. button#sync-btn 「同步云端」
  3. a 「关于本工具」
  4. a 「回到任务清单」
  5. button 「未完成」
  6. button#stats-btn 「统计」

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针/未定义访问、类型错误、网络请求失败、服务端异常、资源加载失败等）",
  "root_cause": "根因分析，2-4 句，指出最可能的代码位置与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}
```

#### 大模型返回（JSON）

```json
{
  "title": "任务列表为空时点击「统计」读取 undefined.text 崩溃",
  "severity": "high",
  "category": "空指针/未定义访问（TypeError）",
  "root_cause": "app.js:67 的 showStats() 用 todos[todos.length - 1] 取最新任务，但没有判断列表是否为空。初始状态或清空后 todos 为空，latest 为 undefined，执行 latest.text.toUpperCase() 抛出 TypeError。",
  "trigger_condition": "任务列表为空（首次加载、刷新后或清空后）时点击「统计」。",
  "reproduction_steps": [
    "打开首页（此时列表为空）",
    "点击「统计」",
    "控制台抛出 TypeError，统计结果无法显示"
  ],
  "suggested_fix": "计算前先判空：if (!latest) { box.textContent = '暂无任务'; } 否则再读取 latest.text，也可用可选链 latest?.text ?? ''。",
  "confidence": "high"
}
```

#### 回填后的效果

- 标题：`Cannot read properties of undefined (reading 'text')` → `任务列表为空时点击「统计」读取 undefined.text 崩溃`
- 严重性：high（来源：llm）
- 报告与界面同步刷新，`pending_llm` 中移除 BUG-003

---

### BUG-004 · 空输入提交时访问不存在的提示元素 focus 崩溃

**平台证据摘要**：错误消息 `Cannot read properties of null (reading 'focus')`；堆栈顶帧 `at addTodo (http://127.0.0.1:60797/app.js:48:41)`；首次触发第 25 步；复现轨迹：button#clear-done 「清除已完成」 → button#export-btn 「导出 JSON」 → button#add-btn 「添加」

#### 提示词（发给大模型）

```text
你是一名资深 Web 前端质量工程师，正在协助一个自动化测试平台分析运行时错误。
请根据下面的证据，判断这个错误的根因、触发条件、最小复现步骤和修复建议。

【待测对象】
- 项目目录：C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\buggy-todo
- 站点地址：http://127.0.0.1:60797/
- 出错页面：http://127.0.0.1:60797/index.html
- 页面标题：BuggyTodo · 任务清单

【错误证据】
- 错误编号：BUG-004
- 错误类型：未捕获异常（js_error）
- 错误消息：
Cannot read properties of null (reading 'focus')
- 堆栈：
TypeError: Cannot read properties of null (reading 'focus')
    at addTodo (http://127.0.0.1:60797/app.js:48:41)
    at HTMLFormElement.<anonymous> (http://127.0.0.1:60797/app.js:90:5)
- 首次触发：第 25 步
- 累计触发次数：1
- 触发前的操作序列（最后一条紧邻错误发生）：
  1. 直接打开 http://127.0.0.1:60797/index.html
  2. button#sync-btn 「同步云端」
  3. a 「关于本工具」
  4. a 「回到任务清单」
  5. button 「未完成」
  6. button#stats-btn 「统计」
  7. a 「关于本工具」
  8. a 「返回首页」
  9. button 「全部」
  10. button 「已完成」
  11. button 「已完成」
  12. button#clear-done 「清除已完成」
  13. button#export-btn 「导出 JSON」
  14. button#add-btn 「添加」

【输出要求】
只输出一个 JSON 对象（不要 Markdown 代码块、不要多余解释），字段如下：
{
  "title": "一句话概括该 bug（≤40字，中文）",
  "severity": "high | medium | low",
  "category": "错误分类（如：空指针/未定义访问、类型错误、网络请求失败、服务端异常、资源加载失败等）",
  "root_cause": "根因分析，2-4 句，指出最可能的代码位置与原因",
  "trigger_condition": "触发条件，一句话",
  "reproduction_steps": ["步骤1", "步骤2", "..."],
  "suggested_fix": "修复建议，1-3 句",
  "confidence": "high | medium | low"
}
```

#### 大模型返回（JSON）

```json
{
  "title": "空输入提交时访问不存在的提示元素 focus 崩溃",
  "severity": "high",
  "category": "空指针/未定义访问（TypeError）",
  "root_cause": "app.js:48 的 addTodo() 在输入为空时调用 document.getElementById('empty-tip').focus()，但页面上的提示元素 id 是 empty-hint，getElementById 返回 null，访问 focus 抛 TypeError。空输入提交必然崩溃，且页面没有任何空输入提示。",
  "trigger_condition": "输入框为空时点击「添加」或在输入框内按回车。",
  "reproduction_steps": [
    "打开首页",
    "保持输入框为空（或清空后），点击「添加」",
    "控制台抛出 TypeError，添加失败且界面无提示"
  ],
  "suggested_fix": "把 id 改为页面实际存在的 empty-hint，并判空：const tip = document.getElementById('empty-hint'); if (tip) tip.focus();",
  "confidence": "high"
}
```

#### 回填后的效果

- 标题：`Cannot read properties of null (reading 'focus')` → `空输入提交时访问不存在的提示元素 focus 崩溃`
- 严重性：high（来源：llm）
- 报告与界面同步刷新，`pending_llm` 中移除 BUG-004

---
