import argparse
import json
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
APP_ID = "global-news-brief"


def is_news_app(url):
    try:
        with urlopen(f"{url}/api/health", timeout=1) as response:
            return json.load(response).get("app") == APP_ID
    except (OSError, URLError, ValueError, AttributeError):
        return False


def open_page(url, no_open):
    print(f"全球简报：{url}", flush=True)
    if not no_open:
        webbrowser.open(url)


def build_frontend():
    npm = shutil.which("npm.cmd")
    if not npm:
        raise RuntimeError("找不到 npm，请安装 Node.js 并确认 npm 在 PATH 中。")
    lock = (FRONTEND / "package-lock.json").read_bytes()
    stamp = FRONTEND / "node_modules" / ".news-package-lock"
    if not stamp.exists() or stamp.read_bytes() != lock:
        subprocess.run([npm, "ci"], cwd=FRONTEND, check=True)
        stamp.write_bytes(lock)
    subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True)


def run(port, no_open):
    url = f"http://127.0.0.1:{port}"
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            listener.bind(("127.0.0.1", port))
        except OSError:
            if is_news_app(url):
                open_page(url, no_open)
                return
            raise RuntimeError(f"端口 {port} 无法使用。可用 --port 指定其他端口。") from None

        build_frontend()
        from .brief import app, issue_list, latest_headlines

        if not latest_headlines(limit=1):
            print("正在导入首批媒体新闻…", flush=True)
            result = subprocess.run([sys.executable, "-m", "backend.brief", "--media"])
            if result.returncode and not issue_list():
                raise RuntimeError("媒体 RSS 导入失败，请检查网络后重试。")

        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port))
        stopped = threading.Event()

        def wait_for_page():
            deadline = time.monotonic() + 15
            while not stopped.is_set() and time.monotonic() < deadline:
                if is_news_app(url):
                    open_page(url, no_open)
                    return
                stopped.wait(0.2)
            if not stopped.is_set():
                print(f"网页未自动打开，可尝试访问 {url}", flush=True)

        threading.Thread(target=wait_for_page, daemon=True).start()
        try:
            server.run(sockets=[listener])
        finally:
            stopped.set()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="启动全球简报")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port 必须在 1 到 65535 之间。")
    try:
        run(args.port, args.no_open)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
