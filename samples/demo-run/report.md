# WebTest 自动测试报告

## 一、运行概览

- 运行编号：`run-20261231-113624-12ea`
- 待测目录：`C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\buggy-todo`
- 待测站点：http://127.0.0.1:60797/
- 开始时间：2026-12-31 11:36:24
- 探索步数：40 / 40（随机种子 2026）
- 访问页面数：3
- 耗时：14.0 秒
- 发现 Bug：4 个（高 3 / 中 1 / 低 0）

## 二、Bug 汇总

| 编号 | 标题 | 类型 | 严重性 | 触发次数 | 状态 |
|---|---|---|---|---|---|
| BUG-001 | 导出 JSON 时读取空值 length 抛空指针异常 | 未捕获异常 | 高 | 3 | 已分析 |
| BUG-003 | 任务列表为空时点击「统计」读取 undefined.text 崩溃 | 未捕获异常 | 高 | 2 | 已分析 |
| BUG-004 | 空输入提交时访问不存在的提示元素 focus 崩溃 | 未捕获异常 | 高 | 1 | 已分析 |
| BUG-002 | 同步云端失败只打 console.error，界面无任何反馈 | 控制台错误 | 中 | 2 | 已分析 |

## 三、Bug 详情

### BUG-001 · 导出 JSON 时读取空值 length 抛空指针异常

- **类型**：未捕获异常（`js_error`）
- **严重性**：高
- **签名**：`6bb5631a17`
- **出错页面**：http://127.0.0.1:60797/
- **首次触发**：第 2 步；累计触发 3 次
- **截图**：![BUG-001](screenshots/BUG-001.png)

**错误信息**

```
Cannot read properties of null (reading 'length')
```

**堆栈**

```
TypeError: Cannot read properties of null (reading 'length')
    at HTMLButtonElement.exportJson (http://127.0.0.1:60797/app.js:79:22)
```

**复现步骤（出错前探索引擎的操作序列）**

1. button 「已完成」
2. button#export-btn 「导出 JSON」

**LLM 根因分析**

- 结论：导出 JSON 时读取空值 length 抛空指针异常
- 分类：空指针/未定义访问（TypeError）；置信度：high
- 根因：app.js:79 的 exportJson 中，raw = JSON.parse(localStorage.getItem('todos'))。应用从未把 todos 写入 localStorage，getItem 返回 null，JSON.parse(null) 结果为 null，随后访问 raw.length 抛出 TypeError。
- 触发条件：页面加载后直接点击「导出 JSON」按钮。
- 修复建议：读取时兜底为空数组 const raw = JSON.parse(localStorage.getItem('todos') || '[]')，并对无数据的情况给出界面提示。
- 最小复现步骤：
  1. 打开站点首页
  2. 无需任何前置操作，直接点击「导出 JSON」
  3. 控制台抛出 TypeError，导出功能完全不可用

### BUG-003 · 任务列表为空时点击「统计」读取 undefined.text 崩溃

- **类型**：未捕获异常（`js_error`）
- **严重性**：高
- **签名**：`1cd35427b6`
- **出错页面**：http://127.0.0.1:60797/index.html
- **首次触发**：第 17 步；累计触发 2 次
- **截图**：![BUG-003](screenshots/BUG-003.png)

**错误信息**

```
Cannot read properties of undefined (reading 'text')
```

**堆栈**

```
TypeError: Cannot read properties of undefined (reading 'text')
    at HTMLButtonElement.showStats (http://127.0.0.1:60797/app.js:67:63)
```

**复现步骤（出错前探索引擎的操作序列）**

1. 直接打开 http://127.0.0.1:60797/index.html
2. button#sync-btn 「同步云端」
3. a 「关于本工具」
4. a 「回到任务清单」
5. button 「未完成」
6. button#stats-btn 「统计」

**LLM 根因分析**

- 结论：任务列表为空时点击「统计」读取 undefined.text 崩溃
- 分类：空指针/未定义访问（TypeError）；置信度：high
- 根因：app.js:67 的 showStats() 用 todos[todos.length - 1] 取最新任务，但没有判断列表是否为空。初始状态或清空后 todos 为空，latest 为 undefined，执行 latest.text.toUpperCase() 抛出 TypeError。
- 触发条件：任务列表为空（首次加载、刷新后或清空后）时点击「统计」。
- 修复建议：计算前先判空：if (!latest) { box.textContent = '暂无任务'; } 否则再读取 latest.text，也可用可选链 latest?.text ?? ''。
- 最小复现步骤：
  1. 打开首页（此时列表为空）
  2. 点击「统计」
  3. 控制台抛出 TypeError，统计结果无法显示

### BUG-004 · 空输入提交时访问不存在的提示元素 focus 崩溃

- **类型**：未捕获异常（`js_error`）
- **严重性**：高
- **签名**：`5a1bbc087e`
- **出错页面**：http://127.0.0.1:60797/index.html
- **首次触发**：第 25 步；累计触发 1 次
- **截图**：![BUG-004](screenshots/BUG-004.png)

**错误信息**

```
Cannot read properties of null (reading 'focus')
```

**堆栈**

```
TypeError: Cannot read properties of null (reading 'focus')
    at addTodo (http://127.0.0.1:60797/app.js:48:41)
    at HTMLFormElement.<anonymous> (http://127.0.0.1:60797/app.js:90:5)
```

**复现步骤（出错前探索引擎的操作序列）**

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

**LLM 根因分析**

- 结论：空输入提交时访问不存在的提示元素 focus 崩溃
- 分类：空指针/未定义访问（TypeError）；置信度：high
- 根因：app.js:48 的 addTodo() 在输入为空时调用 document.getElementById('empty-tip').focus()，但页面上的提示元素 id 是 empty-hint，getElementById 返回 null，访问 focus 抛 TypeError。空输入提交必然崩溃，且页面没有任何空输入提示。
- 触发条件：输入框为空时点击「添加」或在输入框内按回车。
- 修复建议：把 id 改为页面实际存在的 empty-hint，并判空：const tip = document.getElementById('empty-hint'); if (tip) tip.focus();
- 最小复现步骤：
  1. 打开首页
  2. 保持输入框为空（或清空后），点击「添加」
  3. 控制台抛出 TypeError，添加失败且界面无提示

### BUG-002 · 同步云端失败只打 console.error，界面无任何反馈

- **类型**：控制台错误（`console_error`）
- **严重性**：中
- **签名**：`2b98745a88`
- **出错页面**：http://127.0.0.1:60797/index.html
- **首次触发**：第 13 步；累计触发 2 次
- **截图**：![BUG-002](screenshots/BUG-002.png)

**错误信息**

```
SyncService: 未配置云端端点，同步失败 (code=E_NO_ENDPOINT)
```

**堆栈**

```
at http://127.0.0.1:60797/app.js:84:11
```

**复现步骤（出错前探索引擎的操作序列）**

1. 直接打开 http://127.0.0.1:60797/index.html
2. button#sync-btn 「同步云端」

**LLM 根因分析**

- 结论：同步云端失败只打 console.error，界面无任何反馈
- 分类：错误处理缺失/控制台错误；置信度：high
- 根因：app.js:84 的 syncCloud() 没有实现真正的同步请求，只在控制台输出「未配置云端端点，同步失败 (code=E_NO_ENDPOINT)」，也没有向用户提示。用户点击「同步云端」后界面毫无变化，失败被静默吞掉。
- 触发条件：点击「同步云端」按钮。
- 修复建议：对未配置端点的情况给出界面提示（toast 或禁用按钮并说明原因），或补齐同步接口与失败重试；不要把失败只留在控制台。
- 最小复现步骤：
  1. 打开站点首页
  2. 点击「同步云端」
  3. 控制台出现错误日志，但页面没有任何提示或状态变化
