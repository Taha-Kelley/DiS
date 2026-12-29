"""Small JSON-backed local store (settings, history, account)."""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

from . import paths


def _read_json(p: Path, default):
    try:
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


class Store:
    def __init__(self) -> None:
        self.settings = {"output_dir": str(paths.default_output_dir()), "accent": 0,
                         "legacy_import_done": False, "theme_mode": "dark"}
        loaded = _read_json(paths.settings_path(), {})
        if isinstance(loaded, dict):
            self.settings.update({k: v for k, v in loaded.items()
                                  if k in ("output_dir", "accent", "legacy_import_done", "theme_mode")})
        if not str(self.settings.get("output_dir") or "").strip():
            self.settings["output_dir"] = str(paths.default_output_dir())
        try:
            self.settings["accent"] = int(self.settings.get("accent", 0))
        except Exception:
            self.settings["accent"] = 0
        if str(self.settings.get("theme_mode") or "").lower() not in ("dark", "light"):
            self.settings["theme_mode"] = "dark"

        hist = _read_json(paths.history_path(), [])
        self.history = hist if isinstance(hist, list) else []
        self.history = [h for h in self.history if isinstance(h, dict) and h.get("uid")]

        acc = _read_json(paths.account_path(), {})
        self.account = acc if isinstance(acc, dict) else {}

    # ---- settings -----------------------------------------------------
    def save_settings(self) -> None:
        _write_json(paths.settings_path(), self.settings)

    def get_output_dir(self) -> str:
        return str(self.settings.get("output_dir") or paths.default_output_dir())

    def set_output_dir(self, value: str) -> None:
        self.settings["output_dir"] = value
        self.save_settings()

    def get_accent(self) -> int:
        return int(self.settings.get("accent", 0))

    def set_accent(self, idx: int) -> None:
        self.settings["accent"] = int(idx)
        self.save_settings()

    def get_theme_mode(self) -> str:
        return "light" if str(self.settings.get("theme_mode") or "").lower() == "light" else "dark"

    def set_theme_mode(self, mode: str) -> None:
        self.settings["theme_mode"] = "light" if str(mode).lower() == "light" else "dark"
        self.save_settings()

    def legacy_import_done(self) -> bool:
        return bool(self.settings.get("legacy_import_done"))

    def mark_legacy_import_done(self) -> None:
        self.settings["legacy_import_done"] = True
        self.save_settings()

    # ---- history ------------------------------------------------------
    def _save_history(self) -> None:
        _write_json(paths.history_path(), self.history)

    def add_history(self, entry: dict) -> dict:
        entry = dict(entry)
        entry.setdefault("uid", uuid.uuid4().hex[:12])
        entry.setdefault("timestamp", time.time())
        self.history.insert(0, entry)
        self._save_history()
        return entry

    def remove_history(self, uid: str) -> None:
        self.history = [h for h in self.history if h.get("uid") != uid]
        self._save_history()

    def clear_history(self) -> None:
        self.history = []
        self._save_history()

    # ---- account ------------------------------------------------------
    def has_session(self) -> bool:
        return paths.cookies_path().exists() and paths.cookies_path().stat().st_size > 20

    def account_email(self) -> str:
        return str(self.account.get("email") or "").strip()

    def set_account(self, email: str, source: str = "local") -> None:
        self.account = {
            "email": (email or "").strip(),
            "source": source,
            "updated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        _write_json(paths.account_path(), self.account)

    def clear_account(self) -> None:
        self.account = {}
        try:
            paths.account_path().unlink()
        except FileNotFoundError:
            pass
