"""Reusable widgets for the DiS interface (shadcn/ui "nova" language).

Everything is drawn with the tokens from :mod:`dis_app.theme`, so switching
between the dark and light palettes recolours the whole interface.
"""

from __future__ import annotations

import math
from typing import Callable, Optional

from PySide6.QtCore import (
    Property, QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRect, QRectF,
    QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath,
    QPalette, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
    QLabel, QLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from . import icons, theme


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def repolish(w: QWidget) -> None:
    try:
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()
    except Exception:
        pass


def clear_layout(lay) -> None:
    """Remove and free every widget in a layout immediately (no stale paint)."""
    while lay.count():
        item = lay.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        else:
            sub = item.layout()
            if sub is not None:
                clear_layout(sub)


def label(text: str, obj: str = "", size: int | None = None, weight: int | None = None,
          color: str | None = None) -> QLabel:
    l = QLabel(text)
    if obj:
        l.setObjectName(obj)
    css = []
    if size:
        css.append(f"font-size: {size}px;")
    if weight:
        css.append(f"font-weight: {weight};")
    if color:
        css.append(f"color: {color};")
    if css:
        l.setStyleSheet(" ".join(css))
    return l


def hline(soft: bool = False) -> QFrame:
    f = QFrame()
    f.setObjectName("divider")
    f.setFixedHeight(1)
    f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    if soft:
        f.setStyleSheet(f"background-color: {theme.c('border_soft')}; border: none;")
    return f


def vline(soft: bool = False) -> QFrame:
    f = QFrame()
    f.setObjectName("vdivider")
    f.setFixedWidth(1)
    f.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
    if soft:
        f.setStyleSheet(f"background-color: {theme.c('border_soft')}; border: none;")
    return f


def spacer(w: int = 0, h: int = 0) -> QWidget:
    s = QWidget()
    s.setObjectName("plain")
    if w:
        s.setFixedWidth(w)
    if h:
        s.setFixedHeight(h)
    if w and h:
        s.setFixedSize(w, h)
    return s


def _button_icon(name: str, color: str, disabled_color: str | None = None, size: int = 16,
                 active_color: str | None = None, sw: float = 2.0) -> QIcon:
    ic = QIcon()
    ic.addPixmap(icons.pixmap(name, color, size, sw), QIcon.Mode.Normal, QIcon.State.Off)
    ic.addPixmap(icons.pixmap(name, active_color or color, size, sw), QIcon.Mode.Active, QIcon.State.Off)
    ic.addPixmap(icons.pixmap(name, color, size, sw), QIcon.Mode.Selected, QIcon.State.Off)
    ic.addPixmap(icons.pixmap(name, disabled_color or theme.c("muted_fg"), size, sw), QIcon.Mode.Disabled, QIcon.State.Off)
    return ic


_VARIANT_COLORS = {
    "primary": ("primary_fg", "primary_fg"),
    "secondary": ("secondary_fg", "muted_fg"),
    "outline": ("fg", "muted_fg"),
    "ghost": ("fg", "muted_fg"),
    "destructive": ("destructive", "muted_fg"),
    "link": ("link", "muted_fg"),
}

_VARIANT_ICON_ACTIVE = {
    "primary": "primary_fg",
    "secondary": "secondary_fg",
    "outline": "fg",
    "ghost": "fg",
    "destructive": "destructive",
    "link": "link",
}


def button(text: str, variant: str = "outline", icon_name: str | None = None, icon_size: int = 16,
           size: str = "md", parent: QWidget | None = None, tip: str = "") -> QPushButton:
    """Create a shadcn/variants styled button (objectName == variant)."""
    b = QPushButton(text, parent)
    b.setObjectName(variant)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    off_tok, dis_tok = _VARIANT_COLORS.get(variant, ("fg", "muted_fg"))
    on_tok = _VARIANT_ICON_ACTIVE.get(variant, off_tok)
    if icon_name:
        b.setIcon(_button_icon(icon_name, theme.c(off_tok), theme.c(dis_tok), icon_size, theme.c(on_tok)))
        b.setIconSize(QSize(icon_size, icon_size))
        b.setProperty("dis_icon", icon_name)
        b.setProperty("dis_icon_size", int(icon_size))
        b.setProperty("dis_variant", variant)
    if size == "sm":
        b.setFixedHeight(28)
        b.setStyleSheet("padding: 0 9px; font-size: 12px; border-radius: 9px;")
    elif size == "lg":
        b.setFixedHeight(36)
        b.setStyleSheet("padding: 0 14px;")
    elif size == "xl":
        b.setFixedHeight(40)
        b.setStyleSheet("padding: 0 16px;")
    elif size == "icon":
        b.setFixedSize(32, 32)
        b.setStyleSheet("padding: 0;")
    elif size == "iconSm":
        b.setFixedSize(28, 28)
        b.setStyleSheet("padding: 0;")
    else:
        b.setFixedHeight(32)
    if tip:
        b.setToolTip(tip)
    return b


def icon_button(icon_name: str, tip: str = "", variant: str = "ghostIcon", size: int = 32,
                icon_size: int = 16, icon_name2: str | None = None, parent: QWidget | None = None) -> QPushButton:
    """Square icon-only button. ``icon_name2`` (optional) is shown when checked."""
    b = QPushButton(parent)
    b.setObjectName(variant)
    b.setFixedSize(size, size)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    b.setIconSize(QSize(icon_size, icon_size))
    if variant in ("destructive", "destructiveIcon"):
        col, act, dis = theme.c("destructive"), theme.c("destructive"), theme.c("muted_fg")
    elif variant in ("outlineIcon",):
        col, act, dis = theme.c("fg"), theme.c("fg"), theme.c("muted_fg")
    else:
        col, act, dis = theme.c("muted_fg"), theme.c("fg"), theme.c("muted_fg")
    if icon_name2:
        b.setCheckable(True)
        b.setIcon(_checkable_icon(icon_name, icon_name2, col, act, dis, icon_size))
    else:
        b.setIcon(_button_icon(icon_name, col, dis, icon_size, act))
    if tip:
        b.setToolTip(tip)
    b.setProperty("dis_icon", icon_name)
    b.setProperty("dis_icon2", icon_name2 or "")
    b.setProperty("dis_icon_size", int(icon_size))
    b.setProperty("dis_variant", variant)
    return b


def refresh_button_icons(root: QWidget) -> None:
    """Re-render helper-created button icons after a theme switch."""
    try:
        buttons = root.findChildren(QPushButton)
    except Exception:
        return
    for b in buttons:
        name = b.property("dis_icon")
        variant = b.property("dis_variant")
        if not name or not variant:
            continue
        try:
            size = int(b.property("dis_icon_size") or 16)
        except Exception:
            size = 16
        name2 = b.property("dis_icon2") or ""
        if variant in ("ghostIcon", "outlineIcon", "destructiveIcon", "destructive", "winBtn", "winClose"):
            if variant == "destructiveIcon":
                col, act, dis = theme.c("destructive"), theme.c("destructive"), theme.c("muted_fg")
            elif variant == "outlineIcon":
                col, act, dis = theme.c("fg"), theme.c("fg"), theme.c("muted_fg")
            elif variant == "ghostIcon":
                col, act, dis = theme.c("muted_fg"), theme.c("fg"), theme.c("muted_fg")
            else:
                col, act, dis = theme.c("destructive"), theme.c("destructive"), theme.c("muted_fg")
            if name2:
                b.setIcon(_checkable_icon(name, name2, col, act, dis, size))
            else:
                b.setIcon(_button_icon(name, col, dis, size, act))
        else:
            off_tok, dis_tok = _VARIANT_COLORS.get(variant, ("fg", "muted_fg"))
            on_tok = _VARIANT_ICON_ACTIVE.get(variant, off_tok)
            b.setIcon(_button_icon(name, theme.c(off_tok), theme.c(dis_tok), size, theme.c(on_tok)))


def _checkable_icon(name: str, name2: str, col: str, act: str, dis: str, size: int) -> QIcon:
    ic = QIcon()
    ic.addPixmap(icons.pixmap(name, col, size), QIcon.Mode.Normal, QIcon.State.Off)
    ic.addPixmap(icons.pixmap(name, act, size), QIcon.Mode.Active, QIcon.State.Off)
    ic.addPixmap(icons.pixmap(name2, act, size), QIcon.Mode.Normal, QIcon.State.On)
    ic.addPixmap(icons.pixmap(name2, act, size), QIcon.Mode.Active, QIcon.State.On)
    ic.addPixmap(icons.pixmap(name, dis, size), QIcon.Mode.Disabled, QIcon.State.Off)
    ic.addPixmap(icons.pixmap(name2, dis, size), QIcon.Mode.Disabled, QIcon.State.On)
    return ic


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------
class Badge(QLabel):
    """shadcn Badge: variants default / secondary / outline / destructive / highlight."""

    def __init__(self, text: str = "", variant: str = "secondary", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("badge")
        self.setProperty("variant", variant)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_variant(self, variant: str) -> None:
        self.setProperty("variant", variant)
        repolish(self)


class _GradientBadge(Badge):
    """Compatibility alias: DiS quality badge (teal highlight pill)."""

    def __init__(self, text: str = "", variant: str = "highlight", parent: QWidget | None = None):
        super().__init__(text, variant, parent)


class ElidedLabel(QLabel):
    """Single-line label that elides its text with an ellipsis instead of clipping."""

    def __init__(self, text: str = "", mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._full = text or ""
        self._mode = mode
        self._color: Optional[QColor] = None
        super().setText(self._full)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(10)

    def setText(self, text: str) -> None:  # type: ignore[override]
        self._full = text or ""
        super().setText(self._full)
        self.update()

    def text(self) -> str:  # type: ignore[override]
        return self._full

    def set_color(self, color: str | QColor | None) -> None:
        self._color = theme.qcolor(color) if isinstance(color, str) else color
        self.update()

    def minimumSizeHint(self) -> QSize:
        h = super().minimumSizeHint().height()
        return QSize(24, h)

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        w = fm.horizontalAdvance(self._full) + 4
        return QSize(w, super().sizeHint().height())

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setFont(self.font())
        if self._color is not None:
            col = self._color
        else:
            col = self.palette().color(QPalette.ColorRole.WindowText)
        p.setPen(col)
        fm = QFontMetrics(self.font())
        txt = fm.elidedText(self._full, self._mode, max(0, self.width()))
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), txt)
        p.end()


class Avatar(QWidget):
    """Circular avatar with initials (or a Lucide user glyph when empty)."""

    def __init__(self, size: int = 32, text: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self._size = size
        self._text = (text or "").strip()
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_text(self, text: str) -> None:
        self._text = (text or "").strip()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(0.5, 0.5, self._size - 1, self._size - 1)
        signed = bool(self._text)
        if signed:
            p.setBrush(theme.qcolor(theme.c("highlight_tint_strong")))
            p.setPen(QPen(theme.qcolor(theme.c("highlight_border")), 1))
        else:
            p.setBrush(theme.qcolor(theme.c("row_media_bg")))
            p.setPen(QPen(theme.qcolor(theme.c("border")), 1))
        p.drawEllipse(r)
        if signed:
            letter = self._text[0].upper()
            f = theme.font(max(11, int(self._size * 0.42)), 600)
            p.setFont(f)
            p.setPen(theme.qcolor(theme.c("teal_text")))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), letter)
        else:
            ic = icons.pixmap("user-round", theme.c("muted_fg"), int(self._size * 0.5))
            p.drawPixmap(int((self._size - ic.width() / ic.devicePixelRatio()) / 2),
                         int((self._size - ic.height() / ic.devicePixelRatio()) / 2), ic)
        p.end()


class ToggleSwitch(QAbstractButton):
    """shadcn Switch (36 × 20) with animated thumb."""

    def __init__(self, parent: QWidget | None = None, checked: bool = False):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(36, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(130)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, v: float) -> None:
        self._offset = float(v)
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        return QSize(36, 20)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if not self.isEnabled():
            p.setOpacity(0.5)
        w, h = self.width(), self.height()
        track_on = theme.qcolor(theme.c("primary"))
        track_off = theme.qcolor(theme.c("input")) if theme.is_dark() else theme.qcolor("#E5E5E5")
        # blend between off/on for smooth colour while moving
        col = QColor(
            int(track_off.red() + (track_on.red() - track_off.red()) * self._offset),
            int(track_off.green() + (track_on.green() - track_off.green()) * self._offset),
            int(track_off.blue() + (track_on.blue() - track_off.blue()) * self._offset),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        thumb_d = h - 4
        x = 2 + (w - h) * self._offset
        if theme.is_dark():
            thumb_off = theme.qcolor(theme.c("foreground"))
            thumb_on = theme.qcolor(theme.c("primary_foreground"))
        else:
            thumb_off = theme.qcolor(theme.c("background"))
            thumb_on = theme.qcolor(theme.c("primary_foreground"))
        thumb = QColor(
            int(thumb_off.red() + (thumb_on.red() - thumb_off.red()) * self._offset),
            int(thumb_off.green() + (thumb_on.green() - thumb_off.green()) * self._offset),
            int(thumb_off.blue() + (thumb_on.blue() - thumb_off.blue()) * self._offset),
        )
        p.setBrush(thumb)
        p.drawEllipse(QRectF(x, 2, thumb_d, thumb_d))
        p.end()


class Spinner(QWidget):
    """Small circular loading spinner (call start()/stop())."""

    def __init__(self, size: int = 16, color: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self._size = size
        self._color = color
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        self.show()

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    def _tick(self) -> None:
        self._angle = (self._angle + 7) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen_w = max(1.6, self._size * 0.13)
        rect = QRectF(pen_w / 2 + 0.5, pen_w / 2 + 0.5, self._size - pen_w - 1, self._size - pen_w - 1)
        col = theme.qcolor(self._color or theme.c("muted_fg"))
        track = QColor(col)
        track.setAlpha(60)
        pen = QPen(track, pen_w)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(rect)
        arc = QColor(col)
        pen = QPen(arc, pen_w)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, int(-self._angle * 16), int(-100 * 16))
        p.end()


class ProgressBar(QWidget):
    """shadcn Progress (thin rounded track) + indeterminate sweep."""

    def __init__(self, height: int = 6, parent: QWidget | None = None):
        super().__init__(parent)
        self._h = height
        self._value = 0.0
        self._indeterminate = False
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def value(self) -> float:
        return self._value

    def set_pct(self, pct: float) -> None:
        self._value = max(0.0, min(100.0, float(pct)))
        self.update()

    def set_indeterminate(self, on: bool) -> None:
        on = bool(on)
        if on == self._indeterminate:
            return
        self._indeterminate = on
        if on:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.012) % 1.0
        self.update()

    def hideEvent(self, e) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(e)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        r = h / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.qcolor(theme.c("track")))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        p.setBrush(theme.qcolor(theme.c("link")))
        if self._indeterminate:
            bar_w = max(h * 2.0, w * 0.34)
            travel = w + bar_w
            x = -bar_w + travel * self._phase
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, w, h), r, r)
            p.setClipPath(clip)
            p.drawRoundedRect(QRectF(x, 0, bar_w, h), r, r)
            p.restore()
        elif self._value > 0:
            bw = max(h, w * self._value / 100.0)
            p.drawRoundedRect(QRectF(0, 0, bw, h), r, r)
        p.end()


# ---------------------------------------------------------------------------
# buttons / navigation
# ---------------------------------------------------------------------------
class IconBtn(QPushButton):
    """Icon-only button (kept as a class for the previous API)."""

    def __init__(self, icon_name: str, tip: str = "", size: int = 32, icon_size: int = 16,
                 variant: str = "ghostIcon", parent: QWidget | None = None):
        super().__init__(parent)
        self._icon_name = icon_name
        self._icon_size = icon_size
        self.setObjectName(variant)
        self.setFixedSize(size, size)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        col = theme.c("muted_fg") if variant == "ghostIcon" else theme.c("fg")
        act = theme.c("fg")
        if variant in ("destructive", "destructiveIcon"):
            col = act = theme.c("destructive")
        self.setIcon(_button_icon(icon_name, col, theme.c("muted_fg"), icon_size, act))
        if tip:
            self.setToolTip(tip)


class TitleBar(QWidget):
    """Custom window chrome: brand crumb + drag area + minimise/maximise/close."""

    def __init__(self, parent: QWidget, crumb: str = "Home"):
        super().__init__(parent)
        self.setFixedHeight(46)
        self._drag_offset: Optional[QPoint] = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 6, 8, 0)
        lay.setSpacing(8)
        self.mark = QLabel()
        self.mark.setPixmap(icons.logo_pixmap(20, 2.0))
        self.mark.setFixedSize(20, 20)
        lay.addWidget(self.mark)
        self.brand = QLabel("DiS")
        self.brand.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        lay.addWidget(self.brand)
        self.sep = QLabel("/")
        self.sep.setStyleSheet(f"font-size: 13px; color: {theme.c('muted_fg')}; padding: 0 2px;")
        lay.addWidget(self.sep)
        self.crumb = QLabel(crumb)
        self.crumb.setObjectName("topCrumb")
        lay.addWidget(self.crumb)
        lay.addStretch(1)
        self.btn_min = QPushButton()
        self.btn_max = QPushButton()
        self.btn_close = QPushButton()
        for b in (self.btn_min, self.btn_max, self.btn_close):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setIconSize(QSize(15, 15))
            b.setFixedSize(30, 30)
        self.btn_min.setObjectName("winBtn")
        self.btn_max.setObjectName("winBtn")
        self.btn_close.setObjectName("winClose")
        self.btn_min.setIcon(_button_icon("minus", theme.c("muted_fg"), theme.c("muted_fg"), 15, theme.c("fg")))
        self.btn_max.setIcon(_button_icon("square", theme.c("muted_fg"), theme.c("muted_fg"), 14, theme.c("fg")))
        self.btn_close.setIcon(_button_icon("x", theme.c("muted_fg"), theme.c("muted_fg"), 16, theme.c("fg")))
        self.btn_min.setToolTip("Minimize")
        self.btn_max.setToolTip("Maximize")
        self.btn_close.setToolTip("Close")
        self.btn_min.clicked.connect(lambda: self.window().showMinimized())
        self.btn_max.clicked.connect(self.toggle_max)
        self.btn_close.clicked.connect(lambda: self.window().close())
        lay.addWidget(self.btn_min)
        lay.addWidget(self.btn_max)
        lay.addWidget(self.btn_close)

    def set_page(self, text: str) -> None:
        self.crumb.setText(text)

    def set_maximized(self, on: bool) -> None:
        self.btn_max.setIcon(_button_icon("copy" if on else "square", theme.c("muted_fg"), theme.c("muted_fg"),
                                          14, theme.c("fg")))
        self.btn_max.setToolTip("Restore" if on else "Maximize")

    def on_theme_changed(self) -> None:
        mf = theme.c("muted_fg")
        fg = theme.c("fg")
        self.mark.setPixmap(icons.logo_pixmap(20, 2.0))
        self.brand.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {fg};")
        self.sep.setStyleSheet(f"font-size: 13px; color: {mf}; padding: 0 2px;")
        self.btn_min.setIcon(_button_icon("minus", mf, mf, 15, fg))
        self.btn_max.setIcon(_button_icon("copy" if self.window().isMaximized() else "square", mf, mf, 14, fg))
        self.btn_close.setIcon(_button_icon("x", mf, mf, 16, fg))

    def toggle_max(self) -> None:
        w = self.window()
        if w.isMaximized():
            w.showNormal()
        else:
            w.showMaximized()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            if win.isMaximized():
                self._drag_offset = None
            else:
                self._drag_offset = event.globalPosition().toPoint() - win.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            win = self.window()
            if not win.isMaximized():
                win.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_max()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class AccountButton(QFrame):
    """Sidebar footer card summarising the local YouTube session."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("accountBtn")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 7, 8, 7)
        lay.setSpacing(9)
        self.avatar = Avatar(30)
        lay.addWidget(self.avatar)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.email = ElidedLabel("Not signed in")
        self.email.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {theme.c('fg')};")
        self.email.setMinimumWidth(90)
        self.email.setMaximumWidth(140)
        self.sub = QLabel("Connect a session")
        self.sub.setStyleSheet(f"font-size: 11px; color: {theme.c('muted_fg')};")
        col.addWidget(self.email)
        col.addWidget(self.sub)
        lay.addLayout(col, 1)
        self.chev = QLabel()
        self.chev.setPixmap(icons.pixmap("chevron-right", theme.c("muted_fg"), 14))
        self.chev.setFixedSize(14, 14)
        lay.addWidget(self.chev)
        self.setToolTip("Account settings")

    def set_account(self, email: str | None, signed_in: bool = False) -> None:
        if email:
            self.avatar.set_text(email)
            self.email.setText(email)
            self.sub.setText("Signed in · local session")
        elif signed_in:
            self.avatar.set_text("")
            self.email.setText("YouTube session")
            self.sub.setText("Signed in · local cookies")
        else:
            self.avatar.set_text("")
            self.email.setText("Not signed in")
            self.sub.setText("Open account settings")
        self.avatar.update()

    def refresh_theme(self) -> None:
        try:
            self.chev.setPixmap(icons.pixmap("chevron-right", theme.c("muted_fg"), 14))
            self.email.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {theme.c('fg')};")
            self.sub.setStyleSheet(f"font-size: 11px; color: {theme.c('muted_fg')};")
        except Exception:
            pass
        self.avatar.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class NavRail(QFrame):
    """Left navigation sidebar (shadcn sidebar tokens: bg-sidebar, accent items)."""

    navigate = Signal(str)
    account_clicked = Signal()

    _ITEMS = [
        ("section", "Workspace", ""),
        ("home", "Home", "house"),
        ("library", "Library", "library"),
        ("gap", "", ""),
        ("section", "System", ""),
        ("settings", "Settings", "settings-2"),
        ("about", "About", "info"),
    ]

    def __init__(self, app=None, parent: QWidget | None = None):
        super().__init__(parent)
        self.app = app
        self._active = "home"
        self.btns: dict[str, QPushButton] = {}
        self._theme_cb = None
        self.setFixedWidth(244)
        self.setObjectName("navRail")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 16, 12, 14)
        lay.setSpacing(0)

        # brand
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 0)
        brand.setSpacing(10)
        self.logo = QLabel()
        self.logo.setPixmap(icons.logo_pixmap(32, 2.0))
        self.logo.setFixedSize(32, 32)
        brand.addWidget(self.logo)
        bcol = QVBoxLayout()
        bcol.setContentsMargins(0, 0, 0, 0)
        bcol.setSpacing(0)
        bname = QLabel("DiS")
        bname.setObjectName("brandName")
        bsub = QLabel("Free · local · unlimited")
        bsub.setObjectName("brandSub")
        bcol.addWidget(bname)
        bcol.addWidget(bsub)
        brand.addLayout(bcol)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(22)

        for key, text, icon_name in self._ITEMS:
            if key == "section":
                g = label(text.upper(), "groupLabel")
                g.setContentsMargins(8, 4, 0, 6)
                lay.addWidget(g)
            elif key == "gap":
                lay.addSpacing(18)
            else:
                self._add_nav(lay, key, icon_name, text)
                if key in ("home", "settings"):
                    lay.addSpacing(2)
        lay.addStretch(1)

        self.account = AccountButton()
        self.account.clicked.connect(self.account_clicked.emit)
        lay.addWidget(self.account)
        lay.addSpacing(10)
        foot = QHBoxLayout()
        foot.setContentsMargins(6, 0, 4, 0)
        foot.setSpacing(6)
        self.foot_icon = QLabel()
        self.foot_icon.setPixmap(icons.pixmap("shield-check", theme.c("muted_fg"), 13))
        self.foot_icon.setFixedSize(13, 13)
        foot.addWidget(self.foot_icon)
        self.foot_lbl = QLabel("Private & local · no tracking")
        self.foot_lbl.setStyleSheet(f"font-size: 11px; color: {theme.c('muted_fg')};")
        foot.addWidget(self.foot_lbl)
        foot.addStretch(1)
        lay.addLayout(foot)

    def _add_nav(self, lay: QVBoxLayout, key: str, icon_name: str, text: str) -> None:
        b = QPushButton("   " + text)
        b.setObjectName("navBtn")
        b.setCheckable(True)
        b.setAutoExclusive(False)
        b.setFixedHeight(36)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setIconSize(QSize(16, 16))
        b.setIcon(icons.icon_checked(icon_name, theme.c("muted_fg"), theme.c("highlight"), 16, 2.0))
        b.clicked.connect(lambda _=False, k=key: self._click(k))
        lay.addWidget(b)
        self.btns[key] = b

    def _click(self, key: str) -> None:
        # re-clicking a checked radio-style button must keep it checked
        self.set_active(key)
        self.navigate.emit(key)

    def set_theme_changed(self, cb) -> None:
        self._theme_cb = cb

    def set_active(self, key: str) -> None:
        self._active = key
        for k, b in self.btns.items():
            b.setChecked(k == key)

    def set_account(self, email: str | None, signed_in: bool = False) -> None:
        self.account.set_account(email, signed_in)

    def on_theme_changed(self) -> None:
        self.logo.setPixmap(icons.logo_pixmap(32, 2.0))
        self.account.refresh_theme()
        self.foot_icon.setPixmap(icons.pixmap("shield-check", theme.c("muted_fg"), 13))
        self.foot_lbl.setStyleSheet(f"font-size: 11px; color: {theme.c('muted_fg')};")
        new_btns: dict[str, QPushButton] = {}
        for key, text, icon_name in self._ITEMS:
            if key in ("section", "gap"):
                continue
            b = self.btns.get(key)
            if b is not None:
                b.setIcon(icons.icon_checked(icon_name, theme.c("muted_fg"), theme.c("highlight"), 16, 2.0))
                b.setChecked(key == self._active)
                new_btns[key] = b
        self.btns = new_btns
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), theme.qcolor(theme.c("sidebar")))
        p.setPen(QPen(theme.qcolor(theme.c("sidebar_border")), 1))
        p.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
        p.end()


class Segmented(QFrame):
    """shadcn Tabs (default variant) — pill group with an active segment."""

    changed = Signal(str)

    def __init__(self, parent: QWidget | None = None, expand: bool = True):
        super().__init__(parent)
        self.setObjectName("segmented")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(3, 3, 3, 3)
        self._lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._btns: list[tuple[str, QPushButton]] = []
        self._icons: dict[str, str] = {}
        self._keys: list[str] = []
        self._expand = expand
        self.setFixedHeight(36)

    def add_item(self, key: str, text: str, icon_name: str | None = None) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("segBtn")
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setFixedHeight(28)
        if icon_name:
            b.setIconSize(QSize(15, 15))
            b.setIcon(icons.icon_checked(icon_name, theme.c("muted_fg"), theme.c("fg"), 15, 2.0))
            self._icons[key] = icon_name
        if self._expand:
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        else:
            b.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
            b.setStyleSheet("padding: 0 12px;")
        idx = len(self._btn_list()) if False else len(self._keys)
        self._keys.append(key)
        self._btns.append((key, b))
        self._group.addButton(b, idx)
        self._lay.addWidget(b, 1 if self._expand else 0)
        b.clicked.connect(lambda _=False, k=key: self._on_click(k))
        if idx == 0:
            b.setChecked(True)
        return b

    def _btn_list(self):
        return self._btns

    def _on_click(self, key: str) -> None:
        self.changed.emit(key)

    def current(self) -> str:
        for key, b in self._btns:
            if b.isChecked():
                return key
        return self._keys[0] if self._keys else ""

    def set_current(self, key: str, emit: bool = False) -> None:
        for k, b in self._btns:
            if k == key:
                b.setChecked(True)
                if emit:
                    self.changed.emit(key)
                return

    def _select(self, key: str, emit: bool = True) -> None:
        """Programmatic selection (used by keyboard shortcuts and tests)."""
        self.set_current(key, emit=emit)

    def refresh_theme(self) -> None:
        for key, b in self._btns:
            ic = self._icons.get(key)
            if ic:
                b.setIcon(icons.icon_checked(ic, theme.c("muted_fg"), theme.c("fg"), 15, 2.0))

    def button(self, key: str) -> Optional[QPushButton]:
        for k, b in self._btns:
            if k == key:
                return b
        return None

    def setEnabled(self, on: bool) -> None:  # noqa: N802
        super().setEnabled(on)
        for _, b in self._btns:
            b.setEnabled(on)


# ---------------------------------------------------------------------------
# cards & rows
# ---------------------------------------------------------------------------
class CoverLabel(QWidget):
    """Rounded thumbnail (or a themed placeholder with a Lucide glyph)."""

    def __init__(self, w: int = 160, h: int = 90, radius: int = 10, has_image: bool = False,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._w, self._h, self._radius = int(w), int(h), int(radius)
        self._pm: Optional[QPixmap] = None
        self._icon = "film"
        self._has_image = has_image
        self.setFixedSize(self._w, self._h)

    def set_icon(self, name: str) -> None:
        self._icon = name or "film"
        self.update()

    def set_image(self, path: str | None) -> None:
        self._pm = None
        if path:
            try:
                pm = QPixmap(str(path))
                if not pm.isNull():
                    self._pm = pm
            except Exception:
                self._pm = None
        self.update()

    def has_image(self) -> bool:
        return self._pm is not None and not self._pm.isNull()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        r = QRectF(0.5, 0.5, self._w - 1, self._h - 1)
        path = QPainterPath()
        path.addRoundedRect(r, self._radius, self._radius)
        p.setClipPath(path)
        if self.has_image():
            pm = self._pm
            pw, ph = pm.width(), pm.height()
            scale = max(self._w / max(1, pw), self._h / max(1, ph))
            sw, sh = pw * scale, ph * scale
            target = QRectF((self._w - sw) / 2, (self._h - sh) / 2, sw, sh)
            p.drawPixmap(target, pm, QRectF(0, 0, pw, ph))
        else:
            p.fillRect(self.rect(), theme.qcolor(theme.c("cover_bg")))
            isz = max(18, min(34, int(min(self._w, self._h) * 0.34)))
            ic = icons.pixmap(self._icon, theme.c("cover_fg"), isz)
            p.drawPixmap(int((self._w - isz) / 2), int((self._h - isz) / 2), ic)
        p.setClipping(False)
        p.setPen(QPen(theme.qcolor(theme.c("border_soft")), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, self._radius, self._radius)
        p.end()


class QualityRow(QFrame):
    """Selectable format row: media tile + title/sub + optional badge + check."""

    clicked = Signal()

    def __init__(self, opt, icon_name: str = "film", parent: QWidget | None = None):
        super().__init__(parent)
        self.opt = opt
        self._selected = False
        self.setObjectName("qualityRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFixedHeight(56)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)

        self.media = QFrame()
        self.media.setFixedSize(36, 36)
        self.media.setStyleSheet(f"background-color: {theme.c('row_media_bg')}; border-radius: 10px; border: none;")
        ml = QHBoxLayout(self.media)
        ml.setContentsMargins(0, 0, 0, 0)
        self.media_icon_lbl = QLabel()
        self.media_icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.media_icon_lbl.setPixmap(icons.pixmap(icon_name, theme.c("row_media_fg"), 16))
        ml.addWidget(self.media_icon_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.media)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        self.title_lbl = QLabel(opt.title)
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.c('fg')};")
        self.sub_lbl = ElidedLabel(opt.sub)
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {theme.c('muted_fg')};")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        lay.addLayout(col, 1)

        self.badge_lbl: Optional[Badge] = None
        if opt.badge:
            self.badge_lbl = Badge(opt.badge, "highlight")
            lay.addWidget(self.badge_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        self.check = QLabel()
        self.check.setFixedSize(16, 16)
        self.check.setPixmap(icons.pixmap("check", theme.c("link"), 16, 2.4))
        self.check.setVisible(False)
        lay.addWidget(self.check, 0, Qt.AlignmentFlag.AlignVCenter)

    @property
    def is_selected(self) -> bool:
        return self._selected

    def set_selected(self, on: bool) -> None:
        on = bool(on)
        if on == self._selected:
            return
        self._selected = on
        self.setProperty("selected", on)
        self.check.setVisible(on)
        bg = theme.c("row_media_bg_on") if on else theme.c("row_media_bg")
        self.media.setStyleSheet(f"background-color: {bg}; border-radius: 10px; border: none;")
        name = "music" if getattr(self.opt, "kind", "") == "audio" else "film"
        fg = theme.c("teal_text") if on else theme.c("row_media_fg")
        self.media_icon_lbl.setPixmap(icons.pixmap(name, fg, 16))
        repolish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.isEnabled():
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)


class EmptyState(QWidget):
    """Centered empty state: muted icon tile, title and description."""

    def __init__(self, icon_name: str, title: str, desc: str, parent: QWidget | None = None,
                 min_height: int = 260):
        super().__init__(parent)
        self.setObjectName("plain")
        self.setMinimumHeight(min_height)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 36, 24, 36)
        lay.setSpacing(0)
        lay.addStretch(1)
        tile = QFrame()
        tile.setObjectName("infoTile")
        tile.setFixedSize(48, 48)
        tl = QHBoxLayout(tile)
        tl.setContentsMargins(0, 0, 0, 0)
        ic = QLabel()
        ic.setPixmap(icons.pixmap(icon_name, theme.c("muted_fg"), 22))
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tl.addWidget(ic, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(tile, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(14)
        t = QLabel(title)
        t.setObjectName("sectionTitle")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        lay.addSpacing(4)
        d = QLabel(desc)
        d.setObjectName("muted")
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setWordWrap(True)
        d.setMaximumWidth(440)
        lay.addWidget(d, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(6)
        lay.addStretch(1)


class Toast(QFrame):
    """Bottom-center floating notification (shadcn Sonner-like pill)."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 18, 0)
        lay.setSpacing(9)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.icon_lbl)
        self.msg = QLabel("")
        self.msg.setObjectName("toastMsg")
        lay.addWidget(self.msg)
        self._last_icon = "check"
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._shadow = None
        try:
            eff = QGraphicsDropShadowEffect(self)
            eff.setBlurRadius(34)
            eff.setOffset(0, 10)
            eff.setColor(QColor(0, 0, 0, int(theme.c("toast_shadow_alpha"))))
            self.setGraphicsEffect(eff)
            self._shadow = eff
        except Exception:
            pass
        self.hide()

    def on_theme_changed(self) -> None:
        if self._shadow is not None:
            try:
                self._shadow.setColor(QColor(0, 0, 0, int(theme.c("toast_shadow_alpha"))))
            except Exception:
                pass
        try:
            self.icon_lbl.setPixmap(icons.pixmap(self._last_icon, theme.c("link"), 16, 2.2))
        except Exception:
            pass
        self.style().unpolish(self)
        self.style().polish(self)
        self.msg.style().unpolish(self.msg)
        self.msg.style().polish(self.msg)
        self.update()

    def show_message(self, text: str, icon: str = "check") -> None:
        self._last_icon = icon
        self.msg.setText(text)
        self.icon_lbl.setPixmap(icons.pixmap(icon, theme.c("link"), 16, 2.2))
        self.setFixedHeight(44)
        self.adjustSize()
        w = max(200, min(520, self.sizeHint().width() + 8))
        self.setFixedSize(w, 44)
        self.reposition()
        self.raise_()
        self.show()
        self._timer.start(2600)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if not parent:
            return
        x = max(12, (parent.width() - self.width()) // 2)
        y = max(12, parent.height() - self.height() - 26)
        self.move(x, y)


# ---------------------------------------------------------------------------
# flow layout (wrapping rows, used for metadata chips)
# ---------------------------------------------------------------------------
class FlowLayout(QLayout):
    def __init__(self, parent=None, margin: int = 0, h_spacing: int = 8, v_spacing: int = 8):
        super().__init__(parent)
        self._items = []
        self._h = int(h_spacing)
        self._v = int(v_spacing)
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y = eff.x(), eff.y()
        line_h = 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._h
            if next_x - self._h > eff.right() and line_h > 0:
                x = eff.x()
                y += line_h + self._v
                next_x = x + hint.width() + self._h
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_h = max(line_h, hint.height())
        return y + line_h + m.bottom() - rect.y()
