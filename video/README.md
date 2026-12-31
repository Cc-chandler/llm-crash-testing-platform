# video/ — 演示录像

本目录存放平台实际运行的录像，全部为 **MP4（H.264）**，Chrome / Edge / PotPlayer / VLC 均可直接播放。

| 文件 | 时长 | 录的是什么 |
|---|---|---|
| `demo-platform.mp4` | 2:15 | 平台网页端完整操作：选示例 `android-crashlab` → 20 步 / 种子 2026 → 实时进度与日志 → 完成（2 个 Bug）→ 平台内报告 → 打开 HTML 报告（检测项与结果 / 探索覆盖 / Bug 详情） |
| `demo-android-crashlab.mp4` | 1:50 | 模拟器实屏：CrashLab 20 步探索。点到「触发空指针」「触发数组越界」→ 系统弹窗 `CrashLab keeps stopping` → 平台关闭弹窗、重新拉起应用继续探索，共 2 个 Bug |
| `demo-android-clash.mp4` | 2:34 | 模拟器实屏：Clash Meta（`universal-release.apk`）40 步探索。Settings / AppSettings / Logs / Logcat / Help / OverrideSettings 等 8 个界面，0 个 Bug |
| `demo-android-ovaa.mp4` | 1:08 | 模拟器实屏：OVAA（Oversecured Vulnerable Android App 1.0.0）20 步。停在登录页 `LoginActivity`（平台只做点击 / 滑动 / 返回，不输入文本），0 个 Bug |
| `demo-android-androgoat.mp4` | 1:22 | 模拟器实屏：AndroGoat（OWASP 教学 App）25 步。覆盖 Main / HardCode / HardcodeView 3 个界面，在「Hardcode Issues」页反复点击输入框、按 VERIFY 提交 promocode，0 个 Bug |
| `demo-android-currency.mp4` | 1:24 | 模拟器实屏：Currency（F-Droid 上的普通开源汇率换算 App）25 步。点币种行、Add 添加货币、CLEAR 清空、切换 CZK / GBP 等，2 个界面（Main / ChoiceDialog），0 个 Bug |
| `demo-android-injuredandroid.mp4` | 1:34 | 模拟器实屏：InjuredAndroid（B3nac 教学靶场 App，15 个关卡入口）30 步探索。Main 列表 → FLAG FOUR - LOGIN 2 / FLAG SIX - LOGIN 3 两个关卡页，在 flag 输入框反复 SUBMIT，3 个界面，0 个 Bug |
| `demo-web.mp4` | 0:50 | 网页模式：`buggy-todo` 30 步 / 种子 2026 → 4 个 Bug（3 个未捕获异常 + 1 个 `console.error`）→ HTML 报告 |

## demo-platform.mp4 时间轴

| 时间 | 画面 |
|---|---|
| 0:00–0:10 | 打开平台首页（顶部设备栏：Android 设备已连接 `emulator-5554`；示例徽章含 `android-crashlab`）→ 点示例 → 步数 20、种子 2026 → 点「开始测试」 |
| 0:10–1:50 | 运行进度实时推进：进度条、当前动作（点击「触发空指针」「触发数组越界」…）、日志滚动（第 1 步就抓到 `FATAL EXCEPTION`） |
| 1:50–2:02 | 测试完成：汇总（测试设备、被测应用、探索步数 20/20、覆盖界面 1、耗时 107.3 秒、发现 Bug 2、高 2 / 中 0 / 低 0）与两张 Bug 卡片（堆栈、复现步骤、触发截图） |
| 2:02–2:15 | 打开 HTML 报告：结论条 → 检测项与结果（应用崩溃、ANR、权限弹窗、崩溃弹窗、异常退出恢复、界面探索覆盖）→ 探索覆盖 → Bug 详情 |

## demo-android-crashlab.mp4 里能看到什么

| 时间 | 画面 |
|---|---|
| 0:00–0:10 | 模拟器启动 CrashLab（三个按钮：正常操作 / 触发空指针 / 触发数组越界） |
| 0:10–0:35 | 第 1 步点到「触发空指针」→ 应用崩溃 → 系统弹窗 `CrashLab keeps stopping` → 平台点「Close app」并重新拉起应用 |
| 0:35–1:50 | 继续随机点击：再次触发空指针、触发数组越界（第 2 个 Bug），崩溃 / 重启 / 再进入循环，直到 20 步结束 |

## 说明

- 录像都是平台真实运行的画面（Android 段为模拟器 `emulator-5554` 实屏，网页段为浏览器页面），未剪辑、未配音。
- 出现 0 个 Bug 的 App 不代表平台失效：平台只统计**崩溃 / ANR**（logcat 里的 `FATAL EXCEPTION` / `ANR in <包名>`）。OVAA、AndroGoat、InsecureShop 这类教学 App 的漏洞在逻辑与配置层（越权、硬编码、不安全存储），不是崩溃型；Clash 是成熟应用。详见 readme §10、§12。
- 为什么 OVAA / AndroGoat 只停在一个界面：平台的输入只有点击、滑动、返回，不做文本输入；登录页、promocode 校验过不去，所以探索停在入口界面——这是当前探索策略的已知边界（readme §5.2）。
- 想自己再录：平台运行时用任意录屏工具（OBS / 模拟器自带录屏 / `adb shell screenrecord`）录模拟器窗口即可，产物即 MP4。
