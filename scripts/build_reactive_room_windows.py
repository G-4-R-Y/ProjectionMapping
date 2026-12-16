"""Manual local Windows build. No GitHub Actions, no cloud pipeline.

Requires a Windows machine with Python 3.12 and PyInstaller.
Output: dist/ReactiveRoom/ReactiveRoom.exe + _appsrc/ source payload.

The packaged app includes the GUI/bootstrapper but downloads optional model and
libraries only after user clicks INSTALL. A Python 3.12 interpreter installed
on the target machine is currently required to create the isolated model venv.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("Build this Windows executable on Windows (local, no CI).")
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller>=6.10,<7"],
                   check=True, cwd=root)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--windowed", "--name", "ReactiveRoom",
        "--distpath", str(root / "dist"),
        "--workpath", str(root / "build"),
        str(root / "src/projection_mapping/reactive_room_desktop.py"),
    ], check=True, cwd=root)
    target = root / "dist" / "ReactiveRoom" / "_appsrc" / "projection_mapping"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(root / "src" / "projection_mapping", target,
                    dirs_exist_ok=True, ignore=shutil.ignore_patterns(
                        "__pycache__", "*.pyc", "*.pyo"))
    print("Built: dist/ReactiveRoom/ReactiveRoom.exe (double-click; no console)")


if __name__ == "__main__":
    main()
