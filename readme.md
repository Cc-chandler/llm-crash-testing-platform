# WebTest — 网页版 Android 应用自动测试平台

> 《软件安全》课程期末小项目（占总成绩 50%）。
> **用大模型实现**的自动化测试平台：**输入待测软件所在目录 → 在 Android 模拟器（或真实浏览器）中动态执行 → 捕获崩溃 / 运行时错误 → 大模型根因分析 → 输出 bug 报告**。
> 平台自身是一个 **Web 应用**（FastAPI + 原生前端，零构建），**主要待测对象是 Android APK（`.apk`）**，同时保留对**本地 Web 项目目录**的测试能力（两套引擎共用同一套报告与 LLM 闭环）。

![平台界面](samples/ui.png)

![Android 报告（CrashLab，2 个 Bug）](samples/report-android.png)

> 0 Bug 时的报告（Clash，9 个界面）：`samples/report-android-0bug.png`；可打开的完整 HTML：`samples/demo-run-android/report.html`。

---

## 1. 对照课程的硬性要求

| 课程要求 | 本平台的实现 |
|---|---|
| 用任何一款大模型实现 | 平台的架构、编码、调试与文档由大模型（本 Agent）完成，`prompt/` 保存完整对话过程；平台**运行时**的 bug 根因分析也由大模型完成（Agent 在环，见 §6） |
| 输入：待测软件所在的目录 | 页面/命令行传入目录：目录里有 `.apk` → 走 **Android 引擎**（自动安装、逐个测试）；有 `index.html` / `webtest.json` → 走 **网页引擎** |
| 动态执行该软件 | Android：启动官方 AVD 模拟器，`adb` 安装 APK，`uiautomator2` 读界面树 + `adb shell input` 发点击/滑动/返回事件，随机探索 N 步；网页：Playwright 驱动真实 Chrome |
| 崩溃/错误发生时捕获 | Android：`logcat` 的 crash/system 缓冲里抓 `FATAL EXCEPTION` / `ANR in <包名>`；网页：5 类浏览器硬错误（未捕获异常、`console.error`、请求失败、HTTP 5xx、页面崩溃） |
| 输出：找到的 bug | 去重后的 Bug 列表（`BUG-001`…），含错误信息、崩溃堆栈、出错界面、复现步骤、触发截图、LLM 根因分析；输出 `report.md` 与 `report.html` |
| 目录：`readme.md` `code/` `video/` `prompt/` | 见 §9 项目结构 |

---

## 2. 快速开始

### 2.1 通用准备

```bash
pip install -r code/requirements.txt
```

- 网页模式还需要本机有 Chrome 或 Edge（或 `python -m playwright install chromium`）；
- Android 模式还需要 **adb + 一个 Android 模拟器（AVD）**，见 §3。

### 2.2 启动平台

```bash
python code/run.py            # 默认 http://127.0.0.1:7860，自动打开浏览器
python code/run.py --no-browser --port 7860
```

打开页面后：

1. 顶部「Android 设备」一栏显示已连接设备（如 `emulator-5554`）；没有设备时点 **「现在启动模拟器」**，平台会调 `emulator` 拉起默认 AVD（无窗口模式）并等开机完成；
2. 点示例徽章 `android-crashlab`（目录 `code/examples/android-crashlab`，里面是已编译好的 `CrashLab.apk`）；
3. 步数 20、随机种子 2026 → 点 **「开始测试」** → 约 90 秒后右侧出现报告（2 个 Bug、截图、LLM 分析）。

不想开界面，也可以用命令行完成同样的事：

```bash
python code/cli.py run code/examples/android-crashlab --steps 20 --seed 2026   # 测 Android APK
python code/cli.py run code/examples/buggy-todo        --steps 40 --seed 2026   # 测网页项目
python code/cli.py list                                                        # 历史运行
python code/cli.py prompts <run_id>                                            # 生成 LLM 提示词
python code/cli.py apply <run_id> BUG-001 resp.json                            # 回填 LLM 分析
```

### 2.3 实测结果（本机 Windows 11 + 模拟器 `wt_api33` / API 33）

| 待测对象 | 目录 | 步数 / 种子 | 耗时 | 结果 |
|---|---|---|---|---|
| **CrashLab**（本仓库自带的演示 APK，故意植入 2 个崩溃按钮） | `code/examples/android-crashlab` | 20 / 2026 | 90.3 秒 | **2 个 Bug**：`NullPointerException`（触发 3 次）、`ArrayIndexOutOfBoundsException`（触发 5 次），截图 + LLM 分析齐全 |
| InsecureShop（OWASP 教学漏洞 App） | `C:\Users\86184\Android\apk_single` | 14 / 5 | 46.6 秒 | 0 个崩溃（一直停在 LoginActivity：它是**逻辑漏洞**类 App，不是崩溃型） |
| DamnVulnerableBank（教学漏洞 App） | `D:\apk-samples` | 28 / 7（与 InsecureShop 同批） | 196.3 秒 | 0 个崩溃；该 App 在本 AVD 一启动就 Toast「**Phone is Rooted**」并自行退出，没有可交互界面 |
| Clash Meta for Android（`universal-release.apk`） | `C:\Users\86184\Android\apk_clash` | 10 / 3 | 48.9 秒 | 0 个 Bug；能自动点掉 Android 13 的通知权限弹窗，进入 Settings / Logs / Help 等页面正常探索 |
| Clash Meta（40 步，录屏那次） | `C:\Users\86184\Android\apk_clash` | 40 / 2026 | 152.7 秒 | 0 个 Bug；8 个界面（Settings / AppSettings / Logs / Logcat / Help / OverrideSettings / Main / MainActivityAlias），中途退回桌面 2 次，均由平台自动重新拉起继续 |
| OVAA 1.0.0（Oversecured Vulnerable Android App） | `C:\Users\86184\Android\apks\ovaa` | 20 / 2026 | 66.4 秒 | 0 个 Bug；停在登录页 `LoginActivity`（平台只点击/滑动、不输入文本，过不了登录） |
| AndroGoat（OWASP 教学 App） | `C:\Users\86184\Android\apks\androgoat` | 25 / 2026 | 80.9 秒 | 0 个 Bug；3 个界面（Main / HardCode / HardcodeView），在 promocode 输入框反复尝试提交 |
| Currency（F-Droid 开源汇率换算 App） | `C:\Users\86184\Android\apks\fdroid-currency` | 25 / 2026 | 83.5 秒 | 0 个 Bug；2 个界面（Main / ChoiceDialog），点币种行、Add / CLEAR、切换 CZK / GBP 等交互正常 |
| InjuredAndroid（B3nac 教学靶场，15 个关卡） | `C:\Users\86184\Android\apks\injuredandroid` | 30 / 2026 | 92.4 秒 | 0 个 Bug；3 个界面（Main / FlagFour / FlagSixLogin），在 flag 输入框反复 SUBMIT |
| `buggy-todo`（网页模式示例） | `code/examples/buggy-todo` | 40 / 2026 | 13–15 秒 | 4 个 Bug（3 个未捕获异常 + 1 个 `console.error`），3 个不同种子均抓齐 |
| `clean-site`（网页模式对照） | `code/examples/clean-site` | 40 / 2026 | ~12 秒 | 0 个 Bug（无误报） |

> CrashLab 的完整运行产物（`report.html`、`report.md`、`bugs.json`、`screenshots/`、`llm/requests`、`llm/responses`）见 [`samples/demo-run-android/`](samples/demo-run-android/)；网页模式的历史演示见 [`samples/demo-run/`](samples/demo-run/)。演示录像见 [`video/`](video/)：平台网页端操作 1 段 + 模拟器实屏 6 段（CrashLab / Clash / OVAA / AndroGoat / Currency / InjuredAndroid）+ 网页模式 1 段，全部 MP4。

---

## 3. Android 模式的环境准备

平台**不依赖**某个写死的路径：`adb` 和 `emulator` 会按常见目录自动查找（`%LOCALAPPDATA%\Android\Sdk\...`、`D:\platform-tools\platform-tools` 等，见 `android_engine.py` 顶部常量），所以只要装好 SDK 即可。

一次性的准备步骤（本机已装好，以下供换机/复现参考）：

1. **JDK 17**（`javac` 仅编译示例 APK 时需要；只跑平台不需要）；
2. **Android SDK 组件**（用 `cmdline-tools` 里的 `sdkmanager`）：
   ```bash
   sdkmanager "platform-tools" "emulator" "platforms;android-33" "system-images;android-33;default;x86_64"
   ```
   - 镜像选 `default`（约 4.2 GB）而不是 `google_apis`（约 8.2 GB），C 盘紧张时差别很大；
   - 本机 CPU 支持 WHPX 硬件加速：`emulator -accel-check` → `WHPX(10.0.26300) is installed and usable`；
3. **创建 AVD**：
   ```bash
   avdmanager create avd -n wt_api33 -k "system-images;android-33;default;x86_64" -d pixel_5
   ```
4. **验证**：
   ```bash
   emulator -avd wt_api33 -no-window -gpu swiftshader_indirect -no-snapshot -no-audio &   # 或直接点页面里的按钮
   adb devices            # 应出现 emulator-5554  device
   ```
   平台页面顶部的设备栏 / `GET /api/device` 也会显示连接状态。

> 模拟器是**按需启动**的：平台检测到没有在线设备时，`POST /api/device/start` 会以无窗口方式拉起默认 AVD（`wt_api33`），等待 `sys.boot_completed=1` 后再开始测试。真实手机也可以：打开 USB 调试、`adb devices` 能看到即可（平台只连一台，优先 `emulator-*`）。

---

## 4. 工作流程

```
待测目录（含 .apk）
  ──► ① 解析目录：列举 .apk → androguard 读包名 → 拷到临时英文路径 → adb 安装
  ──► ② 启动模拟器（没有则拉起 AVD）→ u2.connect → app_start(包名)
  ──► ③ 循环 N 步：检查前台（弹窗/崩溃/桌面）→ 读界面树 → 加权随机点/滑/返回
  ──► ④ 每步前先看：权限弹窗 → 点「允许」；不在前台 → logcat 抓崩溃 → 记录 → 清日志 → 重新拉起
  ──► ⑤ 签名去重、计数、截图（截不到当前帧时用崩溃前最后一帧）
  ──► ⑥ 生成提示词 → 大模型根因分析 → 回填 JSON
  ──► ⑦ 输出 report.md / report.html / 界面 Bug 卡片
```

| 步骤 | 代码位置 | 说明 |
|---|---|---|
| 目录识别 | `code/webtest/runner.py` | `has_apks(dir)` 为真 → Android 引擎；否则按网页模式启动本地站点 |
| Android 引擎 | `code/webtest/android_engine.py` | `AndroidExplorer`：adb 封装、设备/模拟器管理、APK 安装、界面树解析、崩溃识别、探索循环 |
| 网页引擎 | `code/webtest/explorer.py` | Playwright 驱动 Chrome：快照可交互元素、加权随机操作、5 个错误监听器 |
| 崩溃解析 | `code/webtest/android_engine.py` | `detect_crash()` / `crash_kind()` / `crash_message()`，Java 堆栈顶帧见下 |
| 去重 | `code/webtest/bugs.py` | 签名 = `sha1(kind + 归一化消息 + 堆栈顶帧)`；`top_frame()` 同时支持 Java 帧与 Web 帧 |
| LLM | `code/webtest/llm.py` | 两套提示词模板（Android / 网页），同一套 JSON 输出结构 |
| 报告 | `code/webtest/report.py` | 按 `run["target_mode"] == "android"` 切换文案（测试设备 / 出错界面 / 覆盖界面数…） |
| Web 服务 | `code/webtest/app.py` | REST API + 静态前端 |
| 前端 | `code/webtest/static/` | 原生 HTML/CSS/JS，零构建；顶部设备状态栏、示例徽章、进度、报告卡片 |

### 4.1 报告里有什么（`report.html` / `report.md`）

| 区块 | 内容 |
|---|---|
| 结论条 | 一句话结论：完成 N 步探索、覆盖 M 个界面、K 项检测是否触发（未发现 / 发现 N 个） |
| **一、检测项与结果** | 逐项列出每个检测项：检测方法（数据源）、覆盖范围、结果（`未发现` / `发现 N 个（BUG-xxx）` / `自动处理 N 次`）。Android：应用崩溃（FATAL EXCEPTION）、ANR、权限弹窗拦截、系统崩溃提示弹窗、异常退出后的恢复、界面探索覆盖（点击/上滑/返回次数、扫描控件数）；网页：未捕获 JS 异常、console.error、请求失败、服务端 5xx、页面崩溃、页面探索覆盖 |
| **二、探索覆盖** | 按界面（网页：页面）聚合动作数与占比条；`探索动作记录` 折叠表列出每一步做了什么（步号 / 动作 / 界面），最多列 300 条 |
| **三、Bug 详情** | 每条 Bug 的严重性 / 类型 / 触发次数、签名、出错界面、错误消息、堆栈、复现步骤、触发截图、LLM 根因分析（根因 / 触发条件 / 修复建议 / 最小复现步骤） |

检测项的原始计数写在 `run.json` 的 `summary.checks` 里（`taps/swipes/backs/widgets_seen/permission_dialogs/crash_dialogs/restarts/crash_hits/anr_hits`），报告的「检测项与结果」表就是从它渲染的。

---

## 5. 捕获口径、探索策略与踩坑记录

### 5.1 Android 抓什么

| 类型 `kind` | 判定 | 证据 | 默认严重性 |
|---|---|---|---|
| `crash`（应用崩溃） | logcat crash/system 缓冲里出现 `FATAL EXCEPTION` 且该块含目标包名 | `FATAL EXCEPTION: main \| java.lang.NullPointerException: …` + 完整堆栈 | 高 |
| `anr`（应用无响应） | 出现 `ANR in <包名>`（必须紧跟包名，来自 ActivityManager） | `ANR in com.xxx (…) Reason: Input dispatching timed out` | 高 |

**被过滤掉的噪声（都是实测踩出来的）**：

- `I ActivityTaskManager: Start proc 123:com.xxx` 之类启动日志——只是"启动过"，不是崩溃；
- `ANR in Window{… Waited 5026ms for FocusEvent}`（WindowManager 的窗口焦点超时提示，崩溃/切换窗口时很常见，后面往往紧跟 `Crashing app skipping ANR`）——不是应用 ANR，误把它记成 ANR 会把每次崩溃都多报一条假 Bug；
- 系统导航栏（Back/Home/Overview）：`dump_hierarchy` 会把它当可点控件返回，点它会让探索跑回桌面或切到别的 App；`filter_system_bars()` 按屏幕高度比例剔除底部/顶部系统条；
- 权限弹窗（Android 13 首次启动的 `POST_NOTIFICATIONS`，以及应用请求的其它运行时权限）：先 `dump_hierarchy` 找到 `permissioncontroller` 的 `permission_allow_*` 按钮（或 `ALLOW` / `允许` 文案）→ `input tap` 点掉，否则 App 永远进不去；只点**系统权限控制器**里的按钮，避免误点应用自己的 "Allow"；
- 崩溃后的系统弹窗「XX 屡次停止运行」（`Close app` / `App info`）：识别出来后点「关闭应用」，不把它当应用按钮去点（点 `App info` 会跳去设置页，浪费好几步）。

**为什么每步前才检查、而不是点击后立刻检查**：点击后崩溃日志落盘有几十到几百毫秒延迟，立刻读会漏；下一步开始时（约 0.5 秒后）读最稳。为避免同一块日志被反复计数，**记录后立即 `logcat -c -b crash / -b system`** 清掉已消费的日志。

### 5.2 探索策略

- **加权随机**：同一界面下，控件权重 = `1 / (1 + 已点次数)^1.6`，点过的按钮降权；刷新/返回/切页后权重清零；
- **动作配比**：约 88% 点控件、6% 上滑（滚动）、6% 返回键；
- **守门**：每步先确认前台是目标包（否则处理弹窗 / 抓崩溃 / 重新拉起），`_do_action` 里再确认一次，**前台不是被测 App 时绝不点击**（避免点桌面图标或别的 App）；
- **界面就绪**：`_wait_ui()` 等界面出现可点击控件且前台确实是目标包（Splash 经常只有系统导航栏，过早读树会读到桌面）；
- **复现轨迹**：出错前最后 14 步的操作序列（含「点击『触发空指针』」「授予系统权限（Allow）」等）进入 Bug 的 `trail`；
- **出错界面定位**：崩溃后 App 已消失、前台变成桌面，此时 `url` 会用**崩溃前最后停留的 Activity**（`last_activity`），而不是桌面；

### 5.3 签名与去重（两引擎同一套）

```
signature = sha1( kind | 归一化消息 | 堆栈顶帧(文件:行号) )[:10]
```

- Java 帧取 `at a.b.C.m(Foo.java:12)` 中的 `Foo.java:12`（`top_frame` 先匹配 Java 帧，再走网页的 `app.js:12:5`）；
- 归一化：去掉 PID / 时间戳 / 十六进制地址 / 长数字 → 同一处崩溃点 10 次也只算 1 个 Bug，`count` 累加；
- 每个新 Bug 首次触发时截图 `screenshots/BUG-xxx.png`：**优先截当前帧；若当前已不在被测 App（崩溃后回桌面、屏幕上是系统弹窗），改用崩溃前最后一帧 `_last.png`**（每步操作前留一帧），所以报告里的截图是真实的出错界面（CrashLab 三个按钮的界面），而不是空白桌面。

### 5.4 本次开发中修掉的问题（供参考）

| 现象 | 原因 | 处理 |
|---|---|---|
| 每步耗时 ~12 秒 | `uiautomator2 3.x` 的 `d.click()/d.swipe()` 内部会等界面 idle | 改为 `adb shell input tap / swipe / keyevent`（~0.45 秒/次），整轮从 300+ 秒降到 ~80 秒 |
| 探索在点桌面「Phone / Messaging」图标 | 崩溃后回桌面，`_wait_ui` 把桌面图标当成 App 控件 | `_wait_ui(pkg=)` 要求前台是目标包；`_do_action` 二次守门；`_ensure_front` 重新拉起 |
| 同一次崩溃被记 2–5 次 | logcat 缓冲区里的旧崩溃块每步都被再次匹配 | 记录后立即清 crash/system 缓冲；去重靠签名 |
| 出错界面显示为「（崩溃后界面）」或桌面 Activity | 崩溃后前台已不是 App，读到的 Activity 不对 | 跟踪 `last_activity`（崩溃前最后停留的 Activity） |
| 每次崩溃多一条 ANR 假 Bug | WindowManager 的 `ANR in Window{…for FocusEvent}` 被当成 `ANR in` | 只认 `ANR in <包名>`（紧跟包名），并排除 `skipping ANR`；补了回归测试 |
| 报告截图是空白桌面 | 崩溃后才截图，App 已退出 | 每步前留一帧 `_last.png`，崩溃后不在前台时用最后一帧顶替 |
| 权限弹窗挡路 | `app_current()` 报的前台可能是桌面/弹窗/应用三者错位 | 不再依赖 `app_current`，直接看控件树里有没有 `permissioncontroller` 的允许按钮 |
| 在 C 盘找 adb 失败 / 中文路径装 APK 报错 | Windows 路径处理 | `adb` 多路径自动查找；APK 先复制到英文临时目录再 `adb install` |

---

## 6. 大模型怎么用：两种模式

### 6.1 Agent 在环模式（默认，本项目采用）

平台**不调用外部 API、不需要 key**。页面右上角显示「Agent 在环模式」。流程：

1. 测试完成后，在某个 Bug 卡片上点 **「生成提示词」**（或顶部「生成全部 LLM 提示词」）
2. 平台把证据组织成提示词（Android 模板：资深 Android 质量工程师；含待测目录、包名、设备、出错界面、错误消息、logcat 崩溃日志、触发序列），弹窗可一键复制，同时保存到 `code/runs/<run_id>/llm/requests/BUG-xxx.md`
3. 把提示词交给大模型（本项目即 **本 Agent**），它会返回一个 JSON
4. 回到卡片点 **「粘贴 LLM 结果」** → 平台截取 JSON、校验字段、回填严重性/标题/根因/复现步骤/修复建议，并刷新报告

若粘贴内容不合法，平台会明确报错（「解析 LLM 返回失败：…」），不会静默吞掉。失败样例记录在 `prompt/01-构建对话记录.md`。

### 6.2 API 模式（可选）

设置以下环境变量后重启平台，页面会出现「用已配置 API 分析全部」按钮，逐条调用并回填：

```bash
WEBTEST_LLM_API_KEY=sk-xxx
WEBTEST_LLM_BASE_URL=https://api.openai.com/v1   # 任意 OpenAI 兼容接口（可选）
WEBTEST_LLM_MODEL=gpt-4o-mini                    # 可选
```

> ⚠️ 密钥只从环境变量读取，**不要写进代码或 `prompt/`**。单条分析失败不影响其余条目，结果里会列出失败项。

### 6.3 要求大模型输出的 JSON 结构

```json
{
  "title": "一句话概括（≤40字）",
  "severity": "high | medium | low",
  "category": "错误分类（空指针、数组越界、ANR…）",
  "root_cause": "根因分析（2-4 句，指出最可能的类/方法与原因）",
  "trigger_condition": "触发条件（一句话）",
  "reproduction_steps": ["步骤1", "步骤2"],
  "suggested_fix": "修复建议（1-3 句）",
  "confidence": "high | medium | low"
}
```

### 6.4 本次演示的往返记录

- `samples/demo-run-android/`：CrashLab 那次运行（`run-20261231-231949-ec73`）的完整证据——2 条提示词（`llm/requests/`）、本 Agent 返回的 2 份 JSON（`llm/responses/`）、最终 `report.html` / `report.md` 与 2 张触发截图；
- `prompt/03-LLM分析记录.md`：上述提示词与返回 JSON 的逐条对照（并附网页模式 4 条的历史记录）。

---

## 7. 界面与 API

**界面**（`code/webtest/static/`）：左侧「选择待测软件」（目录输入、示例徽章、**设备状态栏 + 启动模拟器按钮**、步数/种子/无头、开始测试）、「运行进度」（进度条 + 当前动作 + 当前界面 + 日志 + 停止）、「历史运行」；右侧汇总指标（测试设备、被测应用、覆盖界面数、耗时、Bug 数、LLM 已分析数）、Bug 卡片（错误信息、堆栈折叠、出错界面、复现步骤、触发截图、LLM 分析）、生成提示词 / 粘贴结果、HTML/Markdown 报告入口。

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/health` | 健康检查、是否配置 API 模式、**设备状态**（adb / 在线设备 / emulator / AVD） |
| GET | `/api/device` | 设备详情 |
| POST | `/api/device/start` | 无在线设备时拉起默认 AVD 并等开机（已就绪返回 `already`） |
| GET | `/api/examples` | 内置示例目录（含 `android-crashlab`） |
| GET | `/api/runs` | 历史运行列表 |
| POST | `/api/runs` | 新建并启动一次测试 `{target_dir, steps=40, seed=null, headless=true}`；目录既不是 APK 也不是网页项目 → 400 |
| GET | `/api/runs/{id}` | 运行详情 + `bugs` + 日志尾部 + `pending_llm` |
| POST | `/api/runs/{id}/cancel` | 停止探索（当前步结束后停） |
| GET | `/api/runs/{id}/report.html` / `report.md` | 报告下载 |
| GET | `/api/runs/{id}/screenshot/{bug}` | 触发截图 |
| GET | `/api/runs/{id}/llm/prompt/{bug}` | 取单条提示词并落盘 |
| POST | `/api/runs/{id}/llm/prompts` | 为未分析 Bug 批量生成提示词文件 `{bug_id: null}` |
| POST | `/api/runs/{id}/llm/response` | 回填一条 LLM 返回 `{bug_id, text}` |
| POST | `/api/runs/{id}/llm/analyze` | 用已配置 API 批量分析（未配置返回 400 并提示 Agent 模式） |

运行未结束时调用 LLM 端点返回 409，避免与后台扫描线程争抢 `bugs.json`。

---

## 8. 待测目录约定

**Android（优先）**：目录里有 `*.apk` 就走 Android 引擎（也可以**直接填单个 `.apk` 文件的路径**，此时只测这一个文件）；多个 APK 会逐个安装、按步数平分（每个至少 5 步）；APK 的包名用 `androguard` 从 manifest 解析；`.apk` 本身也可以在子目录里（只看目录当层，建议把 APK 直接放在待测目录）。

**网页**（兼容保留）：目录本身或 `dist/ public/ build/ www/ site/` 下有 `index.html` 即可；需要启动命令的站点在目录里放 `webtest.json`：

```json
{
  "command": ["python", "-m", "http.server", "{port}", "--bind", "127.0.0.1"],
  "port": null,
  "path": "/",
  "startup_timeout": 30,
  "env": {"NODE_ENV": "test"}
}
```

- `command`：字符串（走 shell）或数组；`{port}` 替换为平台分配的端口，`{root}` 为待测目录
- `port`：可留 `null`（平台随机分配）；`path`：起始路径；`env`：附加环境变量，自动注入 `PORT` / `WEBTEST_PORT`

**内置示例**：

| 目录 | 类型 | 说明 |
|---|---|---|
| `code/examples/android-crashlab` | Android | `CrashLab.apk`（12.7 KB）：「正常操作」只改按钮文字；「触发空指针」执行 `String s = null; s.length()`（`MainActivity.java:45`）→ NullPointerException；「触发数组越界」执行 `int[] a = new int[3]; a[10] = 1`（`MainActivity.java:55`）→ ArrayIndexOutOfBoundsException。源码在 `src/`、`AndroidManifest.xml`，用 JDK17 + aapt2/d8/apksigner 编译签名 |
| `code/examples/buggy-todo` | 网页 | 故意植入 4 个缺陷（3 个未捕获异常 + 1 个 `console.error`） |
| `code/examples/clean-site` | 网页 | 无缺陷对照站（验证不误报） |

---

## 9. 项目结构

```
web-testing-platform/
├── readme.md                  # 本文件
├── LICENSE                    # MIT
├── code/                      # 平台源码（全部可运行代码）
│   ├── run.py                 #   Web 平台入口：python code/run.py
│   ├── cli.py                 #   命令行入口：run / list / prompts / apply / report …
│   ├── requirements.txt
│   ├── webtest/
│   │   ├── app.py             #   FastAPI 路由、设备接口、运行管理（后台线程）
│   │   ├── runner.py          #   一次运行的编排：按目录类型分流（Android / 网页）→ 落盘 → 出报告
│   │   ├── android_engine.py  #   ★ Android 执行引擎：adb / AVD / 安装 / 界面树 / 崩溃识别 / 探索
│   │   ├── explorer.py        #   网页执行引擎：Playwright + 5 类错误监听
│   │   ├── target.py          #   待测网页目录 → 本地站点（静态 / webtest.json 命令）
│   │   ├── bugs.py            #   错误归一化、签名、去重收集器（Java 帧 + Web 帧）
│   │   ├── llm.py             #   两套提示词模板（Android / 网页）、JSON 解析、API 调用
│   │   ├── report.py          #   Markdown / HTML 报告渲染（多模式文案）
│   │   ├── store.py           #   运行目录与产物读写
│   │   ├── util.py            #   时间/ID/JSON 原子写
│   │   └── static/            #   前端：index.html + app.js + style.css（含设备状态栏）
│   ├── examples/
│   │   ├── android-crashlab/  #   演示 APK：CrashLab.apk + 源码（MainActivity.java）+ AndroidManifest.xml
│   │   ├── buggy-todo/        #   网页示例（4 个缺陷）
│   │   └── clean-site/        #   网页对照站
│   └── tests/                 # 37 个 pytest 测试（含 Android 单元测试 + 真实浏览器端到端）
├── video/                     # 演示录像（MP4）：平台操作 demo-platform + 模拟器实屏（CrashLab / Clash / OVAA / AndroGoat / Currency / InjuredAndroid）+ 网页模式 demo-web
├── prompt/                    # 与大模型的完整交互记录
│   ├── README.md
│   ├── 01-构建对话记录.md      #   构建/调试本平台的对话（分轮导出）
│   ├── 02-复现提示词.md        #   可复用的分步提示词
│   └── 03-LLM分析记录.md       #   运行时 Bug 的提示词 → 返回 JSON（Android 2 条 + 网页 4 条）
└── samples/                   # 演示证据（非运行必需）
    ├── ui.png                 #   平台界面截图（Android 运行报告）
    ├── ui-home.png            #   平台界面截图（首页 + 设备栏）
    ├── demo-run-android/      #   Android 演示运行全量产物（report.html / bugs.json / screenshots / llm / …）
    └── demo-run/              #   网页模式演示运行产物（历史）
```

运行产物默认写入 `code/runs/<run_id>/`（已 `.gitignore`），包含 `run.json`、`bugs.json`、`actions.json`、`log.txt`、`screenshots/`、`llm/requests/`、`llm/responses/`、`report.md`、`report.html`。

---

## 10. 设计取舍与评估（课程视角）

**只抓硬崩溃/ANR = 高精确、低召回。** 按课程 L0 的术语：平台报告的 Android 崩溃几乎都是真实存在的运行时错误（误报 FP 很低），偏向**完备（Completeness，允许漏报、不误报）**；它**不可靠（不 Sound）**——逻辑漏洞、越权、明文传输、界面不一致这类问题不会被判出来。这是课程口径下「崩溃/错误」的必然边界，也是后续工作的入口。

**实测印证**：InsecureShop / DamnVulnerableBank / OVAA / AndroGoat 是「漏洞」教学 App，它们的漏洞在逻辑与配置层（越权、硬编码、不安全存储），不是崩溃型，所以本平台对它们报 0 个 Bug——**不是平台坏了，而是它们没有"崩溃"类缺陷**；要抓"漏洞"需要测试预言（差分/蜕变/性质测试）或专门的安全扫描。Clash Meta 是成熟应用，40 步随机探索覆盖 8 个界面、未发现崩溃属正常。

**为什么不做「测试预言」**：课程 L1.7 指出测试的另一半是「怎么判对错」——差分测试、蜕变测试（SetDroid：改设置再改回，行为应一致）、性质测试（PBFDroid：`ϕ=⟨Pre,E,R,Post⟩`，内部数据与界面应一致）。这些针对的是**没有崩溃但行为错误**的缺陷，本平台当前形态按约定不做；若加，最自然的接入点是探索引擎的每步之后（`M5/M6/M7`），报告与 LLM 层无需改动。

**可能的误报（FP）来源**：
- 把系统弹窗/输入超时提示误认成 ANR（已通过只认 `ANR in <包名>` 修掉）；
- 应用崩溃但界面在崩溃前已切走，`last_activity` 可能不准（极端情况下显示「（崩溃后界面）」）；
- 截图只能截到崩溃前最后一帧，不是崩溃对话框本身；
- 某些 App 在模拟器/root 环境下直接退出（如 DamnVulnerableBank 的 `Phone is Rooted`），这不是平台误报，但会让该 App 的探索为空——报告里体现为「0 Bug」+「应用不在前台」的跳过步骤。

**已知限制**：
1. 只连单台设备，不并行跑多台/多 App；
2. 需要登录（输入账号密码）之后的深层界面，随机探索难以到达；
3. 不注入文本输入（Android 侧只做点击/滑动/返回），输入框类缺陷难以触发；
4. 依赖模拟器当前状态（首启权限弹窗、系统崩溃弹窗会影响节奏），换一台 AVD 表现可能略有差异；
5. 每个 App 的步数固定（`steps / App 数`），复杂 App 需要调大 `--steps`；
6. `default` 系统镜像是 userdebug，部分 App 检测到 root 会退出（换 `google_apis` 或真机可绕过，但占空间更多）；
7. 网页模式为兼容保留，主要维护 Android 路径。

**与课件的技术对照**：

| 课件内容 | 本平台对应物 |
|---|---|
| L1.1 模糊测试 / 随机输入 + 断言 + 错误检查 | UI 随机事件探索 + logcat 崩溃监听（Android 侧用运行时崩溃代替 ASan/assert） |
| L1.2 变异测试 / 覆盖率导向（AFL） | 加权随机（点过的控件降权，近似"避免重复路径"）；尚未接入覆盖率反馈 |
| L1.4 符号执行 / Concolic | 未实现（需要 APK 字节码/JS 约束求解，属未来工作） |
| L1.5 组合测试 / 基于模型测试 | 未实现（可对多按钮界面做组合事件序列） |
| L1.7 测试预言（差分/蜕变/性质） | 未实现（见上），扩展点在探索引擎每步之后 |
| L1.8 uiautomator2 / Kea2 | **直接采用**：uiautomator2 读界面树 + 随机探索；参考样例也是 `android-testing-platform` 同源思路（另参见 Kea2 的性质测试，本平台未做） |
| L0 误报/漏报、Precision/Recall、Sound/Completeness | 见本节 |

**评估自己的指标**：`precision = 确认的 Bug 数 / 报告 Bug 数`、`recall = 抓到的植入缺陷数 / 植入缺陷总数`。CrashLab 植入 2 个崩溃点，20 步两种都抓到（`recall = 1.0`），且报告的两条都与源码 `MainActivity.java:45/55` 对得上（`precision = 1.0`）；`clean-site` 与 Clash、InsecureShop、OVAA、AndroGoat 均为 0 误报。只是小样本自测，不代表真实项目的召回率。

---

## 11. 测试

```bash
cd web-testing-platform
python -m pytest code/tests -q
# 37 passed  （含真实启动 Chrome 的端到端测试，耗时约 40 秒；Android 部分是纯单元测试，不需要模拟器）
```

覆盖点：`test_android.py` 8 项——`has_apks`、崩溃块识别（不误报启动日志）、真 ANR 与 WindowManager 焦点超时假 ANR 的区分、`crash_message` 清洗、Java 堆栈顶帧（`MainActivity.java:42`）、同崩溃不同 PID 同签名/不同行号不同签名、收集器去重与 `kind_label`、Android 提示词/报告文案；`test_bugs.py` 签名/去重/URL 归一化；`test_target.py` 静态与命令模式启动；`test_llm.py` 提示词与 JSON 解析；`test_e2e.py` 网页端到端（buggy-todo 抓 4 个、clean-site 零误报）；`test_api.py` 全部 REST 端点（含 LLM 提示词 → 回填 → 报告闭环）。

（Android 部分端到端依赖模拟器，固定在 `samples/demo-run-android/` 留证据，不放进 `pytest` 以免 CI 无法跑。）

---

## 12. 常见问题

- **设备栏显示「未检测到 Android 设备」**：点「现在启动模拟器」；或确认 `adb devices` 能看到 `emulator-5554`；`emulator -accel-check` 看 WHPX 是否可用（BIOS 虚拟化 + Windows 功能）。
- **启动报「无法启动浏览器」**：确认本机装有 Chrome/Edge；否则 `python -m playwright install chromium`。
- **模拟器启动很慢 / 黑屏**：首次冷启动 1–2 分钟属正常；平台默认 `-no-window -gpu swiftshader_indirect -no-snapshot -no-audio`，不要自己再加 `-writable-system` 之类参数。
- **APK 装了但一启动就退出**：先看 `code/runs/<run_id>/log.txt` 是否出现「应用不在前台」很多次；常见原因：App 检测 root/模拟器（如 DamnVulnerableBank 的 `Phone is Rooted`）、首屏权限弹窗未授权、App 崩溃（这时报告里应有 Bug）。
- **为什么是 0 个 Bug**：平台只抓崩溃 / ANR；教学"漏洞"App（InsecureShop 等）不崩溃，网页逻辑缺陷也不抓。先在 `android-crashlab` 上确认链路正常。
- **提示找不到可测内容**：Android 目录直接放 `.apk`（不递归子目录）；网页目录要有 `index.html` 或 `webtest.json`。
- **7860 端口被占**：`python code/run.py --port 7861`。
- **想看着模拟器跑**：去掉界面上的「无头模式」勾选；CLI 用 `--headed`。
- **LLM 按钮点了提示未配置**：那是 API 模式；默认用 Agent 在环模式（生成提示词 → 交给大模型 → 粘贴 JSON），不需要任何 key。
- **想重新编译 CrashLab.apk**：需要 JDK 17 + `build-tools;34.0.0`，步骤：`aapt2 compile` → `aapt2 link`（带 `--java` 生成 R.java）→ `javac -encoding UTF-8`（注意源码是中文注释/字符串，Windows 默认 GBK 会报不可映射字符）→ `d8` → `zipalign` → `apksigner sign`；本仓库已附带编译好的 APK，一般不需要重编。

---

## 13. 许可与作者

MIT License。作者：蔡良伟（学号 202622330501）。2026-12。
参考样例：<https://github.com/jinglingsun/android-testing-platform>（本平台参考其 adb + uiautomator2 的 Android 动态执行思路，按课程要求做成**网页版平台**并用大模型重写实现，未复用其代码）。
