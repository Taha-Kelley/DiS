"""Shared pytest fixtures for the DiS test-suite.

The UI tests run with Qt's ``offscreen`` platform plugin so they work on
headless CI runners and never touch the real user profile.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture()
def isolated_appdata(tmp_path, monkeypatch):
    """Redirect every DiS data file (settings, history, cookies) to a temp dir."""
    base = tmp_path / "localappdata"
    base.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(base))
    monkeypatch.setenv("XDG_DATA_HOME", str(base))
    return base / "DiS"


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    from dis_app import theme

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    theme.ensure_fonts()
    app.setFont(theme.app_font())
    return app
