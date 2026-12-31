# WebTest · Android 应用自动测试报告

## 一、运行概览

- 运行编号：`run-20261231-231949-ec73`
- 待测目录：`C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\android-crashlab`
- 测试设备：`emulator-5554`（Android API 33）
- 被测应用：com.webtest.crashlab
- 开始时间：2026-12-31 23:19:49
- 探索步数：20 / 20（随机种子 2026）
- 覆盖界面数：1
- 耗时：90.3 秒
- 发现 Bug：2 个（高 2 / 中 0 / 低 0）

> **结论**：完成 20 步探索、覆盖 1 个界面，发现 2 个问题（高 2 / 中 0 / 低 0）。

## 二、检测项与结果

| 检测项 | 检测方法（数据源） | 覆盖 | 结果 |
|---|---|---|---|
| 应用崩溃（未捕获异常） | logcat crash 缓冲 · FATAL EXCEPTION（须含被测包名） | 20 步 · 1 个界面 | 发现 2 个（BUG-001、BUG-002），累计命中 8 次 |
| 应用无响应（ANR） | logcat system 缓冲 · ANR in <包名>（排除窗口焦点超时 / skipping ANR） | 20 步 · 1 个界面 | 未发现 |
| 系统权限弹窗拦截 | 控件树 · permissioncontroller 的「允许」按钮 → 自动点击 | 启动后 + 每步操作前 | 未出现 |
| 系统崩溃提示弹窗 | 控件树 · Close app / App info → 点「关闭应用」（不点「应用信息」） | 每步操作前 | 自动关闭 1 次 |
| 异常退出后的恢复 | 前台包名检测 → 自动重新拉起应用并等界面就绪 | 每步操作前 | 重新拉起 9 次 |
| 界面探索覆盖 | dump_hierarchy 可点击控件（剔除系统导航栏）· 加权随机点击 / 上滑 / 返回 | 点击 18 次 · 上滑 1 次 · 返回 0 次 · 扫描可点控件 59 个 | 20 步 · 1 个界面 |

## 三、探索覆盖

| 界面 | 动作数 |
|---|---|
| `com.webtest.crashlab.MainActivity` | 13 |

<details><summary>动作记录（共 21 条）</summary>

| 步 | 动作 | 界面 |
|---|---|---|
| 1 | 点击「触发空指针」 | `com.webtest.crashlab.MainActivity` |
| 2 | 点击「正常操作」 | `com.webtest.crashlab.MainActivity` |
| 3 | 点击「触发空指针」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 4 | 关闭系统崩溃提示弹窗 | `` |
| 4 | （关闭系统崩溃提示弹窗） | `com.webtest.crashlab.MainActivity` |
| 5 | 点击「触发数组越界」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 6 | 点击「正常操作」 | `com.webtest.crashlab.MainActivity` |
| 7 | 点击「触发数组越界」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 8 | 点击「触发数组越界」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 9 | 点击「正常操作」 | `com.webtest.crashlab.MainActivity` |
| 10 | 上滑（滚动列表） | `com.webtest.crashlab.MainActivity` |
| 11 | 点击「已点击 #1798730439」 | `com.webtest.crashlab.MainActivity` |
| 12 | 点击「触发空指针」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 13 | 点击「正常操作」 | `com.webtest.crashlab.MainActivity` |
| 14 | 点击「已点击 #1798730452」 | `com.webtest.crashlab.MainActivity` |
| 15 | 点击「已点击 #1798730454」 | `com.webtest.crashlab.MainActivity` |
| 16 | 点击「已点击 #1798730456」 | `com.webtest.crashlab.MainActivity` |
| 17 | 点击「触发数组越界」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 18 | 点击「触发数组越界」 | `com.android.launcher3.uioverrides.QuickstepLauncher` |
| 19 | 点击「正常操作」 | `com.webtest.crashlab.MainActivity` |
| 20 | 点击「已点击 #1798730473」 | `com.webtest.crashlab.MainActivity` |

</details>

## 四、Bug 汇总

| 编号 | 标题 | 类型 | 严重性 | 触发次数 | 状态 |
|---|---|---|---|---|---|
| BUG-001 | 点击「触发空指针」时对 null 字符串调用 length() 导致崩溃 | 应用崩溃 | 高 | 3 | 已分析 |
| BUG-002 | 点击「触发数组越界」写入下标 10 导致崩溃 | 应用崩溃 | 高 | 5 | 已分析 |

## 五、Bug 详情

### BUG-001 · 点击「触发空指针」时对 null 字符串调用 length() 导致崩溃

- **类型**：应用崩溃（`crash`）
- **严重性**：高
- **签名**：`fe01a0f4f6`
- **出错界面**：com.webtest.crashlab / .MainActivity
- **首次触发**：第 2 步；累计触发 3 次
- **截图**：![BUG-001](screenshots/BUG-001.png)

**错误信息**

```
FATAL EXCEPTION: main | java.lang.NullPointerException: Attempt to invoke virtual method 'int java.lang.String.length()' on a null object reference
```

**堆栈**

```
E AndroidRuntime: FATAL EXCEPTION: main
12-31 23:19:53.145 29327 29327 E AndroidRuntime: Process: com.webtest.crashlab, PID: 29327
12-31 23:19:53.145 29327 29327 E AndroidRuntime: java.lang.NullPointerException: Attempt to invoke virtual method 'int java.lang.String.length()' on a null object reference
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at com.webtest.crashlab.MainActivity$2.onClick(MainActivity.java:45)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.view.View.performClick(View.java:7506)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.view.View.performClickInternal(View.java:7483)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.view.View.-$$Nest$mperformClickInternal(Unknown Source:0)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.view.View$PerformClick.run(View.java:29334)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.os.Looper.loop(Looper.java:288)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at android.app.ActivityThread.main(ActivityThread.java:7872)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at java.lang.reflect.Method.invoke(Native Method)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at com.android.internal.os.RuntimeInit$MethodAndArgsCaller.run(RuntimeInit.java:548)
12-31 23:19:53.145 29327 29327 E AndroidRuntime: 	at com.android.internal.os.ZygoteInit.main(ZygoteInit.java:936)
12-31 23:19:53.199   607 29401 I DropBoxManagerService: add tag=data_app_crash isTagEnabled=true flags=0x2
12-31 23:19:53.228   607  5491 W ActivityTaskManager:   Force finishing activity com.webtest.crashlab/.MainActivity
12-31 23:19:53.307   607   628 W Looper  : Slow dispatch took 100ms android.fg h=com.android.server.DropBoxManagerService$DropBoxManagerBroadcastHandler c=null m=1
12-31 23:19:53.341   607  5491 D CompatibilityChangeReporter: Compat change id reported: 174042980; UID 10129; state: DISABLED
12-31 23:19:53.342   607  5491 D CompatibilityChangeReporter: Compat change id reported: 181136395; UID 10129; state: DISABLED
12-31 23:19:53.346   607  5491 D CompatibilityChangeReporter: Compat change id reported: 174042936; UID 10129; state: DISABLED
12-31 23:19:53.347   607  5491 D CompatibilityChangeReporter: Compat change id reported: 184838306; UID 10129; state: DISABLED
12-31 23:19:53.348   607  5491 D CompatibilityChangeReporter: Compat change id reported: 185004937; UID 10129; state: DISABLED
12-31 23:19:53.355   607   624 I WindowManager: WIN DEATH: Window{6f82142 u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity}
12-31 23:19:53.374   607   631 V WindowManager: Unknown focus tokens, dropping reportFocusChanged
12-31 23:19:53.375   607  6093 I ActivityManager: Process com.webtest.crashlab (pid 29327) has died: fg  TOP 
12-31 23:19:53.556   607  6093 D ActivityManager: sync unfroze 2058 com.android.providers.calendar
12-31 23:19:53.569   607  6093 D ActivityManager: sync unfroze 22310 com.android.externalstorage
12-31 23:19:53.572   607  6093 D ActivityManager: sync unfroze 22359 android.process.media
12-31 23:19:53.582   607  6093 D ActivityManager: sync unfroze 2139 com.android.messaging
12-31 23:19:53.631   607   632 W WindowManager: Failed to deliver inset state change to w=Window{6f82142 u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity EXITING}
12-31 23:19:53.631   607   632 W WindowManager: android.os.DeadObjectException
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.BinderProxy.transactNative(Native Method)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.BinderProxy.transact(BinderProxy.java:584)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.view.IWindow$Stub$Proxy.insetsControlChanged(IWindow.java:473)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.WindowState.notifyInsetsControlChanged(WindowState.java:3995)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController.lambda$notifyPendingInsetsControlChanged$4(InsetsStateController.java:351)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController.$r8$lambda$An2IoiA3BeA5IWc6QwBOjKArM80(Unknown Source:0)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController$$ExternalSyntheticLambda3.run(Unknown Source:2)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.executeAfterPrepareSurfacesRunnables(WindowAnimator.java:345)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.animate(WindowAnimator.java:226)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.lambda$new$1(WindowAnimator.java:106)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.$r8$lambda$fo2Nk5bb9hY3lvmHsTnTEwtZMbI(Unknown Source:0)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator$$ExternalSyntheticLambda1.doFrame(Unknown Source:2)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.view.Choreographer$CallbackRecord.run(Choreographer.java:1229)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.view.Choreographer$CallbackRecord.run(Choreographer.java:1239)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.view.Choreographer.doCallbacks(Choreographer.java:899)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.view.Choreographer.doFrame(Choreographer.java:827)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.view.Choreographer$FrameDisplayEventReceiver.run(Choreographer.java:1214)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.Looper.loop(Looper.java:288)
12-31 23:19:53.631   607   632 W WindowManager: 	at android.os.HandlerThread.run(HandlerThread.java:67)
12-31 23:19:53.631   607   632 W WindowManager: 	at com.android.server.ServiceThread.run(ServiceThread.java:44)
12-31 23:19:53.638   607  6093 D ActivityManager: sync unfroze 18931 com.app.damnvulnerablebank
12-31 23:19:53.689   607   632 W WindowManager: Exception thrown during dispatchAppVisibility Window{6f82142 u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity EXITING}
12-31 23:19:53.689   607   632 W WindowManager: android.os.DeadObjectException
12-31 23:19:53.689   607   632 W WindowManager: 	at android.os.BinderProxy.transactNative(Native Method)
12-31 23:19:53.689   607   632 W WindowManager: 	at android.os.BinderProxy.transact(BinderProxy.java:584)
12-31 23:19:53.689   607   632 W WindowManager: 	at android.view.IWindow$Stub$Proxy.dispatchAppVisibility(IWindow.java:536)
12-31 23:19:53.689   607   632 W WindowManager: 	at com.android.server.wm.WindowState.sendAppVisibilityToClients(WindowState.java:3469)
12-31 23:19:53.689   607   632 W WindowManager: 	at com.android.server.wm.WindowContainer.sendAppVisibilityToClients(WindowContainer.java:1225)
12-31 23:19:53.689   607   632 W WindowManager: 	at com.android.server.wm.WindowToken.setClientVisible(WindowToken.java:392)
12-31 23:19:53.689   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.setClientVisible(ActivityRecord.java:6714)
12-31 23:19:53.689   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.onAnimationFinished(ActivityRecord.java:7526)
12-31 23:19:53.689   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.post
```

**复现步骤（出错前探索引擎的操作序列）**

1. 点击「触发空指针」

**LLM 根因分析**

- 结论：点击「触发空指针」时对 null 字符串调用 length() 导致崩溃
- 分类：空指针（NullPointerException）；置信度：high
- 根因：堆栈顶帧在 com.webtest.crashlab.MainActivity$2.onClick(MainActivity.java:45)：点击「触发空指针」后，s 被赋值为 null，紧接着调用 s.length() 触发 NullPointerException，未被捕获导致进程 FATAL EXCEPTION 退出。
- 触发条件：在主界面点击「触发空指针」按钮。
- 修复建议：对可能为空的字符串先判空（s != null 再调用 length()），或在进入 onClick 时做参数校验；重要回调内加统一异常兜底，避免直接崩溃。
- 最小复现步骤：
  1. 安装并启动 CrashLab（com.webtest.crashlab）
  2. 在主界面点击「触发空指针」按钮
  3. 应用立即崩溃退出，logcat 输出 FATAL EXCEPTION: main 与 NullPointerException 栈

### BUG-002 · 点击「触发数组越界」写入下标 10 导致崩溃

- **类型**：应用崩溃（`crash`）
- **严重性**：高
- **签名**：`09b6034595`
- **出错界面**：com.webtest.crashlab / .MainActivity
- **首次触发**：第 6 步；累计触发 5 次
- **截图**：![BUG-002](screenshots/BUG-002.png)

**错误信息**

```
FATAL EXCEPTION: main | java.lang.ArrayIndexOutOfBoundsException: length=3; index=10
```

**堆栈**

```
E AndroidRuntime: FATAL EXCEPTION: main
12-31 23:20:18.848 29667 29667 E AndroidRuntime: Process: com.webtest.crashlab, PID: 29667
12-31 23:20:18.848 29667 29667 E AndroidRuntime: java.lang.ArrayIndexOutOfBoundsException: length=3; index=10
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at com.webtest.crashlab.MainActivity$3.onClick(MainActivity.java:55)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.view.View.performClick(View.java:7506)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.view.View.performClickInternal(View.java:7483)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.view.View.-$$Nest$mperformClickInternal(Unknown Source:0)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.view.View$PerformClick.run(View.java:29334)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.os.Looper.loop(Looper.java:288)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at android.app.ActivityThread.main(ActivityThread.java:7872)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at java.lang.reflect.Method.invoke(Native Method)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at com.android.internal.os.RuntimeInit$MethodAndArgsCaller.run(RuntimeInit.java:548)
12-31 23:20:18.848 29667 29667 E AndroidRuntime: 	at com.android.internal.os.ZygoteInit.main(ZygoteInit.java:936)
12-31 23:20:18.878   607 29736 I DropBoxManagerService: add tag=data_app_crash isTagEnabled=true flags=0x2
12-31 23:20:18.879   607   624 W ActivityTaskManager:   Force finishing activity com.webtest.crashlab/.MainActivity
12-31 23:20:18.981   607   623 I ActivityManager: Process com.webtest.crashlab (pid 29667) has died: fg  TOP 
12-31 23:20:18.982   607  6093 I WindowManager: WIN DEATH: Window{ba83772 u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity}
12-31 23:20:19.096   607   632 W WindowManager: Failed to deliver inset state change to w=Window{ba83772 u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity EXITING}
12-31 23:20:19.096   607   632 W WindowManager: android.os.DeadObjectException
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.BinderProxy.transactNative(Native Method)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.BinderProxy.transact(BinderProxy.java:584)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.view.IWindow$Stub$Proxy.insetsControlChanged(IWindow.java:473)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.WindowState.notifyInsetsControlChanged(WindowState.java:3995)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController.lambda$notifyPendingInsetsControlChanged$4(InsetsStateController.java:351)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController.$r8$lambda$An2IoiA3BeA5IWc6QwBOjKArM80(Unknown Source:0)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController$$ExternalSyntheticLambda3.run(Unknown Source:2)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.executeAfterPrepareSurfacesRunnables(WindowAnimator.java:345)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.animate(WindowAnimator.java:226)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.lambda$new$1(WindowAnimator.java:106)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.$r8$lambda$fo2Nk5bb9hY3lvmHsTnTEwtZMbI(Unknown Source:0)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator$$ExternalSyntheticLambda1.doFrame(Unknown Source:2)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.view.Choreographer$CallbackRecord.run(Choreographer.java:1229)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.view.Choreographer$CallbackRecord.run(Choreographer.java:1239)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.view.Choreographer.doCallbacks(Choreographer.java:899)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.view.Choreographer.doFrame(Choreographer.java:827)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.view.Choreographer$FrameDisplayEventReceiver.run(Choreographer.java:1214)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.Looper.loop(Looper.java:288)
12-31 23:20:19.096   607   632 W WindowManager: 	at android.os.HandlerThread.run(HandlerThread.java:67)
12-31 23:20:19.096   607   632 W WindowManager: 	at com.android.server.ServiceThread.run(ServiceThread.java:44)
12-31 23:20:19.110   607   631 V WindowManager: Unknown focus tokens, dropping reportFocusChanged
12-31 23:20:19.249   607   632 W WindowManager: Exception thrown during dispatchAppVisibility Window{ba83772 u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity EXITING}
12-31 23:20:19.249   607   632 W WindowManager: android.os.DeadObjectException
12-31 23:20:19.249   607   632 W WindowManager: 	at android.os.BinderProxy.transactNative(Native Method)
12-31 23:20:19.249   607   632 W WindowManager: 	at android.os.BinderProxy.transact(BinderProxy.java:584)
12-31 23:20:19.249   607   632 W WindowManager: 	at android.view.IWindow$Stub$Proxy.dispatchAppVisibility(IWindow.java:536)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.WindowState.sendAppVisibilityToClients(WindowState.java:3469)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.WindowContainer.sendAppVisibilityToClients(WindowContainer.java:1225)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.WindowToken.setClientVisible(WindowToken.java:392)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.setClientVisible(ActivityRecord.java:6714)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.onAnimationFinished(ActivityRecord.java:7526)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.postApplyAnimation(ActivityRecord.java:5405)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.commitVisibility(ActivityRecord.java:5364)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.commitVisibility(ActivityRecord.java:5368)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.AppTransitionController.handleClosingApps(AppTransitionController.java:1144)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.AppTransitionController.handleAppTransitionReady(AppTransitionController.java:292)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.RootWindowContainer.checkAppTransitionReady(RootWindowContainer.java:970)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.RootWindowContainer.performSurfacePlacementNoTrace(RootWindowContainer.java:834)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.RootWindowContainer.performSurfacePlacement(RootWindowContainer.java:777)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.WindowSurfacePlacer.performSurfacePlacementLoop(WindowSurfacePlacer.java:177)
12-31 23:20:19.249   607   632 W WindowManager: 	at com.android.server.wm.WindowSurfacePlacer.performSurfacePlacement(W
```

**复现步骤（出错前探索引擎的操作序列）**

1. 点击「触发数组越界」

**LLM 根因分析**

- 结论：点击「触发数组越界」写入下标 10 导致崩溃
- 分类：数组越界（ArrayIndexOutOfBoundsException）；置信度：high
- 根因：堆栈顶帧在 com.webtest.crashlab.MainActivity$3.onClick(MainActivity.java:55)：创建长度为 3 的 int 数组后执行 a[10] = 1，下标 10 超出数组长度 3，抛 ArrayIndexOutOfBoundsException: length=3; index=10，进程崩溃。
- 触发条件：在主界面点击「触发数组越界」按钮。
- 修复建议：写入前校验下标（0 <= i < a.length）或使用 ArrayList 等带边界检查的集合；为数组操作补充单元测试覆盖边界值。
- 最小复现步骤：
  1. 安装并启动 CrashLab（com.webtest.crashlab）
  2. 在主界面点击「触发数组越界」按钮
  3. 应用立即崩溃退出，logcat 输出 FATAL EXCEPTION: main 与 ArrayIndexOutOfBoundsException 栈
