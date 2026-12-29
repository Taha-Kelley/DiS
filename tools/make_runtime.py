"""Stage the local runtime (Node.js + FFmpeg) that ships inside the DiS build.

Usage:
    python tools/make_runtime.py

The script looks for Node.js and FFmpeg/FFprobe on this machine and copies
them into DiS/runtime/ so PyInstaller can bundle them. Nothing is downloaded.

Lookup order:
  * Node.js:  PATH, the standard Program Files Node.js folders,
              %LOCALAPPDATA%\\Programs\\nodejs
  * FFmpeg:   PATH, FFMPEG_DIR / FFMPEG_PATH environment variables,
              and the ffmpeg\\bin folder on the system drive and under Program Files
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"


def find_node() -> Path:
    cands = []
    w = shutil.which("node")
    if w:
        cands.append(Path(w))
    for env in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(env)
        if base:
            cands.append(Path(base) / "nodejs" / "node.exe")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        cands.append(Path(local) / "Programs" / "nodejs" / "node.exe")
    for c in cands:
        if c.exists() and c.is_file():
            return c
    raise SystemExit("Node.js was not found on this PC.")


def find_ffmpeg_bin() -> Path:
    cands = []
    w = shutil.which("ffmpeg")
    if w:
        cands.append(Path(w).parent)
    for env in ("FFMPEG_DIR", "FFMPEG_PATH"):
        v = os.environ.get(env)
        if v:
            cands.append(Path(v))
    system_drive = os.environ.get("SystemDrive") or ""
    if system_drive:
        cands.append(Path(system_drive + os.sep) / "ffmpeg" / "bin")
    for env in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(env)
        if base:
            cands.append(Path(base) / "ffmpeg" / "bin")
    for d in cands:
        ff = d / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if ff.exists() and ff.is_file():
            return d
    raise SystemExit("FFmpeg was not found on this PC.")


def main() -> int:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    node_src = find_node()
    node_dst = RUNTIME / "node.exe"
    if not node_dst.exists() or node_dst.stat().st_size != node_src.stat().st_size:
        shutil.copy2(node_src, node_dst)
    print(f"node    <- {node_src} ({node_dst.stat().st_size / 1e6:.1f} MB)")

    ff_dir = find_ffmpeg_bin()
    out_dir = RUNTIME / "ffmpeg"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        src = ff_dir / name
        if not src.exists():
            print(f"warning: {name} not found in {ff_dir}")
            continue
        dst = out_dir / name
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dst)
        print(f"{name:11s} <- {src} ({dst.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
