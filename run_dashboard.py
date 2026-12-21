"""One-command launcher for the AI Shorts Automation Web Dashboard."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


def _ensure_project_venv() -> None:
    if sys.prefix != sys.base_prefix or os.environ.get("AIVIDEO_VENV_REEXEC") == "1":
        return
    base_dir = Path(__file__).resolve().parent
    venv_python = base_dir / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if venv_python.is_file():
        env = os.environ.copy()
        env["AIVIDEO_VENV_REEXEC"] = "1"
        res = subprocess.run([str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]], env=env)
        sys.exit(res.returncode)


_ensure_project_venv()

import uvicorn  # noqa: E402


def _port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex((host, port)) == 0


def _stop_existing_dashboard(port: int) -> None:
    """Stop any previous run_dashboard.py / listener on the target port."""
    if os.name == "nt":
        ps_cmd = (
            f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | "
            f"ForEach-Object {{ Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }}"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=False)
        time.sleep(1.0)


if __name__ == "__main__":
    host = "127.0.0.1"
    port = int(os.environ.get("PORT", "8000"))
    url = f"http://{host}:{port}"
    force_restart = "--restart" in sys.argv[1:]

    print("=" * 60)
    print(f"  AI Shorts Automation Dashboard -> {url}")
    print("=" * 60)

    if _port_in_use(host, port):
        if force_restart:
            print(f"[Info] Stopping existing instance on port {port}...")
            _stop_existing_dashboard(port)
        else:
            print(f"[OK] Dashboard is ALREADY running at {url}!")
            print("     (Use `python run_dashboard.py --restart` to restart it in this terminal.)")
            if os.environ.get("NO_BROWSER") != "1":
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
            sys.exit(0)

    if os.environ.get("NO_BROWSER") != "1":
        try:
            webbrowser.open(url)
        except Exception:
            pass
    uvicorn.run("app.web:app", host=host, port=port, reload=False)
