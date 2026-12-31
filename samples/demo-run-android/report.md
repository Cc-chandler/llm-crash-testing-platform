# WebTest · Android 应用自动测试报告

## 一、运行概览

- 运行编号：`run-20261231-161340-d6a4`
- 待测目录：`C:\Users\86184\WorkBuddy\2026-09-07-21-12-14\web-testing-platform\code\examples\android-crashlab`
- 测试设备：`emulator-5554`（Android API 33）
- 被测应用：com.webtest.crashlab
- 开始时间：2026-12-31 16:13:40
- 探索步数：20 / 20（随机种子 2026）
- 覆盖界面数：1
- 耗时：88.6 秒
- 发现 Bug：2 个（高 2 / 中 0 / 低 0）

## 二、Bug 汇总

| 编号 | 标题 | 类型 | 严重性 | 触发次数 | 状态 |
|---|---|---|---|---|---|
| BUG-001 | 点击「触发空指针」时对 null 字符串调用 length() 导致崩溃 | 应用崩溃 | 高 | 3 | 已分析 |
| BUG-002 | 点击「触发数组越界」写入下标 10 导致崩溃 | 应用崩溃 | 高 | 5 | 已分析 |

## 三、Bug 详情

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
- **首次触发**：第 5 步；累计触发 5 次
- **截图**：![BUG-002](screenshots/BUG-002.png)

**错误信息**

```
FATAL EXCEPTION: main | java.lang.ArrayIndexOutOfBoundsException: length=3; index=10
```

**堆栈**

```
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
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.WindowState.notifyInsetsControlChanged(WindowState.java:3995)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController.lambda$notifyPendingInsetsControlChanged$4(InsetsStateController.java:351)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController.$r8$lambda$An2IoiA3BeA5IWc6QwBOjKArM80(Unknown Source:0)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.InsetsStateController$$ExternalSyntheticLambda3.run(Unknown Source:2)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.executeAfterPrepareSurfacesRunnables(WindowAnimator.java:345)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.animate(WindowAnimator.java:226)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.lambda$new$1(WindowAnimator.java:106)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator.$r8$lambda$fo2Nk5bb9hY3lvmHsTnTEwtZMbI(Unknown Source:0)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.wm.WindowAnimator$$ExternalSyntheticLambda1.doFrame(Unknown Source:2)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.view.Choreographer$CallbackRecord.run(Choreographer.java:1229)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.view.Choreographer$CallbackRecord.run(Choreographer.java:1239)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.view.Choreographer.doCallbacks(Choreographer.java:899)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.view.Choreographer.doFrame(Choreographer.java:827)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.view.Choreographer$FrameDisplayEventReceiver.run(Choreographer.java:1214)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.Handler.handleCallback(Handler.java:942)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.Handler.dispatchMessage(Handler.java:99)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.Looper.loopOnce(Looper.java:201)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.Looper.loop(Looper.java:288)
12-31 16:14:05.598   607   632 W WindowManager: 	at android.os.HandlerThread.run(HandlerThread.java:67)
12-31 16:14:05.598   607   632 W WindowManager: 	at com.android.server.ServiceThread.run(ServiceThread.java:44)
12-31 16:14:05.682   607   632 W WindowManager: Exception thrown during dispatchAppVisibility Window{6c8859d u0 com.webtest.crashlab/com.webtest.crashlab.MainActivity EXITING}
12-31 16:14:05.682   607   632 W WindowManager: android.os.DeadObjectException
12-31 16:14:05.682   607   632 W WindowManager: 	at android.os.BinderProxy.transactNative(Native Method)
12-31 16:14:05.682   607   632 W WindowManager: 	at android.os.BinderProxy.transact(BinderProxy.java:584)
12-31 16:14:05.682   607   632 W WindowManager: 	at android.view.IWindow$Stub$Proxy.dispatchAppVisibility(IWindow.java:536)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.WindowState.sendAppVisibilityToClients(WindowState.java:3469)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.WindowContainer.sendAppVisibilityToClients(WindowContainer.java:1225)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.WindowToken.setClientVisible(WindowToken.java:392)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.setClientVisible(ActivityRecord.java:6714)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.onAnimationFinished(ActivityRecord.java:7526)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.postApplyAnimation(ActivityRecord.java:5405)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.commitVisibility(ActivityRecord.java:5364)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.ActivityRecord.commitVisibility(ActivityRecord.java:5368)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.AppTransitionController.handleClosingApps(AppTransitionController.java:1144)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.AppTransitionController.handleAppTransitionReady(AppTransitionController.java:292)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.RootWindowContainer.checkAppTransitionReady(RootWindowContainer.java:970)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.RootWindowContainer.performSurfacePlacementNoTrace(RootWindowContainer.java:834)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.RootWindowContainer.performSurfacePlacement(RootWindowContainer.java:777)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.WindowSurfacePlacer.performSurfacePlacementLoop(WindowSurfacePlacer.java:177)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.WindowSurfacePlacer.performSurfacePlacement(WindowSurfacePlacer.java:126)
12-31 16:14:05.682   607   632 W WindowManager: 	at com.android.server.wm.WindowSurfacePlacer.performSurfacePlacement(WindowSurfacePlacer.java:115)
12-31 16:14:05.682   607   6
```

**复现步骤（出错前探索引擎的操作序列）**

1. 点击「正常操作」
2. 点击「触发数组越界」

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
