"""录制平台演示视频（video/demo-web.webm）。

前提：平台已在运行（另开终端执行 `python code/run.py`）。
用法：python video/record_demo.py

录制的画面：
  1) 打开平台，滚动查看上一次已完成的分析结果（Bug 卡片 + LLM 根因分析）
  2) 点内置示例 buggy-todo → 开始测试 → 等待完成
  3) 查看新抓到的 Bug 卡片与「生成提示词」弹窗
"""
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = ROOT / "video"
TMP = VIDEO_DIR / "_tmp"
OUT = VIDEO_DIR / "demo-web.webm"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:7860"


def main():
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            record_video_dir=str(TMP),
            record_video_size={"width": 1280, "height": 800},
            locale="zh-CN",
        )
        page = ctx.new_page()
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_timeout(1500)

        # 1) 已有演示结果：往下滚看 Bug 卡片与 LLM 分析
        page.mouse.wheel(0, 620)
        page.wait_for_timeout(1600)
        page.mouse.wheel(0, 950)
        page.wait_for_timeout(1600)
        page.mouse.wheel(0, -4000)
        page.wait_for_timeout(700)

        # 2) 选内置示例并跑一次新的测试
        page.click(".chip[data-path*='buggy-todo']")
        page.wait_for_timeout(500)
        page.fill("#steps", "30")
        page.wait_for_timeout(300)
        page.click("#start")
        page.wait_for_function(
            "document.getElementById('now-action').textContent.includes('当前动作')", timeout=20000)
        page.wait_for_timeout(1800)  # 让观众看一眼进度条在动
        page.wait_for_function(
            "document.getElementById('now-action').textContent.includes('测试完成')", timeout=120000)
        page.wait_for_timeout(900)

        # 3) 看新抓到的 Bug 卡片
        page.mouse.wheel(0, 520)
        page.wait_for_timeout(1400)
        page.mouse.wheel(0, 780)
        page.wait_for_timeout(1600)
        page.mouse.wheel(0, -4000)
        page.wait_for_timeout(700)

        # 4) 点开「生成提示词」弹窗
        btn = page.locator("[data-act='prompt']").first
        if btn.count():
            btn.click()
            page.wait_for_timeout(1600)
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)

        video_path = page.video.path()
        ctx.close()
        browser.close()

    shutil.move(video_path, OUT)
    shutil.rmtree(TMP, ignore_errors=True)
    print("已保存：", OUT, f"{OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
