"""录制 Android 模式的演示视频（video/demo-android.webm）。

前提：平台已在运行（python code/run.py --no-browser --port 7860），且 code/runs/ 里留有
一次已完成的 Android 运行（例如把 samples/demo-run-android 复制到 code/runs/<run_id>，
或直接跑一次 code/examples/android-crashlab）。
用法：python video/record_demo_android.py
"""
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = ROOT / "video"
TMP = VIDEO_DIR / "_tmp"
OUT = VIDEO_DIR / "demo-android.webm"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:7860"


def ensure_run():
    """没有历史运行就把归档的演示产物拷回去，页面历史里才点得到。"""
    runs = ROOT / "code" / "runs"
    if runs.is_dir() and any(p.is_dir() for p in runs.iterdir()):
        return
    src = ROOT / "samples" / "demo-run-android"
    dst = runs / "run-20261231-161340-d6a4"
    if src.is_dir():
        runs.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
        print("已从 samples/demo-run-android 恢复演示运行：", dst)


def main():
    ensure_run()
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 900},
            record_video_dir=str(TMP),
            record_video_size={"width": 1280, "height": 900},
            locale="zh-CN",
        )
        page = ctx.new_page()
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_timeout(1600)

        # 1) 打开历史里的 Android 演示运行（设备栏 + 概览 + 两张 Bug 卡片）
        page.click("#history >> text=android-crashlab")
        page.wait_for_selector("#report-section:not([hidden])", timeout=10000)
        page.wait_for_timeout(1800)
        page.mouse.wheel(0, 560)
        page.wait_for_timeout(1800)
        page.mouse.wheel(0, 760)
        page.wait_for_timeout(1800)
        page.mouse.wheel(0, 760)
        page.wait_for_timeout(1800)
        page.mouse.wheel(0, -4000)
        page.wait_for_timeout(800)

        # 2) 看一眼设备栏与示例徽章（android-crashlab）
        page.mouse.wheel(0, 0)
        page.wait_for_timeout(600)
        page.click(".chip[data-path*='android-crashlab']")
        page.wait_for_timeout(1200)

        video_path = page.video.path()
        ctx.close()
        browser.close()

    shutil.move(video_path, OUT)
    shutil.rmtree(TMP, ignore_errors=True)
    print("已保存：", OUT, f"{OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
