"""
Native Windows Desktop launcher for PocketMaster Tone Studio v2.
Starts the local FastAPI backend on an available port and opens the
SteelSeries-inspired React UI inside a native Windows WebView2 window.
Works identically from source or packaged as PocketMasterToneStudio.exe.
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import uvicorn

from backend.paths import APP_DIR

HOST = "127.0.0.1"
DEFAULT_PORT = 8742


def _pick_port(preferred: int = DEFAULT_PORT) -> int:
    for port in (preferred, *range(8743, 8760)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((HOST, port))
                return port
            except OSError:
                continue
    return preferred


def _start_server(port: int) -> None:
    from backend.server import app

    # Disable uvicorn's tty log formatter in --noconsole PyInstaller .exe
    log_cfg = None if getattr(sys, "frozen", False) else uvicorn.config.LOGGING_CONFIG
    uvicorn.run(app, host=HOST, port=port, log_level="warning", log_config=log_cfg)


def main() -> None:
    os.chdir(str(APP_DIR))

    parser = argparse.ArgumentParser(description="PocketMaster Tone Studio v2")
    parser.add_argument("--headless", action="store_true", help="Run API server without desktop window")
    parser.add_argument("--url", default=None, help="UI URL override (e.g. Vite dev server)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local HTTP server port")
    args = parser.parse_args()

    port = args.port if args.headless else _pick_port(args.port)

    if args.headless:
        _start_server(port)
        return

    server_thread = threading.Thread(target=_start_server, args=(port,), daemon=True)
    server_thread.start()

    # Wait until HTTP server accepts connections (up to 6s)
    deadline = time.monotonic() + 6.0
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((HOST, port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)

    import webview

    url = args.url or f"http://{HOST}:{port}"
    webview.create_window(
        title="PocketMaster Tone Studio",
        url=url,
        width=1420,
        height=900,
        min_size=(1060, 700),
        background_color="#080a0d",
    )
    webview.start()


if __name__ == "__main__":
    main()
