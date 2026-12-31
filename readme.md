# WebTest — 网页应用自动测试平台

> 《软件安全》课程期末小项目（占总成绩 50%）。
> **用大模型实现**的 Web 应用自动化测试平台：**输入待测软件所在目录 → 在真实浏览器中动态执行 → 捕获崩溃与运行时错误 → 大模型根因分析 → 输出 bug 报告**。
> 平台自身是一个 Web 应用（FastAPI + 原生前端），待测对象是**本地 Web 项目目录**。

![平台界面](samples/ui.png)

---

## 1. 对照课程的硬性要求

| 课程要求 | 本平台的实现 |
|---|---|
| 用任何一款大模型实现 | 平台的架构、编码、调试与文档由大模型（本 Agent）完成，`prompt/` 保存完整对话过程；平台**运行时**的 bug 根因分析也由大模型完成（Agent 在环，见 §5） |
| 输入：待测软件所在的目录 | Web 界面填写目录，或 CLI 传入路径；自动识别静态站点（`index.html`）或 `webtest.json` 指定的启动命令 |
| 动态执行该软件 | Playwright 驱动真实 Chrome，随机点击 / 填表 / 下拉 / 回车 / 后退 / 刷新 / 跨页跳转 |
| 崩溃/错误发生时捕获 | 捕获 5 类**浏览器硬错误**：未捕获异常、`console.error`、请求失败、HTTP 5xx、页面崩溃 |
| 输出：找到的 bug | 去重后的 Bug 列表（`BUG-001`…），含错误信息、堆栈、复现步骤、触发截图、LLM 根因分析；输出 `report.md` 与 `report.html` |
| 目录：`readme.md` `code/` `video/` `prompt/` | 见 §8 项目结构 |

---

## 2. 快速开始

环境要求：Windows / macOS / Linux，Python ≥ 3.10，本机装有 Chrome 或 Edge（也可用 Playwright 自带浏览器）。

```bash
# 1) 安装依赖
pip install -r code/requirements.txt
# 若本机没有 Chrome/Edge，再装 Playwright 自带浏览器：
# python -m playwright install chromium

# 2) 启动 Web 平台（默认 http://127.0.0.1:7860，自动打开浏览器）
python code/run.py

# 3) 在页面里：点示例「buggy-todo」→ 点「开始测试」→ 等 15 秒左右看报告
```

不想开界面，也可以直接用命令行：

```bash
python code/cli.py run code/examples/buggy-todo --steps 40 --seed 2026   # 跑一次测试
python code/cli.py list                                                   # 历史运行
python code/cli.py prompts <run_id>                                       # 生成 LLM 提示词
python code/cli.py apply <run_id> BUG-001 resp.json                       # 回填 LLM 分析
```

**实测结果**（`code/examples/buggy-todo`，40 步，随机种子 2026）：13–15 秒抓出植入的 **4 个缺陷**（3 个未捕获异常 + 1 个 `console.error`），3 个不同种子均能抓齐；对照站点 `clean-site` 为 0 误报。原始报告见 [`samples/demo-run/report.html`](samples/demo-run/report.html)。

---

## 3. 工作流程

```
待测目录 ──► ① 解析目录、起本地站点（127.0.0.1 随机端口）
          ──► ② Playwright 打开页面，按「加权随机」策略探索 N 步
          ──► ③ 事件监听捕获 5 类运行时错误（同时记录触发前的操作轨迹）
          ──► ④ 按签名去重、计数、截屏
          ──► ⑤ 生成提示词 → 大模型根因分析 → 回填 JSON
          ──► ⑥ 输出 report.md / report.html / 界面卡片
```

| 步骤 | 代码位置 | 说明 |
|---|---|---|
| ① 站点启动 | `code/webtest/target.py` | 静态站点用标准库 `ThreadingHTTPServer`；需要命令的站点读目录内 `webtest.json`，等待端口就绪，测完自动关闭 |
| ② 探索 | `code/webtest/explorer.py` | 每步快照页面上可见可交互元素（`a/button/input/select/textarea/[role=button]/[onclick]`），按权重随机操作；70% 交互，8% 后退，10% 刷新，其余跳转已发现的同源链接 |
| ③ 捕获 | `code/webtest/explorer.py` | `pageerror` / `console` / `requestfailed` / `response` / `crash` 五个监听器 |
| ④ 去重 | `code/webtest/bugs.py` | 签名 = `sha1(kind + 归一化消息 + 堆栈顶帧)` |
| ⑤ LLM | `code/webtest/llm.py` | 构造提示词、解析 JSON、回填；支持「Agent 在环」与 OpenAI 兼容 API 两种模式 |
| ⑥ 报告 | `code/webtest/report.py` | 同时渲染 Markdown 与自包含 HTML |
| Web 服务 | `code/webtest/app.py` | REST API + 静态前端 |
| 前端 | `code/webtest/static/` | 原生 HTML/CSS/JS，零构建 |

---

## 4. 待测目录约定

**静态站点（最常见）**：目录本身或 `dist/`、`public/`、`build/`、`www/`、`site/` 下有 `index.html` 即可，直接可用。

**需要启动命令的站点**（如需要 `npm run dev` / `python app.py`）：在待测目录放一个 `webtest.json`：

```json
{
  "command": ["python", "-m", "http.server", "{port}", "--bind", "127.0.0.1"],
  "port": null,
  "path": "/",
  "startup_timeout": 30,
  "env": {"NODE_ENV": "test"}
}
```

- `command`：字符串（走 shell）或数组；`{port}` 会被替换为平台分配的端口，`{root}` 为待测目录
- `port`：可留 `null`（平台随机分配）；自己指定端口时也要保证命令真的监听它
- `path`：起始路径，默认 `/`
- `env`：附加环境变量；自动注入 `PORT` / `WEBTEST_PORT`

平台只监听 `127.0.0.1`，不对外暴露；测试结束自动停掉静态服务或子进程。

**内置示例**：`code/examples/buggy-todo`（故意植入 4 个缺陷：3 个未捕获异常 + 1 个 `console.error`）、`code/examples/clean-site`（无缺陷对照站）。`buggy-todo` 的缺陷与触发方式见 `prompt/03-LLM分析记录.md`。

---

## 5. 大模型怎么用：两种模式

### 5.1 Agent 在环模式（默认，本项目采用）

平台**不调用外部 API、不需要 key**。页面右上角显示「Agent 在环模式」。流程：

1. 测试完成后，在某个 Bug 卡片上点 **「生成提示词」**（或顶部「生成全部 LLM 提示词」）
2. 平台把证据组织成提示词，弹窗可一键复制，同时保存到 `code/runs/<run_id>/llm/requests/BUG-xxx.md`
3. 把提示词交给大模型（本项目即 **本 Agent**），它会返回一个 JSON
4. 回到卡片点 **「粘贴 LLM 结果」**，粘贴后点「应用分析」——平台自动截取 JSON、校验字段、回填严重性/标题/根因/复现步骤/修复建议，并刷新报告

若粘贴内容不合法，平台会明确报错（「解析 LLM 返回失败：…」），不会静默吞掉。

### 5.2 API 模式（可选）

设置以下环境变量后重启平台，页面会出现「用已配置 API 分析全部」按钮，逐条调用并回填：

```bash
WEBTEST_LLM_API_KEY=sk-xxx
WEBTEST_LLM_BASE_URL=https://api.openai.com/v1   # 任意 OpenAI 兼容接口（可选）
WEBTEST_LLM_MODEL=gpt-4o-mini                    # 可选
```

> ⚠️ 密钥只从环境变量读取，**不要写进代码或 `prompt/`**。单条分析失败不影响其余条目，结果里会列出失败项。

### 5.3 要求大模型输出的 JSON 结构

```json
{
  "title": "一句话概括（≤40字）",
  "severity": "high | medium | low",
  "category": "错误分类",
  "root_cause": "根因分析（2-4 句，指出最可能的代码位置与原因）",
  "trigger_condition": "触发条件（一句话）",
  "reproduction_steps": ["步骤1", "步骤2"],
  "suggested_fix": "修复建议（1-3 句）",
  "confidence": "high | medium | low"
}
```

### 5.4 本次演示的往返记录

`samples/demo-run/` 保存了一次真实运行的完整证据：4 条提示词（`llm/requests/`）、本 Agent 返回的 4 份 JSON（`llm/responses/`）、最终 `report.html` 与 4 张触发截图。提示词与返回的逐条对照见 `prompt/03-LLM分析记录.md`。

---

## 6. 捕获口径与探索策略

### 6.1 抓什么（Q2 已定：只抓浏览器硬错误）

| 类型 `kind` | 触发源 | 默认严重性 |
|---|---|---|
| `js_error` | `pageerror`：未捕获异常 / 未处理的 Promise 拒绝 | 高 |
| `console_error` | `console.error` | 中 |
| `network_failed` | `requestfailed`（**排除**导航导致的 `net::ERR_ABORTED`） | 中 |
| `http_5xx` | 响应状态 ≥ 500 | 高 |
| `page_crash` | 渲染进程崩溃 | 高 |

**主动过滤的噪声**：
- 浏览器对 4xx/5xx 资源会额外打一条 `Failed to load resource` 的 console.error —— 忽略它，交给 `response`/`requestfailed` 统一记录，避免每个 404（如 favicon）都变成一个 Bug；
- 导航打断的请求（`ERR_ABORTED`）不算失败；
- 弹窗 `alert/confirm/prompt` 自动取消并记入日志，不算 Bug。

**不抓什么**：404、样式/布局异常、业务逻辑错误（"结果算错了"）。这些不是"崩溃/错误"，而是需要**测试预言（Oracle）**才能判定的问题（见 §9）。

### 6.2 探索策略

- **加权随机**：同一页面状态下，元素被选中的权重 = `1 / (1 + 已选次数)^1.6`，点过的按钮会被降权，避免纯随机反复点同一个按钮；
- **状态重置**：刷新 / 后退 / 跳转后权重清零，并重置「当前操作轨迹」（`trail` 最多保留 25 步），让"空列表""初始状态"这类依赖初始状态的缺陷也能被复现；
- **边界输入池**：空串、`test`、中文、超长文本（180 字符）、纯数字、HTML 片段；
- **复现步骤**：错误发生时，`trail` 包含"出错前已完成的动作 + 正在执行的那一步"（例如「点击 button#add-btn『添加』」），报告里直接可读。

### 6.3 签名与去重

```
signature = sha1( kind | 归一化消息 | 堆栈顶帧(文件:行号) )[:10]
```

- 归一化：去掉 `0x…` 地址，5 位以上长数字替换为 `#`，压缩空白 → 同一错误触发多次只算 1 个 Bug，`count` 累加；
- 同一行、不同列号 → 同一 Bug；同一消息但来自不同代码行 → 不同 Bug；
- 每个 Bug 首次触发时自动截一张图（`screenshots/BUG-xxx.png`）。

---

## 7. 界面与 API

Web 界面（`code/webtest/static/`）：左侧填目录、示例徽章、步数/种子/无头选项、实时进度（进度条 + 当前动作 + 日志尾部 + 停止按钮）、历史运行；右侧汇总指标、Bug 卡片（错误信息、堆栈折叠、复现步骤、触发截图、LLM 分析/待分析操作）、生成提示词/粘贴结果、HTML/Markdown 报告入口。

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/health` | 健康检查、是否配置 API 模式 |
| GET | `/api/examples` | 内置示例目录 |
| GET | `/api/runs` | 历史运行列表 |
| POST | `/api/runs` | 新建并启动一次测试 `{target_dir, steps=40, seed=null, headless=true}`（目录不存在直接返回 400） |
| GET | `/api/runs/{id}` | 运行详情 + `bugs` + 日志尾部 + `pending_llm` |
| POST | `/api/runs/{id}/cancel` | 停止探索（当前步结束后停） |
| GET | `/api/runs/{id}/report.html` / `report.md` | 报告下载 |
| GET | `/api/runs/{id}/screenshot/{bug}` | 触发截图 |
| GET | `/api/runs/{id}/llm/prompt/{bug}` | 取单条提示词并落盘 |
| POST | `/api/runs/{id}/llm/prompts` | 为未分析 Bug 批量生成提示词文件 |
| POST | `/api/runs/{id}/llm/response` | 回填一条 LLM 返回 `{bug_id, text}` |
| POST | `/api/runs/{id}/llm/analyze` | 用已配置 API 批量分析（未配置返回 400 并提示 Agent 模式） |

运行未结束时调用 LLM 端点返回 409，避免与后台扫描线程争抢 `bugs.json`。

---

## 8. 项目结构

```
web-testing-platform/
├── readme.md                  # 本文件
├── LICENSE                    # MIT
├── code/                      # 平台源码（全部可运行代码）
│   ├── run.py                 #   Web 平台入口：python code/run.py
│   ├── cli.py                 #   命令行入口：run / list / prompts / apply / report / demo
│   ├── requirements.txt
│   ├── webtest/
│   │   ├── app.py             #   FastAPI 路由与运行管理（后台线程）
│   │   ├── runner.py          #   一次运行的编排：起站点→探索→落盘→出报告
│   │   ├── target.py          #   待测目录 → 本地站点（静态 / webtest.json 命令）
│   │   ├── explorer.py        #   Playwright 探索引擎 + 5 类错误监听
│   │   ├── bugs.py            #   错误归一化、签名、去重收集器
│   │   ├── llm.py             #   提示词模板、JSON 解析、API 调用
│   │   ├── report.py          #   Markdown / HTML 报告渲染
│   │   ├── store.py           #   运行目录与产物读写
│   │   ├── util.py            #   时间/ID/JSON 原子写
│   │   └── static/            #   前端：index.html + app.js + style.css
│   ├── examples/
│   │   ├── buggy-todo/        #   故意植入 4 个缺陷的示例站
│   │   └── clean-site/        #   无缺陷对照站
│   └── tests/                 # 29 个 pytest 测试（含真实浏览器端到端）
├── video/                     # 演示录像（demo-web.webm）+ 录制说明与脚本
├── prompt/                    # 与大模型的完整交互记录
│   ├── README.md
│   ├── 01-构建对话记录.md      #   构建/调试本平台的对话（分轮导出）
│   ├── 02-复现提示词.md        #   可复用的分步提示词
│   └── 03-LLM分析记录.md       #   运行时 4 条 Bug 的提示词→返回 JSON
└── samples/                   # 演示证据（非运行必需）
    ├── ui.png                 #   平台界面截图
    └── demo-run/              #   一次真实运行的 report.html / report.md / bugs.json / llm/ / screenshots/
```

运行产物默认写入 `code/runs/<run_id>/`（已 `.gitignore`），包含 `run.json`、`bugs.json`、`actions.json`、`log.txt`、`screenshots/`、`llm/requests/`、`llm/responses/`、`report.md`、`report.html`。

---

## 9. 设计取舍与评估（课程视角）

**只抓硬错误 = 高精确、低召回。** 按课程 L0 的术语：本平台对硬错误的报告几乎都是真实存在的运行时错误（误报 FP 很少），因此偏向**完备（Completeness，允许漏报、不误报）**；它**不可靠（不 Sound）**——大量逻辑缺陷、界面不一致、权限问题不会被判出来。这是 Q2 决策的必然结果，也是后续工作的入口。

**为什么不做「测试预言」**：课程 L1.7 指出测试的另一半是「怎么判对错」——差分测试、蜕变测试（SetDroid：改设置再改回，行为应一致）、性质测试（PBFDroid：`ϕ=⟨Pre,E,R,Post⟩`，内部数据与界面应一致）。这些针对的是**没有崩溃但行为错误**的缺陷，本平台当前形态按约定不做；若加，最自然的接入点是探索引擎的每步之后（`M5/M6/M7`），报告与 LLM 层无需改动。

**可能的误报（FP）来源**：只在本机环境出现的错误（如测试环境未配置的后端接口导致的 5xx）、第三方脚本报错、浏览器的扩展注入。平台用「过滤 404/favicon 噪声 + 只认 5 类信号」压低 FP，但没有做根因归因，因此报告里的"环境相关错误"需要人看一眼。

**评估自己的指标**：`precision = 确认的 Bug 数 / 报告 Bug 数`、`recall = 抓到的植入缺陷数 / 植入缺陷总数`。在 `buggy-todo` 上：植入 4 个，40 步抓到 4 个（`recall = 1.0`），4 条都是真实缺陷（`precision = 1.0`）；在 `clean-site` 上为 0 误报。这只是小样本自测，不代表真实项目的召回率。

**与课件的技术对照**：

| 课件内容 | 本平台对应物 |
|---|---|
| L1.1 模糊测试 / 随机输入 + 断言 + 错误检查 | 探索引擎的随机交互 + 5 类监听器（不用 ASan/assert，改用浏览器运行时事件） |
| L1.2 变异测试 / 覆盖率导向（AFL） | 加权随机选择（点过的元素降权）；尚未接入 JS 覆盖率反馈，是下一步 |
| L1.4 符号执行 / Concolic | 未实现（需要 JS 约束求解，属未来工作） |
| L1.5 组合测试 / 基于模型测试 | 未实现（可对表单字段做 Pairwise 生成） |
| L1.7 测试预言（差分/蜕变/性质） | 未实现（Q2 决策：只抓硬错误），扩展点见上 |
| L1.8 uiautomator2 / Kea2 | 换成网页侧等价物：Playwright + 浏览器事件 |
| L0 误报/漏报、Precision/Recall、Sound/Completeness | 见本节 |

**已知限制**：
1. 只做单标签页会话，弹窗/新窗口会跟踪但不会并行探索；
2. 需要登录的站点无凭据注入能力（可在 `webtest.json` 里放一次性脚本或扩展引擎）；
3. 纯随机探索对"必须按特定顺序操作"的深层路径效率有限；
4. 单次运行默认 40 步（约 15 秒），不会自动扩展步数；需要更多探索时调大 `--steps`。

---

## 10. 测试

```bash
cd web-testing-platform
python -m pytest code/tests -q
# 29 passed  （含真实启动 Chrome 的端到端测试，耗时约 35 秒）
```

覆盖点：`test_bugs.py` 签名/去重/URL 归一化；`test_target.py` 静态与命令模式启动、错误目录；`test_llm.py` 提示词与 JSON 解析、回填；`test_e2e.py` 对 `buggy-todo` 的真实扫描（必须抓到 4 个植入缺陷、证据齐全、报告含每个 Bug）与 `clean-site` 零误报；`test_api.py` 全部 REST 端点，包括 LLM 提示词→回填→报告更新的闭环。

---

## 11. 常见问题

- **启动报「无法启动浏览器」**：先确认本机装有 Chrome/Edge；否则 `python -m playwright install chromium`。
- **提示找不到 `index.html`**：确认待测目录（或其 `dist/ public/ build/ www/ site/`）下有入口文件；否则写 `webtest.json`。
- **想看着浏览器跑**：界面上取消勾选「无头模式」，或 CLI 加 `--headed`。
- **7860 端口被占**：`python code/run.py --port 7861`。
- **为什么结果是 0 个 Bug**：平台只抓 5 类硬错误；先在示例 `buggy-todo` 上确认链路，再换真实站点。
- **LLM 按钮点了提示未配置**：那是 API 模式；默认用 Agent 在环模式（生成提示词 → 交给大模型 → 粘贴 JSON），不需要任何 key。

---

## 12. 许可与作者

MIT License。作者：蔡良伟（学号 202622330501）。2026-12。
参考样例：<https://github.com/jinglingsun/android-testing-platform>（本平台为 Web 方向独立实现，未复用其代码）。
