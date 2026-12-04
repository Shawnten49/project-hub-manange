from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from hub.services.process_manager import is_port_listening


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Local Project Hub - 本地 Web 项目统一管理控制台"
    )
    parser.add_argument(
        "--host",
        default=os.getenv("HUB_HOST", "127.0.0.1"),
        help="监听地址，默认 127.0.0.1",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("HUB_PORT", "9000")),
        help="控制台端口，默认 9000",
    )
    parser.add_argument("--db", default=os.getenv("PROJECT_HUB_DB"))
    parser.add_argument("--logs-dir", default=os.getenv("PROJECT_HUB_LOGS"))
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="启动后不自动打开浏览器",
    )
    return parser


def dashboard_url(host: str, port: int) -> str:
    browser_host = "127.0.0.1" if host in {"0.0.0.0", "::"} else host
    url_host = f"[{browser_host}]" if ":" in browser_host else browser_host
    return f"http://{url_host}:{port}"


def probe_existing_hub(url: str) -> bool:
    try:
        request = urllib.request.Request(
            f"{url}/api/health",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=1.0) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data.get("service") == "local-project-hub"
    except (OSError, ValueError, urllib.error.URLError):
        return False


def open_browser_when_ready(url: str, timeout: float = 20.0) -> None:
    port = urllib.parse.urlparse(url).port or 9000
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_port_listening(port):
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                pass
            return
        time.sleep(0.25)
