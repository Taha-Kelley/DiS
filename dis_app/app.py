"""Main window for DiS (shadcn/ui preset b56mLA: nova · neutral · teal)."""

from __future__ import annotations

import os

from PySide6.QtCore import QEvent, QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget,
)

from . import cookies, icons, theme
from .home import HomePage
from .pages import LibraryPage, SettingsPage
from .store import Store
from .widgets import NavRail, TitleBar, Toast

_CRUMBS = {
    "home": "Home",
    "library": "Library",
    "settings": "Settings",
    "about": "About",
    "account": "Settings / Account",
}


class DiSApp(QMainWindow):
    def __init__(self):
        super().__init__()
        theme.ensure_fonts()
        self.setWindowTitle("DiS")
        self.setWindowIcon(icons.app_icon())
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(1040, 700)
        self.resize(1280, 820)
        self._normal_geometry = None

        self.store = Store()
        self._mode = theme.set_mode(self.store.get_theme_mode())
        self._accent = 0 if self._mode == "dark" else 1

        # First-run convenience: adopt the session that already exists on this
        # PC for YouTube (read-only), stored only inside DiS's own folder.
        # Runs at most once so signing out in DiS really stays signed out.
        if not self.store.legacy_import_done():
            if not self.store.has_session():
                try:
                    cookies.import_from_legacy(self.store)
                except Exception:
                    pass
            try:
                self.store.mark_legacy_import_done()
            except Exception:
                pass

        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet("QWidget#root { background: transparent; }")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.nav = NavRail(self)
        self.nav.navigate.connect(self.navigate)
        self.nav.account_clicked.connect(lambda: self.navigate("account"))
        self.nav.set_theme_changed(self.apply_theme)
        outer.addWidget(self.nav)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.titlebar = TitleBar(self)
        right.addWidget(self.titlebar)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget { background: transparent; }")
        right.addWidget(self.stack, 1)
        outer.addLayout(right, 1)

        self.home = HomePage(self)
        self.library = LibraryPage(self)
        self.settings_page = SettingsPage(self)
        self.stack.addWidget(self.home)
        self.stack.addWidget(self.library)
        self.stack.addWidget(self.settings_page)

        self.toast = Toast(self)
        self._current_nav = "home"
        self.apply_theme(self._mode, save=False)
        self.navigate("home")
        self.refresh_session_state()

    # ------------------------------------------------------------------
    # painting: flat shadcn surface with a crisp hairline border
    # ------------------------------------------------------------------
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = theme.tokens()
        w, h = self.width(), self.height()
        rect = QRectF(0, 0, w, h)
        path = QPainterPath()
        radius = 0 if self.isMaximized() else 12
        path.addRoundedRect(rect, radius, radius)
        p.setClipPath(path)
        p.fillRect(rect, theme.qcolor(t["background"]))
        p.setClipping(False)
        if not self.isMaximized():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(theme.qcolor(t["window_border"]), 1.0))
            p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        p.end()

    # ------------------------------------------------------------------
    # theme
    # ------------------------------------------------------------------
    def apply_theme(self, mode: str, save: bool = True) -> None:
        mode = theme.set_mode(mode)
        self._mode = mode
        self._accent = 0 if mode == "dark" else 1
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.build_qss())
        if save:
            self.store.set_theme_mode(mode)
        for w in (self.nav, self.titlebar, self.home, self.library, self.settings_page, self.toast):
            try:
                w.on_theme_changed()
            except Exception:
                pass
        self.update()

    def apply_accent(self, idx: int, save: bool = True) -> None:
        """Legacy alias: index 0 = dark, anything else = light."""
        self.apply_theme("dark" if int(idx) == 0 else "light", save=save)

    def toggle_theme(self) -> None:
        self.apply_theme("light" if theme.is_dark() else "dark", save=True)

    # ------------------------------------------------------------------
    # navigation
    # ------------------------------------------------------------------
    def navigate(self, key: str) -> None:
        if key == "account":
            self.settings_page.show_tab("account")
            self.stack.setCurrentWidget(self.settings_page)
            self._current_nav = "account"
            self.nav.set_active("settings")
            self.titlebar.set_page(_CRUMBS["account"])
            return
        if key == "library":
            self.library.refresh()
            self.stack.setCurrentWidget(self.library)
            self._current_nav = "library"
            active = "library"
        elif key == "settings":
            self.settings_page.show_tab("general")
            self.stack.setCurrentWidget(self.settings_page)
            self._current_nav = "settings"
            active = "settings"
        elif key == "about":
            self.settings_page.show_tab("about")
            self.stack.setCurrentWidget(self.settings_page)
            self._current_nav = "about"
            active = "about"
        else:
            key = "home"
            self.home.refresh_recents()
            self.stack.setCurrentWidget(self.home)
            self._current_nav = "home"
            active = "home"
        self.nav.set_active(active)
        self.titlebar.set_page(_CRUMBS.get(key, "Home"))

    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            if hasattr(self, "titlebar"):
                self.titlebar.set_maximized(self.isMaximized())
            if hasattr(self, "toast"):
                self.toast.reposition()
            self.update()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def closeEvent(self, event):  # noqa: N802
        worker = getattr(self.home, "_worker", None)
        if worker is not None and worker.isRunning():
            ok = self.confirm(
                "Quit while downloading?",
                "A download is still in progress. If you quit now it will be canceled and the unfinished file removed.",
                confirm_text="Quit & cancel",
            )
            if not ok:
                event.ignore()
                return
        self.home.shutdown()
        event.accept()

    # ------------------------------------------------------------------
    # app services used by pages
    # ------------------------------------------------------------------
    def refresh_session_state(self) -> None:
        signed = self.store.has_session()
        email = self.store.account_email() if signed else ""
        self.nav.set_account(email, signed)
        try:
            self.settings_page.refresh_account()
        except Exception:
            pass

    def set_output_dir(self, path: str) -> None:
        self.store.set_output_dir(path)
        self.home.refresh_output_path()
        self.toast.show_message("Download folder updated", "folder")

    def add_history(self, result: dict, option, thumb_path: str | None) -> dict:
        entry = {
            "title": result.get("title") or "Untitled",
            "uploader": result.get("uploader") or "",
            "duration": result.get("duration") or 0,
            "kind": result.get("kind") or "video",
            "quality": getattr(option, "tag", "") if option is not None else result.get("ext", "").upper(),
            "quality_detail": getattr(option, "sub", "") if option is not None else "",
            "file_path": result.get("file_path") or "",
            "size": result.get("size") or 0,
            "ext": result.get("ext") or "",
            "video_id": result.get("id") or "",
            "webpage_url": result.get("webpage_url") or "",
            "thumb_path": thumb_path or "",
        }
        return self.store.add_history(entry)

    def open_file(self, entry: dict) -> None:
        path = entry.get("file_path") or ""
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            self.toast.show_message("That file is no longer on disk", "alert")
            self.library.refresh()
            self.home.refresh_recents()

    def open_folder(self, path: str, create: bool = False) -> None:
        if not path:
            self.toast.show_message("Folder not found", "alert")
            return
        try:
            if create:
                os.makedirs(path, exist_ok=True)
            if os.path.isdir(path):
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            else:
                self.toast.show_message("Folder not found", "alert")
        except Exception:
            self.toast.show_message("Couldn't open that folder", "alert")

    def copy_text(self, text: str, message: str = "Copied") -> None:
        try:
            QApplication.clipboard().setText(text)
            self.toast.show_message(message, "copy")
        except Exception:
            pass

    def confirm(self, title: str, body: str, confirm_text: str = "Confirm") -> bool:
        box = QMessageBox(self)
        box.setWindowTitle("DiS")
        box.setIcon(QMessageBox.Icon.NoIcon)
        box.setText(f"<b style='font-size:14px'>{title}</b>")
        box.setInformativeText(body)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        yes = box.button(QMessageBox.StandardButton.Yes)
        no = box.button(QMessageBox.StandardButton.Cancel)
        if yes is not None:
            yes.setText(confirm_text)
        if no is not None:
            no.setText("Cancel")
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        try:
            box.setWindowModality(Qt.WindowModality.WindowModal)
        except Exception:
            pass
        res = box.exec()
        return res == int(QMessageBox.StandardButton.Yes)
