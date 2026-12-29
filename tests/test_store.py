"""Local JSON store: settings, theme preference, history and account."""

from __future__ import annotations

from pathlib import Path

from dis_app import paths
from dis_app.store import Store


def test_first_run_defaults(isolated_appdata):
    store = Store()
    assert store.get_theme_mode() == "dark"
    assert store.legacy_import_done() is False
    assert store.history == []
    assert store.account_email() == ""
    assert store.has_session() is False  # no cookies.txt yet
    assert store.get_output_dir() == str(paths.default_output_dir())


def test_theme_mode_persists(isolated_appdata):
    Store().set_theme_mode("light")
    assert Store().get_theme_mode() == "light"
    Store().set_theme_mode("dark")
    assert Store().get_theme_mode() == "dark"
    # Anything that is not "light" is stored as the dark default.
    Store().set_theme_mode("neon")
    assert Store().get_theme_mode() == "dark"


def test_corrupt_settings_recover(isolated_appdata):
    paths.settings_path().write_text('{"theme_mode": "neon", "accent": "bad"}', encoding="utf-8")
    store = Store()
    assert store.get_theme_mode() == "dark"
    assert store.get_accent() == 0

    paths.settings_path().write_text("{not json", encoding="utf-8")
    store = Store()
    assert store.get_theme_mode() == "dark"


def test_output_dir_roundtrip(isolated_appdata, tmp_path):
    target = tmp_path / "renders"
    store = Store()
    store.set_output_dir(str(target))
    assert Store().get_output_dir() == str(target)

    # A blank value falls back to the default folder on read.
    store.set_output_dir("   ")
    assert Store().get_output_dir() == str(paths.default_output_dir())


def test_legacy_import_flag(isolated_appdata):
    store = Store()
    store.mark_legacy_import_done()
    assert Store().legacy_import_done() is True


def test_history_add_remove_clear_and_persist(isolated_appdata):
    store = Store()
    first = store.add_history({"title": "Demo clip", "kind": "video", "file_path": "clip.mp4"})
    assert first["uid"]
    assert first["timestamp"] > 0
    assert Store().history == [first]

    second = store.add_history({"title": "Second clip", "kind": "audio", "file_path": "song.mp3"})
    assert [h["uid"] for h in Store().history] == [second["uid"], first["uid"]]
    assert Path(paths.history_path()).exists()

    store.remove_history(first["uid"])
    assert [h["uid"] for h in Store().history] == [second["uid"]]
    store.clear_history()
    assert Store().history == []


def test_history_ignores_bad_file_entries(isolated_appdata):
    paths.history_path().write_text('{"not": "a list"}', encoding="utf-8")
    assert Store().history == []


def test_account_and_sign_out(isolated_appdata):
    store = Store()
    paths.cookies_path().write_text("# Netscape HTTP Cookie File\n" + "x" * 32, encoding="utf-8")
    store.set_account("demo@example.com", "file")
    assert store.has_session() is True
    assert store.account_email() == "demo@example.com"

    store.clear_account()
    assert store.account_email() == ""
    assert not paths.account_path().exists()
    assert store.has_session() is True  # cookies file still there, only account card cleared

    paths.cookies_path().unlink()
    assert store.has_session() is False
