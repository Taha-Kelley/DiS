"""Library, Settings (General · Appearance · Account · About) for DiS."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from . import __version__, cookies, engine, icons, paths, theme
from .widgets import (
    Avatar, Badge, CoverLabel, ElidedLabel, EmptyState, IconBtn, ProgressBar, Segmented,
    ToggleSwitch, _GradientBadge, button, clear_layout, hline, icon_button, label,
    refresh_button_icons, repolish,
)


def fmt_timestamp(ts: float) -> str:
    try:
        t = time.localtime(float(ts))
    except Exception:
        return ""
    now = time.localtime()
    if (t.tm_year, t.tm_yday) == (now.tm_year, now.tm_yday):
        return "Today"
    y = time.localtime(time.time() - 86400)
    if (t.tm_year, t.tm_yday) == (y.tm_year, y.tm_yday):
        return "Yesterday"
    if t.tm_year == now.tm_year:
        return time.strftime("%b %d", t).replace(" 0", " ")
    return time.strftime("%b %d, %Y", t).replace(" 0", " ")


def fmt_when(ts: float) -> str:
    try:
        ts = float(ts)
    except Exception:
        return ""
    diff = max(0.0, time.time() - ts)
    if diff < 60:
        return "Just now"
    if diff < 3600:
        return f"{int(diff // 60)} min ago"
    if diff < 86400:
        return f"{int(diff // 3600)} h ago"
    return fmt_timestamp(ts)


def _tile(icon_name: str, size: int = 16, color: str | None = None, box: int = 0, obj: str = "infoTile") -> QWidget:
    """Icon, optionally inside a rounded tile frame."""
    col = color or theme.c("muted_fg")
    lbl = QLabel()
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setPixmap(icons.pixmap(icon_name, col, size))
    if not box:
        lbl.setFixedSize(size, size)
        return lbl
    f = QFrame()
    f.setObjectName(obj)
    f.setFixedSize(box, box)
    lay = QHBoxLayout(f)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.addWidget(lbl, 0, Qt.AlignmentFlag.AlignCenter)
    return f


class HistoryCard(QFrame):
    """One row in the library / recent downloads: thumbnail, details, actions."""

    def __init__(self, entry: dict, on_open=None, on_folder=None, on_remove=None, parent: QWidget | None = None):
        super().__init__(parent)
        self.entry = entry or {}
        self._on_open = on_open
        self._on_folder = on_folder
        self._on_remove = on_remove
        self._kind = "audio" if (self.entry.get("kind") == "audio") else "video"
        self.setObjectName("histCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(94)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)

        self.cover = _HistoryCover(136, 72, self._kind)
        thumb = self.entry.get("thumb_path") or ""
        if thumb and os.path.exists(thumb):
            self.cover.set_image(thumb)
        dur = self.entry.get("duration") or 0
        if dur:
            self.cover.set_duration(engine.human_duration(dur))
        lay.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.title_lbl = ElidedLabel(self.entry.get("title") or "Untitled")
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.title_lbl.setToolTip(self.entry.get("title") or "")
        col.addWidget(self.title_lbl)
        col.addSpacing(3)
        up = self.entry.get("uploader") or ""
        self.up_lbl = ElidedLabel(up or "YouTube")
        self.up_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        col.addWidget(self.up_lbl)
        col.addSpacing(6)

        chips = QHBoxLayout()
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(6)
        q = str(self.entry.get("quality") or "").strip() or str(self.entry.get("ext") or "").upper() or "File"
        self.q_badge = Badge(q, "highlight" if self._kind == "audio" else "secondary")
        chips.addWidget(self.q_badge)
        size_txt = engine.human_size(self.entry.get("size") or 0)
        if size_txt:
            self.size_lbl = QLabel(size_txt)
            self.size_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
            chips.addWidget(self.size_lbl)
        when = fmt_when(self.entry.get("timestamp") or 0)
        if when:
            self.when_lbl = QLabel("·  " + when)
            self.when_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
            chips.addWidget(self.when_lbl)
        chips.addStretch(1)
        col.addLayout(chips)
        lay.addLayout(col, 1)

        exists = bool(self.entry.get("file_path") and os.path.exists(self.entry.get("file_path")))
        self.btn_open = icon_button("play", "Open file" if exists else "File is missing — click to refresh", size=32,
                                    icon_size=15)
        self.btn_open.clicked.connect(lambda: self._call(self._on_open))
        self.btn_folder = icon_button("folder-open", "Show in folder", size=32, icon_size=15)
        self.btn_folder.clicked.connect(lambda: self._call(self._on_folder))
        self.btn_remove = icon_button("trash-2", "Remove from library", size=32, icon_size=15)
        self.btn_remove.clicked.connect(lambda: self._call(self._on_remove))
        for b in (self.btn_open, self.btn_folder, self.btn_remove):
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)

    def _call(self, fn) -> None:
        if fn is not None:
            try:
                fn(self.entry)
            except Exception:
                pass

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._call(self._on_open)


class _HistoryCover(CoverLabel):
    """Thumbnail with a duration pill in the bottom-right corner."""

    def __init__(self, w: int, h: int, kind: str = "video"):
        super().__init__(w, h, 9)
        self._duration = ""
        self._kind = kind
        self.set_icon("music" if kind == "audio" else "film")

    def set_duration(self, text: str) -> None:
        self._duration = text or ""
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self._duration:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        f = theme.font(10, 600)
        p.setFont(f)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(self._duration) + 10
        th = 17
        r = QRectF(self.width() - tw - 5, self.height() - th - 5, tw, th)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 185))
        p.drawRoundedRect(r, 5, 5)
        p.setPen(QColor("#FAFAFA"))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self._duration)
        p.end()


# ===========================================================================
# LIBRARY
# ===========================================================================
class LibraryPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cards: list[HistoryCard] = []
        self._query = ""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 10, 28, 0)
        outer.setSpacing(12)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(10)
        hcol = QVBoxLayout()
        hcol.setContentsMargins(0, 0, 0, 0)
        hcol.setSpacing(3)
        t = QLabel("Library")
        t.setObjectName("h1")
        self.sub = QLabel("Your download history on this device. Files stay on disk until you delete them.")
        self.sub.setObjectName("pageSub")
        hcol.addWidget(t)
        hcol.addWidget(self.sub)
        head.addLayout(hcol, 1)

        self.search_wrap = QFrame()
        self.search_wrap.setObjectName("searchWrap")
        self.search_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.search_wrap.setFixedSize(240, 36)
        sl = QHBoxLayout(self.search_wrap)
        sl.setContentsMargins(10, 0, 10, 0)
        sl.setSpacing(6)
        self.search_icon = QLabel()
        self.search_icon.setPixmap(icons.pixmap("search", theme.c("muted_fg"), 15))
        self.search_icon.setFixedSize(15, 15)
        sl.addWidget(self.search_icon)
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("searchEdit")
        self.search_edit.setPlaceholderText("Search library…")
        self.search_edit.textChanged.connect(self._on_search)
        sl.addWidget(self.search_edit, 1)
        head.addWidget(self.search_wrap, 0, Qt.AlignmentFlag.AlignVCenter)

        self.btn_clear = button("Clear all", "destructive", "trash-2", 14, "sm")
        self.btn_clear.setFixedHeight(36)
        self.btn_clear.clicked.connect(self._clear_all)
        head.addWidget(self.btn_clear, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        outer.addWidget(self.scroll, 1)

        self.body = QWidget()
        self.body.setObjectName("plain")
        self.scroll.setWidget(self.body)
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(0, 2, 8, 28)
        self.lay.setSpacing(8)
        self._rebuild()

    def _on_search(self, text: str) -> None:
        self._query = (text or "").strip().lower()
        self._rebuild()

    def _filtered(self) -> list[dict]:
        hist = list(self.app.store.history)
        if not self._query:
            return hist
        q = self._query
        out = []
        for h in hist:
            hay = " ".join(str(h.get(k) or "") for k in ("title", "uploader", "quality", "ext")).lower()
            if q in hay:
                out.append(h)
        return out

    def _rebuild(self) -> None:
        clear_layout(self.lay)
        self.cards = []
        hist = list(self.app.store.history)
        items = self._filtered()
        has_any = bool(hist)
        self.btn_clear.setVisible(has_any)
        self.search_wrap.setVisible(has_any)

        if not has_any:
            self.lay.addWidget(EmptyState(
                "inbox", "Your library is empty",
                "Downloads you finish on Home are listed here with their format, size and date. "
                "Nothing leaves this computer."))
            self.lay.addStretch(1)
            return
        if not items:
            self.lay.addWidget(EmptyState(
                "search-x", "No matching downloads",
                f"Nothing in your library matches “{self._query}”. Try a different title, channel or format."))
            self.lay.addStretch(1)
            return

        # summary line
        total = len(hist)
        on_disk = 0
        total_size = 0
        for h in hist:
            try:
                total_size += int(h.get("size") or 0)
            except Exception:
                pass
            fp = h.get("file_path") or ""
            if fp and os.path.exists(fp):
                on_disk += 1
        self.summary = QLabel(
            f"{total} download{'s' if total != 1 else ''}  ·  {on_disk} still on disk  ·  "
            f"{engine.human_size(total_size)} saved"
            + (f"  ·  showing {len(items)}" if self._query else "")
        )
        self.summary.setObjectName("muted12")
        self.lay.addWidget(self.summary)
        self.lay.addSpacing(2)

        last_group = None
        for h in items:
            group = fmt_timestamp(h.get("timestamp") or time.time()) or "Earlier"
            if group != last_group:
                g = QLabel(group.upper())
                g.setObjectName("groupLabel")
                g.setContentsMargins(2, 10 if last_group else 2, 0, 0)
                self.lay.addWidget(g)
                last_group = group
            card = HistoryCard(
                h,
                on_open=self.app.open_file,
                on_folder=lambda e: self.app.open_folder(os.path.dirname(e.get("file_path") or "")),
                on_remove=self._remove_one,
            )
            self.cards.append(card)
            self.lay.addWidget(card)
        self.lay.addStretch(1)

    def refresh(self) -> None:
        self._rebuild()

    def _remove_one(self, entry: dict) -> None:
        self.app.store.remove_history(entry.get("uid") or "")
        self.refresh()
        self.app.home.refresh_recents()
        try:
            self.app.settings_page._refresh_data_summary()
        except Exception:
            pass
        self.app.toast.show_message("Removed from library", "trash")

    def _clear_all(self) -> None:
        if not self.app.store.history:
            return
        ok = self.app.confirm("Clear your library?",
                              "This removes every entry from the list. Files already downloaded stay on your disk.",
                              "Clear library")
        if not ok:
            return
        self.app.store.clear_history()
        self.refresh()
        self.app.home.refresh_recents()
        try:
            self.app.settings_page._refresh_data_summary()
        except Exception:
            pass
        self.app.toast.show_message("Library cleared", "trash")

    def on_accent_changed(self) -> None:
        self.on_theme_changed()

    def on_theme_changed(self) -> None:
        self.search_icon.setPixmap(icons.pixmap("search", theme.c("muted_fg"), 15))
        self._rebuild()
        refresh_button_icons(self)


# ===========================================================================
# SETTINGS — shared card helper
# ===========================================================================
def _card(title: str = "", desc: str = "") -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName("card")
    f.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(0)
    if title:
        t = QLabel(title)
        t.setObjectName("cardTitle")
        lay.addWidget(t)
    if desc:
        d = QLabel(desc)
        d.setObjectName("cardDesc")
        d.setWordWrap(True)
        if title:
            lay.addSpacing(3)
        lay.addWidget(d)
    if title or desc:
        lay.addSpacing(12)
    return f, lay


def _row(title: str, desc: str, control: QWidget | None = None, spacing: int = 12) -> QWidget:
    w = QWidget()
    w.setObjectName("plain")
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    col = QVBoxLayout()
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("fieldLabel")
    col.addWidget(t)
    if desc:
        d = QLabel(desc)
        d.setObjectName("cardDesc")
        d.setWordWrap(True)
        col.addWidget(d)
    lay.addLayout(col, 1)
    if control is not None:
        lay.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
    return w


def _mono(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("mono")
    l.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    l.setWordWrap(True)
    return l


# ===========================================================================
# SETTINGS PAGE
# ===========================================================================
class SettingsPage(QWidget):
    TAB_META = [
        ("general", "General", "sliders-horizontal"),
        ("appearance", "Appearance", "palette"),
        ("account", "Account", "user-round"),
        ("about", "About", "info"),
    ]

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._tab = "general"
        self._pages: dict[str, QWidget] = {}
        self._account_msg = ""
        self._info_cache: dict | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 10, 28, 0)
        outer.setSpacing(12)

        hcol = QVBoxLayout()
        hcol.setContentsMargins(0, 0, 0, 0)
        hcol.setSpacing(3)
        t = QLabel("Settings")
        t.setObjectName("h1")
        self.sub = QLabel("Manage downloads, appearance and the YouTube session stored on this computer.")
        self.sub.setObjectName("pageSub")
        hcol.addWidget(t)
        hcol.addWidget(self.sub)
        outer.addLayout(hcol)

        trow = QHBoxLayout()
        trow.setContentsMargins(0, 2, 0, 0)
        self.tabs = Segmented(expand=False)
        for key, text, icon_name in self.TAB_META:
            self.tabs.add_item(key, text, icon_name)
        self.tabs.changed.connect(self._on_tab)
        trow.addWidget(self.tabs)
        trow.addStretch(1)
        outer.addLayout(trow)

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self._build_pages()
        self.show_tab("general")

    # ------------------------------------------------------------------
    def _scroll(self, inner: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sa.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        inner.setObjectName("plain")
        sa.setWidget(inner)
        return sa

    def _build_pages(self) -> None:
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            if w is not None:
                w.deleteLater()
        self._pages = {
            "general": self._scroll(self._build_general()),
            "appearance": self._scroll(self._build_appearance()),
            "account": self._scroll(self._build_account()),
            "about": self._scroll(self._build_about()),
        }
        for key, _, _ in self.TAB_META:
            self.stack.addWidget(self._pages[key])

    def _on_tab(self, key: str) -> None:
        self.show_tab(key)

    def show_tab(self, key: str) -> None:
        if key not in self._pages:
            key = "general"
        self._tab = key
        self.tabs.set_current(key, emit=False)
        self.stack.setCurrentWidget(self._pages[key])
        try:
            self.app.titlebar.set_page(
                "Settings / Account" if key == "account" else f"Settings / {key.capitalize()}")
        except Exception:
            pass

    def refresh_account(self) -> None:
        if self._tab == "account" or True:
            # rebuild only the account tab to avoid touching the rest
            old = self._pages.get("account")
            if old is not None:
                idx = self.stack.indexOf(old)
                new_inner = self._build_account()
                new = self._scroll(new_inner)
                self.stack.insertWidget(idx, new)
                self.stack.removeWidget(old)
                old.deleteLater()
                self._pages["account"] = new
                if self._tab == "account":
                    self.stack.setCurrentWidget(new)

    def on_accent_changed(self) -> None:
        self.on_theme_changed()

    def on_theme_changed(self) -> None:
        mf, fg = theme.c("muted_fg"), theme.c("fg")
        for key, _text, icon_name in self.TAB_META:
            b = self.tabs.button(key)
            if b is not None:
                b.setIcon(icons.icon_checked(icon_name, mf, fg, 15, 2.0))
        self._build_pages()
        self.show_tab(self._tab)

    # ------------------------------------------------------------------
    # GENERAL
    # ------------------------------------------------------------------
    def _build_general(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 8, 28)
        lay.setSpacing(14)

        # download folder
        card, cl = _card("Download folder", "Every finished video and audio file is saved here.")
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        wrap = QFrame()
        wrap.setObjectName("inputWrap")
        wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        wrap.setFixedHeight(36)
        wl = QHBoxLayout(wrap)
        wl.setContentsMargins(10, 0, 10, 0)
        wl.setSpacing(7)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("folder", theme.c("muted_fg"), 15))
        ic.setFixedSize(15, 15)
        wl.addWidget(ic)
        self.dir_edit = QLineEdit()
        self.dir_edit.setObjectName("dirEdit")
        self.dir_edit.setText(str(self.app.store.settings.get("output_dir") or ""))
        self.dir_edit.setPlaceholderText("Choose a folder…")
        wl.addWidget(self.dir_edit, 1)
        row.addWidget(wrap, 1)
        self.btn_browse = button("Browse…", "outline", "folder-open", 14)
        self.btn_browse.clicked.connect(self._browse_dir)
        row.addWidget(self.btn_browse)
        self.btn_save_dir = button("Save", "primary", "check", 14)
        self.btn_save_dir.clicked.connect(self._save_dir)
        row.addWidget(self.btn_save_dir)
        self.btn_open_dir = icon_button("external-link", "Open folder", "outlineIcon", 36, 15)
        self.btn_open_dir.clicked.connect(self._open_dir)
        row.addWidget(self.btn_open_dir)
        cl.addLayout(row)
        cl.addSpacing(8)
        self.dir_hint = QLabel("Relative paths are not used — pick an absolute folder. It is created on first download.")
        self.dir_hint.setObjectName("muted12")
        cl.addWidget(self.dir_hint)
        lay.addWidget(card)

        # storage
        card2, c2 = _card("Storage", "History and thumbnails are tiny JSON/JPG files kept in your private DiS data folder.")
        self.summary_lbl = QLabel("")
        self.summary_lbl.setObjectName("muted")
        self.summary_lbl.setWordWrap(True)
        c2.addWidget(self.summary_lbl)
        c2.addSpacing(12)
        self.btn_clear_hist = button("Clear history", "destructive", "trash-2", 14)
        self.btn_clear_hist.clicked.connect(self._clear_history)
        self.btn_clear_cache = button("Clear thumbnail cache", "outline", "image", 14)
        self.btn_clear_cache.clicked.connect(self._clear_cache)
        self.btn_open_data = button("Open data folder", "outline", "folder-open", 14)
        self.btn_open_data.clicked.connect(lambda: self.app.open_folder(str(paths.app_data_dir()), create=True))
        brow = QHBoxLayout()
        brow.setContentsMargins(0, 0, 0, 0)
        brow.setSpacing(8)
        brow.addWidget(self.btn_clear_hist)
        brow.addWidget(self.btn_clear_cache)
        brow.addWidget(self.btn_open_data)
        brow.addStretch(1)
        c2.addLayout(brow)
        c2.addSpacing(12)
        c2.addWidget(_mono(str(paths.app_data_dir())))
        lay.addWidget(card2)

        # local-first note
        card3, c3 = _card("Privacy", "")
        prow = QHBoxLayout()
        prow.setContentsMargins(0, 0, 0, 0)
        prow.setSpacing(10)
        prow.addWidget(_tile("shield-check", 16, theme.c("link"), 34, "successTile"), 0, Qt.AlignmentFlag.AlignTop)
        self.privacy_lbl = QLabel(
            "DiS works fully offline except when it talks to YouTube to fetch video details and download media. "
            "There are no accounts on our side, no ads, no telemetry and no update checks.")
        self.privacy_lbl.setObjectName("cardDesc")
        self.privacy_lbl.setWordWrap(True)
        prow.addWidget(self.privacy_lbl, 1)
        c3.addLayout(prow)
        lay.addWidget(card3)
        lay.addStretch(1)

        self._refresh_data_summary()
        return page

    def _browse_dir(self) -> None:
        start = str(self.app.store.settings.get("output_dir") or "")
        d = QFileDialog.getExistingDirectory(self, "Choose download folder", start)
        if d:
            self.dir_edit.setText(d)

    def _save_dir(self) -> None:
        p = (self.dir_edit.text() or "").strip().strip('"')
        if not p:
            self.app.toast.show_message("Enter a folder path first", "alert")
            return
        try:
            os.makedirs(p, exist_ok=True)
        except Exception:
            self.app.toast.show_message("Couldn't create that folder", "alert")
            return
        self.app.set_output_dir(p)
        self._refresh_data_summary()

    def _open_dir(self) -> None:
        p = (self.dir_edit.text() or "").strip()
        if p:
            self.app.open_folder(p, create=True)

    def _clear_history(self) -> None:
        if not self.app.store.history:
            self.app.toast.show_message("History is already empty", "inbox")
            return
        ok = self.app.confirm("Clear history?",
                              "This removes every library entry. Files already downloaded stay on your disk.",
                              "Clear history")
        if not ok:
            return
        self.app.store.clear_history()
        self.app.library.refresh()
        self.app.home.refresh_recents()
        self._refresh_data_summary()
        self.app.toast.show_message("History cleared", "trash")

    def _clear_cache(self) -> None:
        removed = 0
        tdir = paths.thumbs_dir()
        try:
            for f in tdir.iterdir():
                if f.is_file():
                    try:
                        f.unlink()
                        removed += 1
                    except OSError:
                        pass
        except Exception:
            pass
        self.app.library.refresh()
        self.app.home.refresh_recents()
        self._refresh_data_summary()
        self.app.toast.show_message(f"Cleared {removed} cached thumbnail{'s' if removed != 1 else ''}", "image")

    def _refresh_data_summary(self) -> None:
        if not hasattr(self, "summary_lbl"):
            return
        try:
            hist = list(self.app.store.history)
            n = len(hist)
            on_disk = 0
            total = 0
            for h in hist:
                try:
                    total += int(h.get("size") or 0)
                except Exception:
                    pass
                fp = h.get("file_path") or ""
                if fp and os.path.exists(fp):
                    on_disk += 1
            try:
                n_thumbs = sum(1 for f in paths.thumbs_dir().iterdir() if f.is_file())
            except Exception:
                n_thumbs = 0
            self.summary_lbl.setText(
                f"{n} item{'s' if n != 1 else ''} in your library  ·  {on_disk} file{'s' if on_disk != 1 else ''} "
                f"still on disk ({engine.human_size(total)})  ·  {n_thumbs} cached thumbnail{'s' if n_thumbs != 1 else ''}.")
            if hasattr(self, "btn_clear_hist"):
                self.btn_clear_hist.setEnabled(n > 0)
                self.btn_clear_cache.setEnabled(n_thumbs > 0)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # APPEARANCE
    # ------------------------------------------------------------------
    def _build_appearance(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 8, 28)
        lay.setSpacing(14)
        dark = theme.is_dark()

        card, cl = _card("Theme", "Choose how DiS looks on this device. Both themes use the teal accent from preset b56mLA.")
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        for mode, title, icon_name, desc in (
            ("dark", "Dark", "moon", "Neutral black surfaces with teal highlights. Easy on the eyes at night."),
            ("light", "Light", "sun", "Clean white surfaces with deep teal accents and soft neutral borders."),
        ):
            row.addWidget(self._theme_card(mode, title, icon_name, desc, (mode == "dark") == dark), 1)
        cl.addLayout(row)
        lay.addWidget(card)

        # live preview
        card2, c2 = _card("Live preview", "A quick look at how controls feel in the selected theme.")
        prev = QFrame()
        prev.setObjectName("previewFrame")
        prev.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        pl = QHBoxLayout(prev)
        pl.setContentsMargins(16, 14, 16, 14)
        pl.setSpacing(16)

        mini = QFrame()
        mini.setFixedSize(120, 86)
        mini.setStyleSheet(
            f"background-color: {theme.c('card')}; border: 1px solid {theme.c('border')}; border-radius: 10px;")
        ml = QVBoxLayout(mini)
        ml.setContentsMargins(10, 10, 10, 10)
        ml.setSpacing(6)
        ml.addWidget(_tile("youtube" if False else "play", 15, theme.c("link")), 0, Qt.AlignmentFlag.AlignLeft)
        for bw in (72, 52):
            bar = QFrame()
            bar.setFixedSize(bw, 6)
            bar.setStyleSheet(f"background-color: {theme.c('muted')}; border-radius: 3px; border: none;")
            ml.addWidget(bar, 0, Qt.AlignmentFlag.AlignLeft)
        ml.addStretch(1)
        pl.addWidget(mini, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        t = QLabel("Me at the zoo")
        t.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {theme.c('fg')};")
        col.addWidget(t)
        s = QLabel("Sample download  ·  MP4 1080p  ·  H.264 + AAC")
        s.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        col.addWidget(s)
        col.addSpacing(8)
        brow = QHBoxLayout()
        brow.setContentsMargins(0, 0, 0, 0)
        brow.setSpacing(8)
        b1 = button("Primary action", "primary", "download", 14)
        b1.clicked.connect(lambda: self.app.toast.show_message("Looking sharp  ·  preset b56mLA", "sparkles"))
        b2 = button("Secondary", "secondary", None, 14)
        b3 = button("Outline", "outline", None, 14)
        brow.addWidget(b1)
        brow.addWidget(b2)
        brow.addWidget(b3)
        brow.addStretch(1)
        col.addLayout(brow)
        col.addSpacing(8)
        chrow = QHBoxLayout()
        chrow.setContentsMargins(0, 0, 0, 0)
        chrow.setSpacing(6)
        chrow.addWidget(Badge("4K · 60 fps", "highlight"))
        chrow.addWidget(Badge("MP3 320 kbps", "secondary"))
        chrow.addWidget(Badge("Outline", "outline"))
        chrow.addWidget(Badge("Destructive", "destructive"))
        chrow.addStretch(1)
        col.addLayout(chrow)
        pl.addLayout(col, 1)
        c2.addWidget(prev)
        c2.addSpacing(12)
        prow = QHBoxLayout()
        prow.setContentsMargins(0, 0, 0, 0)
        prow.setSpacing(10)
        prow.addWidget(QLabel("Progress"))
        pbar = ProgressBar(8)
        pbar.set_pct(64)
        pbar.setMinimumWidth(180)
        prow.addWidget(pbar, 1)
        pl_lbl = QLabel("64%")
        pl_lbl.setObjectName("muted12")
        prow.addWidget(pl_lbl)
        c2.addLayout(prow)
        lay.addWidget(card2)

        # preset card
        card3, c3 = _card("Design preset", "DiS is styled with shadcn/ui preset b56mLA.")
        chips = QHBoxLayout()
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(6)
        for txt in ("style · nova", "base · neutral", "theme · teal", "icons · lucide", "font · Inter", "radius · 0.625rem"):
            chips.addWidget(Badge(txt, "outline"))
        chips.addStretch(1)
        c3.addLayout(chips)
        c3.addSpacing(12)
        crow = QHBoxLayout()
        crow.setContentsMargins(0, 0, 0, 0)
        crow.setSpacing(8)
        code_lbl = _mono("--preset b56mLA")
        crow.addWidget(code_lbl)
        crow.addStretch(1)
        btn_copy = button("Copy preset code", "outline", "copy", 14)
        btn_copy.clicked.connect(lambda: self.app.copy_text("b56mLA", "Preset code copied"))
        crow.addWidget(btn_copy)
        c3.addLayout(crow)
        lay.addWidget(card3)
        lay.addStretch(1)
        return page

    def _theme_card(self, mode: str, title: str, icon_name: str, desc: str, selected: bool) -> QFrame:
        f = QFrame()
        f.setObjectName("themeCard")
        f.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        f.setProperty("selected", bool(selected))
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(f)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(0)

        # small painted preview of the palette
        sw = _ThemeSwatch(mode, selected)
        lay.addWidget(sw)
        lay.addSpacing(12)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        top.addWidget(_tile(icon_name, 15, theme.c("highlight") if selected else theme.c("fg"), 28, "infoTile"))
        t = QLabel(title)
        t.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        top.addWidget(t)
        top.addStretch(1)
        if selected:
            chk = QLabel()
            chk.setPixmap(icons.pixmap("check", theme.c("link"), 16, 2.4))
            chk.setFixedSize(16, 16)
            top.addWidget(chk)
        else:
            top.addSpacing(16)
        lay.addLayout(top)
        lay.addSpacing(5)
        d = QLabel(desc)
        d.setWordWrap(True)
        d.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        lay.addWidget(d)

        def _click(ev, m=mode):
            if ev.button() == Qt.MouseButton.LeftButton:
                self.app.apply_theme(m, save=True)
                self.app.toast.show_message(f"{title} theme applied", "sun" if m == "light" else "moon")

        f.mouseReleaseEvent = _click  # type: ignore[method-assign]
        return f

    # ------------------------------------------------------------------
    # ACCOUNT
    # ------------------------------------------------------------------
    def _build_account(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 8, 28)
        lay.setSpacing(14)
        store = self.app.store
        signed = store.has_session()
        email = store.account_email() if signed else ""

        if signed:
            card, cl = _card("", "")
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(14)
            av = Avatar(46, email or "Y")
            row.addWidget(av, 0, Qt.AlignmentFlag.AlignVCenter)
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(4)
            name = QLabel(email or "YouTube session")
            name.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {theme.c('fg')};")
            col.addWidget(name)
            brow = QHBoxLayout()
            brow.setContentsMargins(0, 0, 0, 0)
            brow.setSpacing(6)
            brow.addWidget(Badge("Signed in", "highlight"))
            src = {"local": "Imported from MediaHuman", "file": "cookies.txt file", "legacy": "Imported from MediaHuman"}.get(
                str(store.account.get("source") or "local"), "Local session")
            brow.addWidget(Badge(src, "outline"))
            brow.addWidget(Badge("Stored locally", "secondary"))
            brow.addStretch(1)
            col.addLayout(brow)
            upd = store.account.get("updated") or ""
            meta = QLabel(f"Local session file · {_read_cookie_lines()} cookie records"
                          + (f" · updated {upd.replace('T', ' ')}" if upd else ""))
            meta.setObjectName("muted12")
            col.addWidget(meta)
            row.addLayout(col, 1)
            cl.addLayout(row)
            cl.addSpacing(14)
            cl.addWidget(hline(soft=True))
            cl.addSpacing(12)
            arow = QHBoxLayout()
            arow.setContentsMargins(0, 0, 0, 0)
            arow.setSpacing(8)
            btn_import = button("Replace cookies.txt", "outline", "upload", 14)
            btn_import.clicked.connect(self._pick_cookie_file)
            arow.addWidget(btn_import)
            btn_legacy = button("Re-import from MediaHuman", "ghost", "refresh-cw", 14)
            btn_legacy.clicked.connect(self._import_legacy)
            arow.addWidget(btn_legacy)
            arow.addStretch(1)
            btn_out = button("Sign out", "destructive", "log-out", 14)
            btn_out.clicked.connect(self._sign_out)
            arow.addWidget(btn_out)
            cl.addLayout(arow)
            lay.addWidget(card)

            card2, c2 = _card("How your session is used", "")
            for ic_name, text in (
                ("lock", "Your YouTube cookies are stored only in %LOCALAPPDATA%\\DiS\\cookies.txt on this PC."),
                ("globe", "They are sent only to YouTube when DiS fetches formats or downloads a video."),
                ("shield-check", "They are never uploaded anywhere else — DiS has no servers, telemetry or ads."),
            ):
                r = QHBoxLayout()
                r.setContentsMargins(0, 0, 0, 0)
                r.setSpacing(10)
                r.addWidget(_tile(ic_name, 15, theme.c("link")), 0, Qt.AlignmentFlag.AlignTop)
                l = QLabel(text)
                l.setObjectName("cardDesc")
                l.setWordWrap(True)
                r.addWidget(l, 1)
                c2.addLayout(r)
                c2.addSpacing(8)
            c2.addSpacing(2)
            self.account_msg_lbl = QLabel(self._account_msg)
            self.account_msg_lbl.setObjectName("destructiveText" if self._account_msg else "muted12")
            self.account_msg_lbl.setWordWrap(True)
            self.account_msg_lbl.setVisible(bool(self._account_msg))
            c2.addWidget(self.account_msg_lbl)
            brow2 = QHBoxLayout()
            brow2.setContentsMargins(0, 0, 0, 0)
            btn_open = button("Open data folder", "outline", "folder-open", 14)
            btn_open.clicked.connect(lambda: self.app.open_folder(str(paths.app_data_dir()), create=True))
            brow2.addWidget(btn_open)
            brow2.addStretch(1)
            c2.addSpacing(6)
            c2.addLayout(brow2)
            lay.addWidget(card2)
        else:
            card, cl = _card("", "")
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(14)
            row.addWidget(_tile("user-round", 22, theme.c("muted_fg"), 48, "infoTile"), 0, Qt.AlignmentFlag.AlignTop)
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(4)
            t = QLabel("You're not signed in")
            t.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {theme.c('fg')};")
            col.addWidget(t)
            d = QLabel("Public videos download fine without an account. Sign in to YouTube to unlock higher "
                       "resolutions, age-restricted videos and your own playlists.")
            d.setObjectName("cardDesc")
            d.setWordWrap(True)
            col.addWidget(d)
            col.addSpacing(8)
            arow = QHBoxLayout()
            arow.setContentsMargins(0, 0, 0, 0)
            arow.setSpacing(8)
            btn_import = button("Import cookies.txt", "primary", "upload", 14)
            btn_import.clicked.connect(self._pick_cookie_file)
            arow.addWidget(btn_import)
            btn_legacy = button("Import from MediaHuman", "outline", "refresh-cw", 14)
            btn_legacy.clicked.connect(self._import_legacy)
            arow.addWidget(btn_legacy)
            arow.addStretch(1)
            col.addLayout(arow)
            if self._account_msg:
                self.account_msg_lbl = QLabel(self._account_msg)
                self.account_msg_lbl.setObjectName("destructiveText")
                self.account_msg_lbl.setWordWrap(True)
                self.account_msg_lbl.setContentsMargins(0, 4, 0, 0)
                col.addWidget(self.account_msg_lbl)
            row.addLayout(col, 1)
            cl.addLayout(row)
            lay.addWidget(card)

            card2, c2 = _card("Using a cookies.txt file", "")
            for n, text in (
                ("1", "Install a browser extension such as “Get cookies.txt LOCALLY” (or any exporter that writes Netscape format)."),
                ("2", "Open youtube.com while signed in and export the cookies for youtube.com."),
                ("3", "Click “Import cookies.txt” above and pick the exported file. DiS stores a private copy locally."),
            ):
                r = QHBoxLayout()
                r.setContentsMargins(0, 0, 0, 0)
                r.setSpacing(10)
                num = Badge(n, "secondary")
                r.addWidget(num, 0, Qt.AlignmentFlag.AlignTop)
                l = QLabel(text)
                l.setObjectName("cardDesc")
                l.setWordWrap(True)
                r.addWidget(l, 1)
                c2.addLayout(r)
                c2.addSpacing(8)
            lay.addWidget(card2)

        lay.addStretch(1)
        return page

    def _set_account_msg(self, text: str) -> None:
        self._account_msg = text or ""
        self.refresh_account()

    def _pick_cookie_file(self) -> None:
        start = str(Path.home() / "Downloads")
        path, _ = QFileDialog.getOpenFileName(self, "Choose cookies.txt", start, "Cookies files (*.txt);;All files (*)")
        if not path:
            return
        ok, msg = cookies.import_cookie_file(path, self.app.store)
        if not ok:
            self._set_account_msg(msg if isinstance(msg, str) else "That file could not be imported.")
            self.app.toast.show_message("Couldn't import that file", "alert")
            return
        email = msg if isinstance(msg, str) and "@" in msg else self.app.store.account_email()
        if email:
            self.app.store.set_account(email, "file")
        self._account_msg = ""
        self.app.refresh_session_state()
        self.app.toast.show_message("Signed in  ·  cookies imported", "circle-check")

    def _import_legacy(self) -> None:
        try:
            ok, msg = cookies.import_from_legacy(self.app.store)
        except Exception as exc:  # noqa: BLE001
            ok, msg = False, str(exc)
        self._account_msg = "" if ok else (msg or "No MediaHuman session was found on this PC.")
        self.app.refresh_session_state()
        self.app.toast.show_message("Session imported from MediaHuman" if ok else "No MediaHuman session found",
                                    "circle-check" if ok else "alert")

    def _sign_out(self) -> None:
        ok = self.app.confirm("Sign out of YouTube?",
                              "DiS will delete its local cookies.txt. Public videos keep working; you can sign in "
                              "again at any time with a cookies.txt file.", "Sign out")
        if not ok:
            return
        cookies.sign_out(self.app.store)
        self._account_msg = ""
        self.app.refresh_session_state()
        self.app.toast.show_message("Signed out  ·  local cookies removed", "log-out")

    # ------------------------------------------------------------------
    # ABOUT
    # ------------------------------------------------------------------
    def _env_info(self) -> dict:
        if self._info_cache is None:
            try:
                self._info_cache = engine.environment_info()
            except Exception:
                self._info_cache = {"ytdlp": "", "node": "", "node_path": "", "ffmpeg": "", "ffmpeg_path": ""}
        return self._info_cache

    def _build_about(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 8, 28)
        lay.setSpacing(14)

        # hero
        card, cl = _card("", "")
        hero = QHBoxLayout()
        hero.setContentsMargins(0, 4, 0, 4)
        hero.setSpacing(16)
        logo = QLabel()
        logo.setPixmap(icons.logo_pixmap(60, 2.0))
        logo.setFixedSize(60, 60)
        hero.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        nrow = QHBoxLayout()
        nrow.setContentsMargins(0, 0, 0, 0)
        nrow.setSpacing(8)
        nm = QLabel("DiS")
        nm.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {theme.c('fg')};")
        nrow.addWidget(nm)
        nrow.addWidget(Badge(f"Version {__version__}", "outline"))
        nrow.addWidget(Badge("Free & local", "highlight"))
        nrow.addStretch(1)
        col.addLayout(nrow)
        tag = QLabel(
            "A free, completely local YouTube downloader. No trial, no watermark, no quota, no quality cap — "
            "every video quality YouTube offers plus MP3, M4A and WAV audio.")
        tag.setObjectName("cardDesc")
        tag.setWordWrap(True)
        col.addWidget(tag)
        hero.addLayout(col, 1)
        cl.addLayout(hero)
        lay.addWidget(card)

        # features
        frow = QHBoxLayout()
        frow.setContentsMargins(0, 0, 0, 0)
        frow.setSpacing(12)
        feats = [
            ("sparkles", "Nothing held back", "All features are free: no watermark, no trial clock, no daily quota or quality cap."),
            ("shield-check", "Private by design", "The network is used only to fetch and download from YouTube. No telemetry or ads."),
            ("package", "Bundled runtime", "yt-dlp, Node.js, FFmpeg and FFprobe ship inside the app — nothing else to install."),
            ("layers", "Full quality range", "Up to 4K/8K at 60 fps with merged video + audio, plus lossless WAV and MP3 up to 320 kbps."),
        ]
        for ic_name, t, d in feats:
            c = QFrame()
            c.setObjectName("card")
            c.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            cl2 = QVBoxLayout(c)
            cl2.setContentsMargins(14, 14, 14, 14)
            cl2.setSpacing(0)
            cl2.addWidget(_tile(ic_name, 17, theme.c("link"), 34, "successTile"), 0, Qt.AlignmentFlag.AlignLeft)
            cl2.addSpacing(10)
            tt = QLabel(t)
            tt.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
            cl2.addWidget(tt)
            cl2.addSpacing(3)
            dd = QLabel(d)
            dd.setObjectName("cardDesc")
            dd.setWordWrap(True)
            cl2.addWidget(dd)
            cl2.addStretch(1)
            frow.addWidget(c, 1)
        lay.addLayout(frow)

        # environment
        card2, c2 = _card("Environment", "Versions and the bundled runtime used by the download engine.")
        env = self._env_info()
        app_root = ""
        try:
            app_root = str(Path(sys.executable).resolve().parent).lower() if getattr(sys, "frozen", False) else ""
        except Exception:
            app_root = ""
        for key, title, ver, path in (
            ("yt_dlp", "yt-dlp", env.get("ytdlp") or "—", ""),
            ("node", "Node.js", env.get("node") or "not found", env.get("node_path") or ""),
            ("ffmpeg", "FFmpeg", env.get("ffmpeg") or "not found", env.get("ffmpeg_path") or ""),
            ("py", "Python", sys.version.split()[0], sys.executable or ""),
        ):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            k = QLabel(title)
            k.setObjectName("fieldKey")
            k.setFixedWidth(86)
            row.addWidget(k)
            v = _mono(f"{ver}  ·  {path}" if path else str(ver))
            row.addWidget(v, 1)
            bundled = bool(path and (("_internal" in path.lower() and app_root and path.lower().startswith(app_root))
                                     or ("dist" in path.lower() and "runtime" in path.lower())))
            if bundled:
                row.addWidget(Badge("Bundled", "highlight"))
            c2.addLayout(row)
            c2.addSpacing(8)
        c2.addSpacing(4)
        drow = QHBoxLayout()
        drow.setContentsMargins(0, 0, 0, 0)
        btn_diag = button("Copy diagnostics", "outline", "copy", 14)
        btn_diag.clicked.connect(self._copy_diagnostics)
        drow.addWidget(btn_diag)
        drow.addStretch(1)
        c2.addLayout(drow)
        lay.addWidget(card2)

        # design + credits
        card3, c3 = _card("Design & credits", "")
        chips = QHBoxLayout()
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(6)
        for txt in ("shadcn/ui b56mLA", "nova", "neutral", "teal", "Inter", "Lucide icons"):
            chips.addWidget(Badge(txt, "outline"))
        chips.addStretch(1)
        c3.addLayout(chips)
        c3.addSpacing(10)
        cred = QLabel(
            "Interface inspired by shadcn/ui preset b56mLA (nova · neutral · teal) with Lucide icons and the Inter "
            "typeface. Built on yt-dlp, FFmpeg, Node.js, PySide6/Qt and Python. DiS is an independent project and is "
            "not affiliated with YouTube, Google or MediaHuman.")
        cred.setObjectName("cardDesc")
        cred.setWordWrap(True)
        c3.addWidget(cred)
        lay.addWidget(card3)
        lay.addStretch(1)
        return page

    def _copy_diagnostics(self) -> None:
        env = self._env_info()
        txt = "\n".join([
            f"DiS {__version__}",
            f"theme: {theme.mode()} · preset b56mLA",
            f"frozen: {bool(getattr(sys, 'frozen', False))}",
            f"yt-dlp: {env.get('ytdlp', '')}",
            f"node: {env.get('node', '')} ({env.get('node_path', '')})",
            f"ffmpeg: {env.get('ffmpeg', '')} ({env.get('ffmpeg_path', '')})",
            f"python: {sys.version.split()[0]}",
        ])
        self.app.copy_text(txt, "Diagnostics copied")


def _read_cookie_lines() -> int:
    """Number of cookie records in the local session file (values never exposed)."""
    try:
        raw = paths.cookies_path().read_text(encoding="utf-8", errors="replace")
    except Exception:
        return 0
    n = 0
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#HttpOnly_"):
            s = s[len("#HttpOnly_"):]
        if s.startswith("#"):
            continue
        if "\t" in s:
            n += 1
    return n


class _ThemeSwatch(QWidget):
    """Miniature painting of the dark/light shadcn palette for the theme cards."""

    def __init__(self, mode: str, selected: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self._pal = theme.DARK if mode == "dark" else theme.LIGHT
        self._selected = selected
        self.setFixedHeight(78)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        pal = self._pal
        outer = QRectF(0.5, 0.5, w - 1, h - 1)
        path = QPainterPath()
        path.addRoundedRect(outer, 10, 10)
        p.setClipPath(path)
        p.fillRect(self.rect(), theme.qcolor(pal["background"]))
        # sidebar
        sw = 34
        p.fillRect(QRectF(0, 0, sw, h), theme.qcolor(pal["sidebar"]))
        p.setPen(QPen(theme.qcolor(pal["sidebar_border"]), 1))
        p.drawLine(int(sw), 0, int(sw), h)
        # logo mark
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.qcolor(pal["highlight"]))
        p.drawRoundedRect(QRectF(9, 10, 16, 16), 5, 5)
        # nav lines
        p.setBrush(theme.qcolor(pal["muted_foreground"]))
        for i, (yy, ww) in enumerate(((32, 16), (42, 12), (52, 16), (62, 10))):
            p.setOpacity(0.55 if i else 0.95)
            p.drawRoundedRect(QRectF(9, yy, ww, 4), 2, 2)
        p.setOpacity(1.0)
        # content area
        x0 = sw + 10
        # card
        p.setBrush(theme.qcolor(pal["card"]))
        p.setPen(QPen(theme.qcolor(pal["border"]), 1))
        p.drawRoundedRect(QRectF(x0, 10, w - x0 - 10, 30), 6, 6)
        # card lines
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.qcolor(pal["foreground"]))
        p.setOpacity(0.9)
        p.drawRoundedRect(QRectF(x0 + 8, 17, 46, 5), 2.5, 2.5)
        p.setOpacity(0.45)
        p.setBrush(theme.qcolor(pal["muted_foreground"]))
        p.drawRoundedRect(QRectF(x0 + 8, 27, 70, 4), 2, 2)
        p.setOpacity(1.0)
        # primary pill
        p.setBrush(theme.qcolor(pal["primary"]))
        p.drawRoundedRect(QRectF(x0, 47, 42, 15), 7.5, 7.5)
        # outline pill
        p.setBrush(theme.qcolor(pal["input"] if False else pal["secondary"]))
        p.drawRoundedRect(QRectF(x0 + 48, 47, 34, 15), 7.5, 7.5)
        # teal dot + muted line
        p.setBrush(theme.qcolor(pal["highlight"]))
        p.drawEllipse(QRectF(w - 22, 14, 8, 8))
        p.setOpacity(0.4)
        p.setBrush(theme.qcolor(pal["muted_foreground"]))
        p.drawRoundedRect(QRectF(x0 + 90, 50, max(10, w - x0 - 100), 4), 2, 2)
        p.setOpacity(1.0)
        p.setClipping(False)
        # border
        p.setBrush(Qt.BrushStyle.NoBrush)
        border = pal["highlight"] if self._selected else pal["border"]
        p.setPen(QPen(theme.qcolor(border), 1 if not self._selected else 1.5))
        p.drawRoundedRect(outer, 10, 10)
        p.end()
