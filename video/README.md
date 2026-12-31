# video/ — 演示录像

本目录存放平台成功运行的演示录像（WebM，浏览器直接能播）。

## 当前文件

| 文件 | 说明 |
|---|---|
| `demo-android.webm` | **Android 模式演示**（约 18 秒，1280×900）：打开平台 → 历史里选 `android-crashlab` 这次运行 → 滚动查看概览（测试设备 `emulator-5554`、被测应用 `com.webtest.crashlab`、覆盖界面 1、耗时 88.6 秒、2 个 Bug）与两张 Bug 卡片（崩溃堆栈、触发步骤、截图、LLM 根因分析）→ 回到顶部点示例徽章 |
| `demo-web.webm` | **网页模式演示**（约 29 秒，1280×800）：历史报告 → 选 `buggy-todo` → 改成 30 步开始测试 → 进度实时变化 → 抓到 4 个 Bug → 打开「生成提示词」弹窗 |
| `record_demo_android.py` | 录 `demo-android.webm` 的脚本（平台运行时执行；没有历史运行时会自动从 `samples/demo-run-android/` 恢复一份） |
| `record_demo.py` | 录 `demo-web.webm` 的脚本（历史版本，同理可用） |

## demo-android.webm 里录了什么

| 时间 | 画面 |
|---|---|
| 0–2 s | 打开平台首页（顶部显示 Android 设备已连接 `emulator-5554`、示例徽章含 `android-crashlab`） |
| 2–4 s | 点历史运行 `android-crashlab`（完成），右侧出现汇总：测试设备、被测应用、探索步数 20/20、覆盖界面 1、耗时 88.6 s、发现 Bug 2、高 2 / 中 0 / 低 0、LLM 已分析 2/2 |
| 4–12 s | 滚动查看 BUG-001：`FATAL EXCEPTION: main | java.lang.NullPointerException …`、堆栈折叠、复现步骤「点击「触发空指针」」、触发截图（CrashLab 三按钮界面）、LLM 根因分析（含 `MainActivity.java:45` 定位与修复建议） |
| 12–18 s | 继续滚动查看 BUG-002（`ArrayIndexOutOfBoundsException`，触发 5 次），回到顶部点一下示例徽章 |

> 说明：Android 运行本身耗时约 90 秒（模拟器安装 + 20 步探索），录像没有录实时跑的过程，而是录「已完成的报告」；
> 实时探索的每一步日志、动作与 Bug 增长见 `samples/demo-run-android/log.txt` 与 `report.html`。
> 若想录实时过程：平台运行时点示例 `android-crashlab` → 开始测试，等 90 秒即可，脚本可照 `record_demo_android.py` 改成「点击开始按钮 + 等 `测试完成`」。

## 重新录制

```bash
# 终端 1：启动平台
python code/run.py --no-browser --port 7860

# 终端 2：录屏（输出 video/demo-android.webm 或 video/demo-web.webm）
python video/record_demo_android.py
python video/record_demo.py
```

脚本用 Playwright 的 `record_video` 直接录浏览器里运行的真实页面，不需要 OBS。若想配旁白，用任意剪辑软件把 webm 与录音合成，或改用 OBS 录整个桌面。

## 配音稿（Android 版，可选，约 18 秒）

> 这是 WebTest，网页版的 Android 应用自动测试平台，输入是待测 APK 所在目录。
> 顶部显示模拟器已经连上，左边选示例 CrashLab，点开始测试——平台会安装 APK、在模拟器里随机点击探索二十步，从 logcat 里抓崩溃。
> 右边是这次运行的结果：两个 Bug，空指针和数组越界，各自带崩溃堆栈、触发步骤、出错截图，以及大模型给出的根因分析和修复建议。
