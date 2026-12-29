"""Home page: link input, fetch states, video detail and the floating download bar."""

from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRectF, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from . import engine, icons, theme
from .engine import EngineError
from .pages import HistoryCard
from .widgets import (
    Badge, CoverLabel, ElidedLabel, EmptyState, FlowLayout, ProgressBar, QualityRow, Segmented,
    Spinner, _GradientBadge, button, clear_layout, hline, icon_button, label, refresh_button_icons,
    repolish,
)


def human_speed(bps) -> str:
    if not bps:
        return ""
    try:
        v = float(bps)
    except Exception:
        return ""
    if v <= 0:
        return ""
    return f"{engine.human_size(v)}/s"


def _tile_icon(icon_name: str, fg: str | None = None, size: int = 16) -> QLabel:
    l = QLabel()
    l.setAlignment(Qt.AlignmentFlag.AlignCenter)
    l.setPixmap(icons.pixmap(icon_name, fg or theme.c("muted_fg"), size))
    return l


def _shadow(widget: QWidget, blur: int = 28, dy: int = 6, alpha: int = 110) -> None:
    try:
        eff = QGraphicsDropShadowEffect(widget)
        eff.setBlurRadius(blur)
        eff.setOffset(0, dy)
        eff.setColor(QColor(0, 0, 0, alpha))
        widget.setGraphicsEffect(eff)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# fetch thread
# ---------------------------------------------------------------------------
class _FetchThread(QThread):
    ok = Signal(object)
    fail = Signal(str, str, str)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self) -> None:
        try:
            info = engine.fetch_video_info(self.url)
            self.ok.emit(info)
        except EngineError as exc:
            self.fail.emit(exc.kind, exc.title, exc.detail)
        except Exception as exc:  # noqa: BLE001
            k, t, d = engine.friendly_error(str(exc))
            self.fail.emit(k, t, d)


# ---------------------------------------------------------------------------
# download progress card (inside VideoDetail)
# ---------------------------------------------------------------------------
class DownloadCard(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        tile = QFrame()
        tile.setObjectName("infoTile")
        tile.setFixedSize(40, 40)
        tl = QHBoxLayout(tile)
        tl.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = _tile_icon("download", theme.c("fg"), 18)
        tl.addWidget(self.icon_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(tile, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.stage_lbl = QLabel("Starting download…")
        self.stage_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.option_lbl = ElidedLabel("")
        self.option_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        top.addWidget(self.stage_lbl)
        top.addWidget(self.option_lbl, 1)
        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.pct_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(self.pct_lbl)
        col.addLayout(top)
        self.progress = ProgressBar(6)
        col.addWidget(self.progress)
        self.meta_lbl = QLabel("")
        self.meta_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        col.addWidget(self.meta_lbl)
        lay.addLayout(col, 1)

        self.btn_cancel = button("Cancel", "outline", "x", 14, "sm")
        self.btn_cancel.setMinimumWidth(86)
        lay.addWidget(self.btn_cancel, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_option(self, opt) -> None:
        self.option_lbl.setText(opt.title if opt is not None else "")
        self.icon_lbl.setPixmap(icons.pixmap("music" if getattr(opt, "kind", "") == "audio" else "download",
                                             theme.c("fg"), 18))


class SuccessCard(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("successCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.entry: dict = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 12, 12)
        lay.setSpacing(12)

        tile = QFrame()
        tile.setObjectName("successTile")
        tile.setFixedSize(40, 40)
        tl = QHBoxLayout(tile)
        tl.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = _tile_icon("circle-check", theme.c("link"), 20)
        tl.addWidget(self.icon_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(tile, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        self.title_lbl = QLabel("Download complete")
        self.title_lbl.setObjectName("successTitle")
        self.name_lbl = ElidedLabel("")
        self.name_lbl.setObjectName("successDesc")
        self.path_lbl = ElidedLabel("")
        self.path_lbl.setObjectName("muted12")
        col.addWidget(self.title_lbl)
        col.addWidget(self.name_lbl)
        col.addWidget(self.path_lbl)
        lay.addLayout(col, 1)

        self.btn_open = button("Open file", "primary", "external-link", 14, "sm")
        self.btn_folder = button("Show in folder", "outline", "folder-open", 14, "sm")
        lay.addWidget(self.btn_open, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.btn_folder, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_result(self, result: dict, entry: dict) -> None:
        self.entry = entry or {}
        path = str(result.get("file_path") or entry.get("file_path") or "")
        name = os.path.basename(path) or "File"
        size = result.get("size") or entry.get("size") or 0
        folder = os.path.dirname(path)
        self.name_lbl.setText(f"{name}  ·  {engine.human_size(size)}")
        self.path_lbl.setText(folder)
        self.path_lbl.setToolTip(path)
        self.btn_open.setEnabled(bool(path and os.path.exists(path)))
        self.btn_folder.setEnabled(bool(folder))

    def refresh_theme(self) -> None:
        self.icon_lbl.setPixmap(icons.pixmap("circle-check", theme.c("link"), 20))


# ---------------------------------------------------------------------------
# step card used by QuickStart
# ---------------------------------------------------------------------------
class _StepCard(QFrame):
    def __init__(self, num: str, icon_name: str, title: str, desc: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(132)
        self._icon_name = icon_name
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(0)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        tile = QFrame()
        tile.setObjectName("infoTile")
        tile.setFixedSize(32, 32)
        tl = QHBoxLayout(tile)
        tl.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = _tile_icon(icon_name, theme.c("muted_fg"), 16)
        tl.addWidget(self.icon_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        top.addWidget(tile)
        top.addStretch(1)
        self.num = QLabel(num)
        self.num.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {theme.c('muted_fg')};")
        top.addWidget(self.num, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(top)
        lay.addSpacing(12)
        t = QLabel(title)
        t.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.title_lbl = t
        lay.addWidget(t)
        lay.addSpacing(3)
        d = QLabel(desc)
        d.setWordWrap(True)
        d.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        self.desc_lbl = d
        lay.addWidget(d)

    def refresh_theme(self) -> None:
        self.icon_lbl.setPixmap(icons.pixmap(self._icon_name, theme.c("muted_fg"), 16))
        self.num.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {theme.c('muted_fg')};")
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")


class QuickStart(QWidget):
    """Three-step empty state shown before the first download exists."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("plain")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.head = QLabel("How it works")
        self.head.setObjectName("sectionTitle")
        lay.addWidget(self.head)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.cards = [
            _StepCard("01", "link-2", "Paste a link", "Copy any YouTube video URL and paste it into the field above."),
            _StepCard("02", "sliders-horizontal", "Pick a format",
                      "Every available video quality up to 4K/8K, or MP3, M4A and WAV audio."),
            _StepCard("03", "download", "Download", "Merged with FFmpeg and saved straight to your local folder."),
        ]
        for c in self.cards:
            row.addWidget(c, 1)
        lay.addLayout(row)


# ---------------------------------------------------------------------------
# floating download bar
# ---------------------------------------------------------------------------
class DownloadBar(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(64)
        _shadow(self, 30, 8, 120)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        lay.setSpacing(12)
        tile = QFrame()
        tile.setObjectName("infoTile")
        tile.setFixedSize(38, 38)
        tl = QHBoxLayout(tile)
        tl.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = _tile_icon("download", theme.c("fg"), 18)
        tl.addWidget(self.icon_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(tile, 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        self.title_lbl = QLabel("No format selected")
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.detail_lbl = ElidedLabel("Choose a quality above to continue")
        self.detail_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        col.addWidget(self.title_lbl)
        col.addWidget(self.detail_lbl)
        lay.addLayout(col, 1)
        self.btn_download = button("Download", "primary", "download", 16, "xl")
        self.btn_download.setMinimumWidth(132)
        lay.addWidget(self.btn_download, 0, Qt.AlignmentFlag.AlignVCenter)
        self._opt = None

    def set_option(self, opt) -> None:
        self._opt = opt
        if opt is None:
            self.title_lbl.setText("No format selected")
            self.detail_lbl.setText("Choose a quality above to continue")
            self.btn_download.setEnabled(False)
            return
        self.title_lbl.setText(str(opt.title))
        bits = [str(opt.sub)] if opt.sub else []
        if opt.kind == "audio":
            bits.append("audio only")
        elif "MB" not in " ".join(bits) and "GB" not in " ".join(bits):
            bits.append("video")
        self.detail_lbl.setText("  ·  ".join(bits))
        self.icon_lbl.setPixmap(icons.pixmap("music" if opt.kind == "audio" else "download", theme.c("fg"), 18))
        self.btn_download.setEnabled(True)

    def refresh_theme(self) -> None:
        if self._opt is not None:
            self.icon_lbl.setPixmap(icons.pixmap("music" if self._opt.kind == "audio" else "download",
                                                 theme.c("fg"), 18))
        else:
            self.icon_lbl.setPixmap(icons.pixmap("download", theme.c("fg"), 18))
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.detail_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")


# ---------------------------------------------------------------------------
# video detail
# ---------------------------------------------------------------------------
class VideoDetail(QWidget):
    def __init__(self, home: "HomePage"):
        super().__init__(home)
        self.home = home
        self.app = home.app
        self._info = None
        self._rows: list[QualityRow] = []
        self._selected = None
        self._downloading = False
        self._kind = "video"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        outer.addWidget(self.scroll)

        self.body = QWidget()
        self.body.setObjectName("plain")
        self.scroll.setWidget(self.body)
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(0, 4, 8, 28)
        self.lay.setSpacing(14)

        # download progress card (hidden until downloading)
        self.progress_card = DownloadCard(self.body)
        self.progress_card.hide()
        self.lay.addWidget(self.progress_card)

        # success card (hidden until done)
        self.success_card = SuccessCard(self.body)
        self.success_card.hide()
        self.lay.addWidget(self.success_card)

        # top row: back + open on youtube
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.btn_back = icon_button("arrow-left", "Back", "outlineIcon", 32, 15)
        self.btn_back.clicked.connect(self.home.go_back)
        top.addWidget(self.btn_back)
        self.crumb_lbl = QLabel("Video ready")
        self.crumb_lbl.setObjectName("muted12")
        top.addWidget(self.crumb_lbl)
        top.addStretch(1)
        self.btn_open_yt = button("Open on YouTube", "link", "external-link", 14, "sm")
        self.btn_open_yt.clicked.connect(self._open_youtube)
        top.addWidget(self.btn_open_yt)
        self.lay.addLayout(top)

        # hero card
        self.hero = QFrame()
        self.hero.setObjectName("card")
        self.hero.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        hl = QHBoxLayout(self.hero)
        hl.setContentsMargins(16, 16, 16, 16)
        hl.setSpacing(16)

        self.cover = CoverLabel(232, 130, 12)
        self.cover.set_icon("film")
        hl.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.title_lbl = QLabel("")
        self.title_lbl.setObjectName("videoTitle")
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        col.addWidget(self.title_lbl)
        col.addSpacing(8)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(6)
        self.meta_icon = _tile_icon("user-round", theme.c("muted_fg"), 14)
        self.meta_icon.setFixedSize(14, 14)
        meta_row.addWidget(self.meta_icon)
        self.meta_lbl = ElidedLabel("")
        self.meta_lbl.setStyleSheet(f"font-size: 13px; color: {theme.c('muted_fg')};")
        meta_row.addWidget(self.meta_lbl, 0)
        meta_row.addStretch(1)
        col.addLayout(meta_row)
        col.addSpacing(10)

        self.chips_host = QWidget()
        self.chips_host.setObjectName("plain")
        self.chips_lay = FlowLayout(self.chips_host, 0, 8, 6)
        col.addWidget(self.chips_host)
        col.addSpacing(8)

        self.desc_lbl = QLabel("")
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        col.addWidget(self.desc_lbl)
        col.addStretch(1)
        hl.addLayout(col, 1)
        self.lay.addWidget(self.hero)

        # format picker header: tabs + count
        pick = QHBoxLayout()
        pick.setContentsMargins(0, 4, 0, 0)
        pick.setSpacing(10)
        self.seg = Segmented(self, expand=False)
        self.seg.add_item("video", "Video", "film")
        self.seg.add_item("audio", "Audio", "music")
        self.seg.changed.connect(self._on_seg)
        pick.addWidget(self.seg)
        pick.addStretch(1)
        self.count_lbl = QLabel("")
        self.count_lbl.setObjectName("muted12")
        pick.addWidget(self.count_lbl)
        self.lay.addLayout(pick)

        # formats list card
        self.list_frame = QFrame()
        self.list_frame.setObjectName("card")
        self.list_frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        ll = QVBoxLayout(self.list_frame)
        ll.setContentsMargins(6, 6, 6, 6)
        ll.setSpacing(2)
        self.list_lay = QVBoxLayout()
        self.list_lay.setContentsMargins(0, 0, 0, 0)
        self.list_lay.setSpacing(2)
        ll.addLayout(self.list_lay)
        self.lay.addWidget(self.list_frame)

        self.note_lbl = QLabel("File sizes are estimates from YouTube. Higher resolutions merge the best video and audio streams with FFmpeg.")
        self.note_lbl.setWordWrap(True)
        self.note_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        self.lay.addWidget(self.note_lbl)
        self.lay.addStretch(1)

        # persistent controls live in home.footer; the legacy action_bar points at it
        self.action_bar = home.footer

    # ------------------------------------------------------------------
    @property
    def _current_kind(self) -> str:
        return self.seg.current() or "video"

    def _open_youtube(self) -> None:
        url = (self._info.webpage_url if self._info else "") or ""
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def set_video(self, info) -> None:
        self._info = info
        self._downloading = False
        self.progress_card.hide()
        self.success_card.hide()
        if self.progress_card.progress._indeterminate:
            self.progress_card.progress.setIndeterminate(False)
        self.progress_card.progress.set_pct(0)
        self.title_lbl.setText(info.title or "Untitled")
        self.title_lbl.setToolTip(info.title or "")
        bits = []
        if info.uploader:
            bits.append(info.uploader)
        if info.view_count:
            bits.append(engine.format_views(info.view_count))
        if info.duration:
            bits.append(engine.human_duration(info.duration))
        if info.upload_date:
            bits.append(engine.format_date(info.upload_date))
        self.meta_lbl.setText("  ·  ".join(bits) if bits else "YouTube video")
        self.cover.set_image(info.thumb_path)
        self.cover.set_icon("film")
        self._rebuild_chips(info)
        self.desc_lbl.setText(
            "Choose a video quality or extract the audio only. Formats marked with a badge are the best "
            "available for their resolution; sizes are estimates before download."
        )
        self._kind = "video"
        self.seg.set_current("video")
        self._selected = None
        self._populate("video", keep_selection=False)
        self.set_controls_enabled(True)
        self.scroll.verticalScrollBar().setValue(0)

    def _rebuild_chips(self, info) -> None:
        clear_layout(self.chips_lay)
        vids = [q for q in info.qualities if q.height]
        best = max(vids, key=lambda q: (q.height or 0, q.fps or 0), default=None)
        if best is not None:
            txt = f"Up to {best.title}"
            if best.fps and best.fps >= 50:
                txt += f" · {int(round(best.fps))} fps"
            c = Badge(txt, "highlight")
            self.chips_lay.addWidget(c)
        if info.qualities:
            self.chips_lay.addWidget(Badge("MP4 / WebM", "secondary"))
        if info.audio:
            self.chips_lay.addWidget(Badge("MP3 · M4A · WAV", "secondary"))
        if info.duration:
            self.chips_lay.addWidget(Badge(engine.human_duration(info.duration), "outline"))
        self.chips_host.adjustSize()

    def _on_seg(self, key: str) -> None:
        if self._downloading:
            self.seg.set_current(self._kind)
            return
        self._kind = key or "video"
        self._selected = None
        self._populate(self._kind, keep_selection=False)

    def _populate(self, kind: str, keep_selection: bool = True) -> None:
        if self._info is None:
            return
        prev = self._selected
        clear_layout(self.list_lay)
        self._rows = []
        opts = list(self._info.qualities if kind == "video" else self._info.audio)
        for opt in opts:
            row = QualityRow(opt, "film" if kind == "video" else "music")
            row.clicked.connect(lambda o=opt: self._select(o))
            self._rows.append(row)
            self.list_lay.addWidget(row)
        if not opts:
            empty = QLabel("No formats are available for this tab.")
            empty.setObjectName("muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(72)
            self.list_lay.addWidget(empty)
        self.list_frame.setFixedHeight(len(self._rows) * 58 + 12 if self._rows else 84)
        self.count_lbl.setText(
            (f"{len(opts)} video qualit{'y' if len(opts) == 1 else 'ies'}" if kind == "video"
             else f"{len(opts)} audio format{'s' if len(opts) != 1 else ''}")
        )
        if keep_selection and prev is not None:
            match = None
            for o in opts:
                if o is prev or (o.title == prev.title and o.tag == prev.tag and o.selector == prev.selector):
                    match = o
                    break
            if match is not None:
                self._select(match)
                return
        if opts:
            self._select(opts[0])
        else:
            self._selected = None
            self._sync_selection()
            self.home.footer.set_option(None)

    def _select(self, opt) -> None:
        if self._downloading or opt is None:
            return
        self._selected = opt
        self._sync_selection()
        self.home.footer.set_option(opt)

    def current_option(self):
        return self._selected

    def _sync_selection(self) -> None:
        sel = self._selected
        for row in self._rows:
            o = row.opt
            on = sel is not None and (o is sel or (o.title == sel.title and o.tag == sel.tag and o.selector == sel.selector))
            row.set_selected(on)

    def set_controls_enabled(self, on: bool) -> None:
        self.seg.setEnabled(on)
        for row in self._rows:
            row.setEnabled(on)
            row.setCursor(Qt.CursorShape.PointingHandCursor if on else Qt.CursorShape.ArrowCursor)

    # ------------------------------------------------------------------
    # download state
    # ------------------------------------------------------------------
    def set_downloading(self, opt) -> None:
        self._downloading = True
        self._selected = opt
        self._sync_selection()
        self.success_card.hide()
        self.progress_card.set_option(opt)
        self.progress_card.stage_lbl.setText("Starting download…")
        self.progress_card.pct_lbl.setText("0%")
        self.progress_card.meta_lbl.setText("")
        self.progress_card.progress.set_pct(0)
        self.progress_card.progress.set_indeterminate(True)
        self.progress_card.btn_cancel.setEnabled(True)
        self.progress_card.btn_cancel.setText("Cancel")
        self.progress_card.show()
        self.set_controls_enabled(False)
        self.action_bar.setVisible(False)
        self.crumb_lbl.setText("Downloading")
        self.scroll.verticalScrollBar().setValue(0)

    def set_stage(self, text: str) -> None:
        if not self._downloading:
            return
        if text:
            self.progress_card.stage_lbl.setText(text)
        low = (text or "").lower()
        if any(k in low for k in ("merg", "extract", "convert", "embed", "prepar", "finaliz", "moving")):
            self.progress_card.progress.set_indeterminate(True)

    def update_progress(self, d: dict) -> None:
        if not self._downloading:
            return
        card = self.progress_card
        label = d.get("label")
        pct = d.get("percent")
        if label:
            card.stage_lbl.setText(str(label))
        if pct is not None:
            card.progress.set_indeterminate(False)
            card.progress.set_pct(pct)
            card.pct_lbl.setText(f"{pct:.0f}%")
        bits = []
        sp = human_speed(d.get("speed"))
        if sp:
            bits.append(sp)
        eta = d.get("eta")
        if eta is not None:
            try:
                bits.append(engine.human_duration(int(eta)) + " left")
            except Exception:
                pass
        dl = d.get("downloaded")
        total = d.get("total")
        if dl:
            if total:
                bits.append(f"{engine.human_size(dl)} of {engine.human_size(total)}")
            else:
                bits.append(engine.human_size(dl))
        card.meta_lbl.setText("  ·  ".join(bits))

    def set_canceling(self) -> None:
        self.progress_card.stage_lbl.setText("Canceling…")
        self.progress_card.btn_cancel.setEnabled(False)
        self.progress_card.btn_cancel.setText("Canceling…")

    def _reset_download_ui(self) -> None:
        self._downloading = False
        self.progress_card.progress.set_indeterminate(False)
        self.progress_card.hide()
        self.set_controls_enabled(True)
        self.action_bar.setVisible(True)
        self.crumb_lbl.setText("Video ready")
        self.action_bar.set_option(self._selected)
        self.action_bar.show()
        self.home.place_footer()

    def set_canceled(self) -> None:
        self._reset_download_ui()

    def restore_controls(self) -> None:
        self._reset_download_ui()

    def set_done(self, result: dict, entry: dict) -> None:
        self._reset_download_ui()
        self.success_card.set_result(result, entry)
        self.success_card.show()
        self.crumb_lbl.setText("Download complete")

    # ------------------------------------------------------------------
    def on_theme_changed(self) -> None:
        self.seg.refresh_theme()
        self.meta_icon.setPixmap(icons.pixmap("user-round", theme.c("muted_fg"), 14))
        self.cover.set_image(self._info.thumb_path if self._info else None)
        if self._info is not None:
            self._rebuild_chips(self._info)
            self._populate(self._kind, keep_selection=True)
            if self._downloading:
                self.set_controls_enabled(False)
                self.action_bar.setVisible(False)
                self.progress_card.show()
            elif self.success_card.isVisible():
                self.success_card.refresh_theme()
        self.progress_card.icon_lbl.setPixmap(
            icons.pixmap("music" if self._selected is not None and self._selected.kind == "audio" else "download",
                         theme.c("fg"), 18))
        self.progress_card.stage_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.progress_card.option_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        self.progress_card.pct_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.progress_card.meta_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        self.meta_lbl.setStyleSheet(f"font-size: 13px; color: {theme.c('muted_fg')};")
        self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        self.note_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")


# ---------------------------------------------------------------------------
# home page
# ---------------------------------------------------------------------------
class HomePage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._info = None
        self._worker = None
        self._dl_option = None
        self._fetch_thread: Optional[_FetchThread] = None
        self._fetch_token = 0
        self._last_entry: Optional[dict] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 10, 28, 20)
        outer.setSpacing(14)

        # ---- header ----
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(10)
        hcol = QVBoxLayout()
        hcol.setContentsMargins(0, 0, 0, 0)
        hcol.setSpacing(3)
        self.title_lbl = QLabel("Home")
        self.title_lbl.setObjectName("h1")
        self.sub_lbl = QLabel("Paste a YouTube link and download any quality or audio format you want.")
        self.sub_lbl.setObjectName("pageSub")
        hcol.addWidget(self.title_lbl)
        hcol.addWidget(self.sub_lbl)
        head.addLayout(hcol, 1)
        pill = QFrame()
        pill.setObjectName("plain")
        pl = QHBoxLayout(pill)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(6)
        self.pill_icon = _tile_icon("shield-check", theme.c("link"), 14)
        self.pill_lbl = QLabel("Free · Local · No limits")
        self.pill_lbl.setObjectName("tealText")
        pl.addWidget(self.pill_icon)
        pl.addWidget(self.pill_lbl)
        head.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(head)

        # ---- URL card ----
        self.url_card = QFrame()
        self.url_card.setObjectName("card")
        self.url_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        ul = QVBoxLayout(self.url_card)
        ul.setContentsMargins(14, 14, 14, 12)
        ul.setSpacing(10)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        self.input_wrap = QFrame()
        self.input_wrap.setObjectName("inputWrap")
        self.input_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.input_wrap.setFixedHeight(44)
        self.input_wrap.setProperty("focused", False)
        il = QHBoxLayout(self.input_wrap)
        il.setContentsMargins(12, 0, 6, 0)
        il.setSpacing(8)
        self.url_lead = _tile_icon("link-2", theme.c("muted_fg"), 16)
        self.url_lead.setFixedSize(16, 16)
        il.addWidget(self.url_lead)
        self.url_edit = QLineEdit()
        self.url_edit.setObjectName("urlEdit")
        self.url_edit.setPlaceholderText("Paste a YouTube link…")
        self.url_edit.setClearButtonEnabled(False)
        self.url_edit.returnPressed.connect(self.start_fetch)
        self.url_edit.textEdited.connect(self._on_url_edited)
        self.url_edit.installEventFilter(self)
        il.addWidget(self.url_edit, 1)
        self.btn_paste = icon_button("clipboard", "Paste from clipboard", size=32, icon_size=16)
        self.btn_paste.clicked.connect(self.paste_url)
        il.addWidget(self.btn_paste)
        row.addWidget(self.input_wrap, 1)

        self.btn_fetch = button("Fetch", "primary", "search", 16)
        self.btn_fetch.setFixedHeight(44)
        self.btn_fetch.setMinimumWidth(108)
        self.btn_fetch.setStyleSheet("padding: 0 16px; font-size: 13px;")
        self.btn_fetch.clicked.connect(self.start_fetch)
        row.addWidget(self.btn_fetch)
        ul.addLayout(row)

        hint = QHBoxLayout()
        hint.setContentsMargins(2, 0, 2, 0)
        hint.setSpacing(6)
        self.hint_lead = _tile_icon("folder", theme.c("muted_fg"), 13)
        self.hint_lead.setFixedSize(13, 13)
        hint.addWidget(self.hint_lead)
        self.hint_key = QLabel("Saving to")
        self.hint_key.setObjectName("muted12")
        hint.addWidget(self.hint_key)
        self.output_lbl = ElidedLabel("")
        self.output_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('fg')};")
        self.output_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        hint.addWidget(self.output_lbl, 1)
        self.btn_change_dir = button("Change", "link", None, 12, "sm")
        self.btn_change_dir.clicked.connect(lambda: self.app.navigate("settings"))
        hint.addWidget(self.btn_change_dir)
        ul.addLayout(hint)
        outer.addWidget(self.url_card)

        # ---- error alert ----
        self.error_card = QFrame()
        self.error_card.setObjectName("errorAlert")
        self.error_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        el = QHBoxLayout(self.error_card)
        el.setContentsMargins(12, 10, 12, 10)
        el.setSpacing(10)
        etile = QFrame()
        etile.setObjectName("errorTile")
        etile.setFixedSize(32, 32)
        etl = QHBoxLayout(etile)
        etl.setContentsMargins(0, 0, 0, 0)
        self.err_icon = _tile_icon("triangle-alert", theme.c("destructive"), 16)
        etl.addWidget(self.err_icon, 0, Qt.AlignmentFlag.AlignCenter)
        el.addWidget(etile, 0, Qt.AlignmentFlag.AlignTop)
        ecol = QVBoxLayout()
        ecol.setContentsMargins(0, 0, 0, 0)
        ecol.setSpacing(2)
        self.err_title = QLabel("")
        self.err_title.setObjectName("errorTitle")
        self.err_body = QLabel("")
        self.err_body.setObjectName("errorBody")
        self.err_body.setWordWrap(True)
        self.err_body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        ecol.addWidget(self.err_title)
        ecol.addWidget(self.err_body)
        el.addLayout(ecol, 1)
        self.btn_retry = button("Try again", "destructive", "rotate-ccw", 14, "sm")
        self.btn_retry.clicked.connect(self.start_fetch)
        el.addWidget(self.btn_retry, 0, Qt.AlignmentFlag.AlignVCenter)
        self.btn_dismiss = icon_button("x", "Dismiss", size=28, icon_size=14)
        self.btn_dismiss.clicked.connect(self.hide_error)
        el.addWidget(self.btn_dismiss, 0, Qt.AlignmentFlag.AlignVCenter)
        self.error_card.hide()
        outer.addWidget(self.error_card)

        # ---- floating download bar (created before detail: detail points at it) ----
        self.footer = DownloadBar(self)
        self.footer.btn_download.clicked.connect(self._on_footer_download)
        self.footer.hide()

        # ---- stacked states ----
        self.stack = QStackedWidget()
        self.idle_page = self._build_idle()
        self.loading_page = self._build_loading()
        self.detail = VideoDetail(self)
        self.stack.addWidget(self.idle_page)
        self.stack.addWidget(self.loading_page)
        self.stack.addWidget(self.detail)
        outer.addWidget(self.stack, 1)

        self.detail.progress_card.btn_cancel.clicked.connect(self._cancel_download)
        self.detail.success_card.btn_open.clicked.connect(self._open_last)
        self.detail.success_card.btn_folder.clicked.connect(self._folder_last)

        self.refresh_output_path()
        self.refresh_recents()

    # ------------------------------------------------------------------
    # builders
    # ------------------------------------------------------------------
    def _build_idle(self) -> QWidget:
        page = QWidget()
        page.setObjectName("plain")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(12)

        self.recents_box = QWidget()
        self.recents_box.setObjectName("plain")
        rb = QVBoxLayout(self.recents_box)
        rb.setContentsMargins(0, 0, 0, 0)
        rb.setSpacing(10)
        rh = QHBoxLayout()
        rh.setContentsMargins(0, 0, 0, 0)
        rh.setSpacing(8)
        self.recents_head = QLabel("Recent downloads")
        self.recents_head.setObjectName("sectionTitle")
        rh.addWidget(self.recents_head)
        rh.addStretch(1)
        self.btn_view_all = button("View library", "link", "arrow-right", 14, "sm")
        self.btn_view_all.clicked.connect(lambda: self.app.navigate("library"))
        rh.addWidget(self.btn_view_all)
        rb.addLayout(rh)
        self.recents_lay = QVBoxLayout()
        self.recents_lay.setContentsMargins(0, 0, 0, 0)
        self.recents_lay.setSpacing(10)
        rb.addLayout(self.recents_lay)
        lay.addWidget(self.recents_box)

        self.quick = QuickStart()
        lay.addWidget(self.quick)
        lay.addStretch(1)
        return page

    def _build_loading(self) -> QWidget:
        page = QWidget()
        page.setObjectName("plain")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addStretch(1)

        card = QFrame()
        card.setObjectName("card")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setFixedWidth(420)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 30, 28, 30)
        cl.setSpacing(0)
        sp_row = QHBoxLayout()
        sp_row.setContentsMargins(0, 0, 0, 0)
        sp_row.addStretch(1)
        self.loading_badge = Spinner(30, theme.c("link"))
        self.loading_badge.hide()
        sp_row.addWidget(self.loading_badge)
        sp_row.addStretch(1)
        cl.addLayout(sp_row)
        cl.addSpacing(16)
        self.loading_title = QLabel("Fetching video…")
        self.loading_title.setObjectName("h2")
        self.loading_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.loading_title)
        cl.addSpacing(6)
        self.loading_detail = QLabel("Talking to YouTube and reading every available format.")
        self.loading_detail.setObjectName("muted")
        self.loading_detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_detail.setWordWrap(True)
        cl.addWidget(self.loading_detail)
        cl.addSpacing(20)
        # skeleton bars
        self._skeleton_bars = []
        for w, align in ((92, Qt.AlignmentFlag.AlignHCenter), (70, Qt.AlignmentFlag.AlignHCenter), (54, Qt.AlignmentFlag.AlignHCenter)):
            bar = QFrame()
            bar.setFixedSize(w, 8)
            bar.setStyleSheet(f"background-color: {theme.c('muted')}; border-radius: 4px;")
            self._skeleton_bars.append((bar, w))
            cl.addWidget(bar, 0, align)
            cl.addSpacing(8)
        lay.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # theme
    # ------------------------------------------------------------------
    def on_theme_changed(self) -> None:
        mf = theme.c("muted_fg")
        fg = theme.c("fg")
        destr = theme.c("destructive")
        self.pill_icon.setPixmap(icons.pixmap("shield-check", theme.c("link"), 14))
        self.url_lead.setPixmap(icons.pixmap("link-2", mf, 16))
        self.btn_paste.setIcon(icons.icon("clipboard", mf, 16))
        self.hint_lead.setPixmap(icons.pixmap("folder", mf, 13))
        self.output_lbl.setStyleSheet(f"font-size: 12px; color: {fg};")
        self.err_icon.setPixmap(icons.pixmap("triangle-alert", destr, 16))
        self.btn_dismiss.setIcon(icons.icon("x", mf, 14))
        for bar, w in self._skeleton_bars:
            bar.setStyleSheet(f"background-color: {theme.c('muted')}; border-radius: 4px;")
        try:
            self.loading_badge._color = theme.c("link")
            self.loading_badge.update()
        except Exception:
            pass
        self.btn_fetch.setIcon(icons.icon("search", theme.c("primary_fg"), 16))
        self.btn_paste.setIcon(icons.icon("clipboard", mf, 16))
        self.footer.refresh_theme()
        for c in self.quick.cards:
            c.refresh_theme()
        self.detail.on_theme_changed()
        refresh_button_icons(self)
        self.refresh_recents()

    # ------------------------------------------------------------------
    # URL input behaviour
    # ------------------------------------------------------------------
    def eventFilter(self, obj, event):  # noqa: N802
        if obj is self.url_edit:
            if event.type() == QEvent.Type.FocusIn:
                self._set_wrap_flag("focused", True)
            elif event.type() == QEvent.Type.FocusOut:
                self._set_wrap_flag("focused", False)
        return super().eventFilter(obj, event)

    def _set_wrap_flag(self, prop: str, value) -> None:
        if self.input_wrap.property(prop) == value:
            return
        self.input_wrap.setProperty(prop, value)
        repolish(self.input_wrap)

    def _on_url_edited(self, _text: str) -> None:
        if self.input_wrap.property("invalid"):
            self._set_wrap_flag("invalid", False)

    def _flash_invalid(self) -> None:
        self._set_wrap_flag("invalid", True)
        self.url_edit.setFocus(Qt.FocusReason.OtherFocusReason)

    def paste_url(self) -> None:
        try:
            txt = (QApplication.clipboard().text() or "").strip()
        except Exception:
            txt = ""
        if not txt:
            self.app.toast.show_message("Clipboard is empty", "alert")
            return
        self.url_edit.setText(txt)
        self._on_url_edited(txt)
        self.url_edit.setFocus(Qt.FocusReason.OtherFocusReason)
        self.url_edit.setCursorPosition(len(txt))

    # ------------------------------------------------------------------
    # output folder
    # ------------------------------------------------------------------
    def refresh_output_path(self) -> None:
        p = str(self.app.store.settings.get("output_dir") or "")
        self.output_lbl.setText(p)
        self.output_lbl.setToolTip(p)

    # ------------------------------------------------------------------
    # errors
    # ------------------------------------------------------------------
    def show_error(self, title: str, detail: str = "", kind: str = "") -> None:
        self.err_title.setText(title or "Something went wrong")
        self.err_body.setText(detail or "")
        self.err_body.setVisible(bool(detail))
        self.btn_retry.setVisible(self._info is None or kind in ("network", "unknown", "format"))
        self.error_card.show()
        self.layout().activate()

    def hide_error(self) -> None:
        self.error_card.hide()

    # ------------------------------------------------------------------
    # recents
    # ------------------------------------------------------------------
    def refresh_recents(self) -> None:
        clear_layout(self.recents_lay)
        hist = self.app.store.history
        has_any = bool(hist)
        self.recents_box.setVisible(has_any)
        self.quick.setVisible(not has_any)
        if has_any:
            for h in hist[:3]:
                card = HistoryCard(
                    h,
                    on_open=self.app.open_file,
                    on_folder=lambda e: self.app.open_folder(os.path.dirname(e.get("file_path") or "")),
                    on_remove=self._remove_recent,
                )
                self.recents_lay.addWidget(card)

    def _remove_recent(self, entry: dict) -> None:
        self.app.store.remove_history(entry.get("uid") or "")
        self.refresh_recents()
        self.app.library.refresh()
        self.app.settings_page._refresh_data_summary()
        self.app.toast.show_message("Removed from library", "trash")

    # ------------------------------------------------------------------
    # floating footer placement
    # ------------------------------------------------------------------
    def place_footer(self) -> None:
        if not self.footer.isVisible():
            return
        avail = self.width()
        fw = max(520, min(780, avail - 24))
        self.footer.setFixedWidth(fw)
        x = max(12, (avail - fw) // 2)
        y = self.height() - self.footer.height() - 16
        self.footer.move(x, y)
        self.footer.raise_()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self.place_footer()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self.place_footer()

    # ------------------------------------------------------------------
    # fetch flow
    # ------------------------------------------------------------------
    def _set_fetching_ui(self, on: bool) -> None:
        self.btn_fetch.setEnabled(not on)
        self.btn_fetch.setText("Fetching…" if on else "Fetch")
        self.url_edit.setReadOnly(on)

    def start_fetch(self) -> None:
        if self._fetch_thread is not None and self._fetch_thread.isRunning():
            return
        if self._worker is not None and self._worker.isRunning():
            return
        text = self.url_edit.text().strip()
        if not text:
            self._flash_invalid()
            self.app.toast.show_message("Paste a YouTube link first", "link-2")
            return
        try:
            url = engine.normalize_url(text)
        except EngineError as exc:
            self._flash_invalid()
            self.show_error(exc.title, exc.detail, exc.kind)
            return
        self.hide_error()
        self.footer.hide()
        self.stack.setCurrentWidget(self.loading_page)
        self.loading_badge.start()
        self._set_fetching_ui(True)
        self._fetch_token += 1
        token = self._fetch_token
        th = _FetchThread(url, self)
        th.ok.connect(lambda info, t=token: self._on_fetch_ok(info, t))
        th.fail.connect(lambda k, ti, d, t=token: self._on_fetch_fail(k, ti, d, t))
        th.finished.connect(lambda t=th: self._on_fetch_finished(t))
        self._fetch_thread = th
        th.start()

    def _on_fetch_finished(self, th: _FetchThread) -> None:
        if self._fetch_thread is th:
            self._fetch_thread = None
        th.deleteLater()

    def _on_fetch_ok(self, info, token: int) -> None:
        if token != self._fetch_token:
            return
        self.loading_badge.stop()
        self._set_fetching_ui(False)
        self._info = info
        self.detail.set_video(info)
        self.stack.setCurrentWidget(self.detail)
        self.footer.show()
        self.footer.set_option(self.detail.current_option())
        self.place_footer()
        self.raise_()
        self.footer.raise_()

    def _on_fetch_fail(self, kind: str, title: str, detail: str, token: int) -> None:
        if token != self._fetch_token:
            return
        self.loading_badge.stop()
        self._set_fetching_ui(False)
        self.stack.setCurrentWidget(self.idle_page)
        self.footer.hide()
        self.show_error(title, detail, kind)

    def go_back(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self.app.toast.show_message("Cancel the download before leaving", "alert")
            return
        self._fetch_token += 1
        self.loading_badge.stop()
        self._set_fetching_ui(False)
        self.hide_error()
        self.footer.hide()
        self.stack.setCurrentWidget(self.idle_page)
        self.refresh_recents()

    # ------------------------------------------------------------------
    # download flow
    # ------------------------------------------------------------------
    def _on_footer_download(self) -> None:
        opt = self.detail.current_option()
        if opt is not None:
            self.start_download(opt)

    def start_download(self, option) -> None:
        if self._info is None:
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self.hide_error()
        out_dir = str(self.app.store.settings.get("output_dir") or "").strip()
        if not out_dir:
            out_dir = str(self.app.store.settings.get("output_dir") or ".")
        try:
            os.makedirs(out_dir, exist_ok=True)
        except Exception:
            self.app.toast.show_message("Cannot create the download folder", "alert")
            return
        url = self._info.webpage_url or self.url_edit.text().strip()
        w = engine.DownloadWorker(url, option, out_dir, self)
        self._worker = w
        self._dl_option = option
        d = self.detail
        d.set_downloading(option)
        w.progress.connect(d.update_progress)
        w.stage.connect(d.set_stage)
        w.done.connect(self._on_download_done)
        w.failed.connect(self._on_download_failed)
        w.canceled.connect(self._on_download_canceled)
        w.finished.connect(lambda: self._on_worker_finished(w))
        w.start()

    def _cancel_download(self) -> None:
        w = self._worker
        if w is not None and w.isRunning():
            self.detail.set_canceling()
            w.cancel()

    def _open_last(self) -> None:
        entry = self.detail.success_card.entry
        if entry:
            self.app.open_file(entry)

    def _folder_last(self) -> None:
        entry = self.detail.success_card.entry
        if entry:
            self.app.open_folder(os.path.dirname(entry.get("file_path") or ""))

    def _on_download_done(self, result: dict) -> None:
        opt = self._dl_option
        thumb = self._info.thumb_path if self._info is not None else None
        try:
            entry = self.app.add_history(result, opt, thumb)
        except Exception:
            entry = {"file_path": result.get("file_path") or "", "size": result.get("size") or 0}
        self._last_entry = entry
        self.detail.set_done(result, entry)
        try:
            self.app.library.refresh()
        except Exception:
            pass
        self.refresh_recents()
        try:
            self.app.settings_page._refresh_data_summary()
        except Exception:
            pass
        name = os.path.basename(str(result.get("file_path") or ""))
        self.app.toast.show_message(f"Saved  ·  {name}", "circle-check")

    def _on_download_failed(self, kind: str, title: str, detail: str) -> None:
        self._finish_worker_state()
        self.detail.restore_controls()
        self.show_error(title, detail, kind)

    def _on_download_canceled(self) -> None:
        self._finish_worker_state()
        self.detail.set_canceled()
        self.app.toast.show_message("Download canceled", "x")

    def _finish_worker_state(self) -> None:
        self._worker = None

    def _on_worker_finished(self, w) -> None:
        if self._worker is w:
            self._worker = None
        try:
            w.deleteLater()
        except Exception:
            pass

    # ------------------------------------------------------------------
    def shutdown(self) -> None:
        w = self._worker
        if w is not None and w.isRunning():
            try:
                w.cancel()
                w.wait(5000)
            except Exception:
                pass
        th = self._fetch_thread
        if th is not None and th.isRunning():
            try:
                th.wait(1500)
            except Exception:
                pass
