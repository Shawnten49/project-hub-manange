#!/usr/bin/env python3
"""Entrypoint for Local Project Hub."""

from __future__ import annotations

import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

from hub.core.config import Settings
from hub.launcher import (
    build_parser,
    dashboard_url,
    open_browser_when_ready,
    probe_existing_hub,
)
from hub.main import create_app
from hub.services.process_manager import is_port_listening


BASE_DIR = Path(__file__).resolve().parent


def main() -> int:
    args = build_parser().parse_args()

    url = dashboard_url(args.host, args.port)

    if is_port_listening(args.port):
        if probe_existing_hub(url):
            print(f"Local Project Hub 已在运行：{url}")
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        print(
            f"端口 {args.port} 已被其他服务占用，请使用 --port 指定其他端口。",
            file=sys.stderr,
        )
        return 1

    settings = Settings.create(
        base_dir=BASE_DIR,
        host=args.host,
        port=args.port,
        db_path=args.db,
        log_dir=args.logs_dir,
    )
    application = create_app(settings)

    print("=" * 64)
    print("  Local Project Hub / 本地 Web 项目统一管理控制台")
    print(f"  控制台地址：{url}")
    print("  按 Ctrl+C 停止控制台（项目进程会保持运行）")
    print("=" * 64)

    if not args.no_browser:
        threading.Thread(
            target=open_browser_when_ready,
            args=(url,),
            daemon=True,
        ).start()

    try:
        uvicorn.run(
            application,
            host=args.host,
            port=args.port,
            log_level="info",
            access_log=False,
        )
    except KeyboardInterrupt:
        print("\n控制台已停止。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
