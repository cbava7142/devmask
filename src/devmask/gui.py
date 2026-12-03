"""Launch the local DevMask server in a standalone browser window."""

from __future__ import annotations

import argparse
import socket
import subprocess
import time
import urllib.error
import urllib.request
import webbrowser

import uvicorn

from devmask.server import app


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _open_app_window(url: str) -> None:
    candidates = ("google-chrome", "google-chrome-stable", "brave-browser", "chromium", "chromium-browser")
    for browser in candidates:
        try:
            subprocess.Popen(
                [browser, f"--app={url}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return
        except FileNotFoundError:
            continue
    if not webbrowser.open(url):
        raise RuntimeError("No supported browser was found and the default browser could not be opened")


def main() -> None:
    parser = argparse.ArgumentParser(prog="devmask-gui", description="Open DevMask in a standalone browser window.")
    parser.parse_args()
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)

    import threading

    thread = threading.Thread(target=server.run, name="devmask-server", daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=0.5) as response:
                if response.status == 200:
                    break
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.1)
    else:
        server.should_exit = True
        raise RuntimeError("DevMask server did not become ready")

    _open_app_window(url)
    try:
        while thread.is_alive():
            thread.join(timeout=0.5)
    except KeyboardInterrupt:
        server.should_exit = True


if __name__ == "__main__":
    main()
