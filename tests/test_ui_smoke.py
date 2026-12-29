"""Offscreen UI smoke tests: build the real window, switch themes and tabs."""

from __future__ import annotations

import pytest

from PySide6.QtWidgets import QApplication, QPushButton


@pytest.fixture()
def app_window(qapp, isolated_appdata):
    from dis_app.app import DiSApp

    win = DiSApp()
    win.resize(1280, 820)
    win.show()
    qapp.processEvents()
    yield win
    win.close()
    win.deleteLater()
    qapp.processEvents()


def test_window_starts_on_home_in_dark_mode(app_window):
    win = app_window
    assert win.windowTitle() == "DiS"
    assert win._mode == "dark"
    assert win.stack.currentWidget() is win.home
    assert win.home.stack.currentWidget() is win.home.idle_page
    assert set(win.home.app.nav.btns.keys()) == {"home", "library", "settings", "about"}


def test_navigation_switches_pages(app_window):
    win = app_window
    win.navigate("library")
    assert win.stack.currentWidget() is win.library
    win.navigate("settings")
    assert win.stack.currentWidget() is win.settings_page
    win.navigate("about")
    assert win.stack.currentWidget() is win.settings_page
    assert win.settings_page.tabs.current() == "about"
    win.navigate("home")
    assert win.stack.currentWidget() is win.home


def test_theme_toggle_updates_store_and_palette(app_window):
    win = app_window
    win.toggle_theme()
    assert win._mode == "light"
    assert win.store.get_theme_mode() == "light"
    assert win.settings_page is not None
    win.toggle_theme()
    assert win._mode == "dark"
    assert win.store.get_theme_mode() == "dark"


def test_footer_hidden_until_video_is_fetched(app_window):
    win = app_window
    assert win.home.footer.isHidden()


def test_settings_contains_theme_cards(app_window):
    win = app_window
    win.navigate("settings")
    win.settings_page.show_tab("appearance")
    QApplication.processEvents()
    from PySide6.QtWidgets import QLabel

    texts = {lab.text() for lab in win.settings_page.findChildren(QLabel)}
    assert "Dark" in texts and "Light" in texts
    assert win.settings_page.tabs.current() == "appearance"


def test_invalid_url_shows_friendly_error(app_window):
    win = app_window
    win.home.url_edit.setText("not a link at all")
    win.home.start_fetch()
    QApplication.processEvents()
    assert win.home.error_card.isVisible()
    assert win.home._worker is None
    assert win.home._fetch_thread is None
    win.home.url_edit.setText("")
    win.home.hide_error()
