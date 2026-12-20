"""Optional macOS floating window. Other platforms use the browser."""
from pathlib import Path
import subprocess
import sys


def run_window(url):
    """Keep the local server alive until the native window closes."""
    if sys.platform != "darwin":
        return False
    tools = Path(__file__).resolve().parents[1]
    helper = tools / "FilmLabWindow"
    if not helper.exists() and (tools / "packaging/mac-panel.m").is_file():
        helper = tools / "build/FilmLabWindow"
    if helper.is_symlink() or not helper.is_file():
        return False
    try:
        return subprocess.run([str(helper), url], check=False).returncode == 0
    except OSError:
        return False
