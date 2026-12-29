"""Local storage locations for DiS. Everything stays on this machine."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import __version__

APP_NAME = "DiS"
APP_VERSION = __version__


def asset_path(*parts: str) -> Path:
    """Bundled read-only assets (fonts, logo) in dev and frozen builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS) / "dis_app" / "assets"
    else:
        base = Path(__file__).resolve().parent / "assets"
    return base.joinpath(*parts)


def app_data_dir() -> Path:
    """Per-user private data folder (%LOCALAPPDATA%/DiS)."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
    if base:
        root = Path(base)
    else:
        root = Path.home() / ".local" / "share"
    p = root / "DiS"
    p.mkdir(parents=True, exist_ok=True)
    return p


def thumbs_dir() -> Path:
    p = app_data_dir() / "thumbs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def cache_dir() -> Path:
    p = app_data_dir() / "cache" / "yt-dlp"
    p.mkdir(parents=True, exist_ok=True)
    return p


def cookies_path() -> Path:
    return app_data_dir() / "cookies.txt"


def settings_path() -> Path:
    return app_data_dir() / "settings.json"


def history_path() -> Path:
    return app_data_dir() / "history.json"


def account_path() -> Path:
    return app_data_dir() / "account.json"


def default_output_dir() -> Path:
    """Default download folder: ~/Downloads/DiS."""
    home = Path.home()
    downloads = home / "Downloads"
    if downloads.exists():
        return downloads / "DiS"
    return home / "DiS Downloads"


def resource_path(name: str) -> Path:
    """Resolve a bundled asset both in development and in a frozen build."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        for cand in (base / "dis_app" / "assets" / name, base / "assets" / name):
            if cand.exists():
                return cand
    return Path(__file__).resolve().parent / "assets" / name
