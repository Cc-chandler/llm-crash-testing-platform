"""WebTest 启动入口：python code/run.py

启动 Web 平台（FastAPI + uvicorn），并自动打开浏览器。
"""
import argparse
import threading
import time
import webbrowser

import uvicorn

from webtest.app import app


def main():
    p = argparse.ArgumentParser(description="WebTest 网页应用自动测试平台")
    p.add_argument("--host", default="127.0.0.1", help="监听地址（默认只监听本机）")
    p.add_argument("--port", type=int, default=7860, help="端口（默认 7860）")
    p.add_argument("--no-browser", action="store_true", help="不要自动打开浏览器")
    args = p.parse_args()

    url = f"http://{args.host}:{args.port}/"
    print("=" * 56)
    print("  WebTest · 网页应用自动测试平台")
    print(f"  打开浏览器访问：{url}")
    print("  按 Ctrl+C 停止平台")
    print("=" * 56)
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
