"""Lucide icon set + DiS app icon.

Every glyph is a Lucide outline icon (ISC licence) rendered from the bundled
SVG bodies through QSvgRenderer at 2x device resolution and cached.
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import paths, theme
from .lucide_data import LUCIDE, VERSION as LUCIDE_VERSION

# friendly aliases -> lucide names
ALIASES = {
    "settings": "settings-2",
    "account": "user-round",
    "copy": "copy",
    "alert": "triangle-alert",
    "check": "check",
    "chevron-right": "chevron-right",
    "download": "download",
    "film": "film",
    "folder": "folder",
    "link": "link-2",
    "paste": "clipboard",
    "play": "play",
    "refresh": "refresh-cw",
    "search": "search",
    "trash": "trash-2",
    "user": "user-round",
    "audio": "music",
    "info": "info",
    "sparkle": "sparkles",
    "shield": "shield-check",
    "sun": "sun",
    "moon": "moon",
    "home": "house",
    "library": "library",
}

_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
    'fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
    'stroke-linejoin="round">{body}</svg>'
)


def _resolve(name: str) -> str:
    n = ALIASES.get(name, name)
    if n not in LUCIDE:
        n = name if name in LUCIDE else "circle-alert"
    return n


@lru_cache(maxsize=1024)
def _pix_cached(name: str, color: str, size: int, sw: str, dpr: int) -> QPixmap:
    body = LUCIDE[_resolve(name)]
    svg = _SVG.format(color=color, sw=sw, body=body).encode("utf-8")
    renderer = QSvgRenderer(svg)
    px = max(1, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(p, QRectF(0, 0, px, px))
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def pixmap(name: str, color: str = "current", size: int = 16, sw: float = 2.0, dpr: float = 2.0) -> QPixmap:
    """Render a Lucide glyph. ``color='current'`` uses the active theme foreground."""
    col = theme.c("fg") if color in ("current", "", None) else color
    return _pix_cached(name, col, int(size), f"{sw:g}", int(round(dpr)))


def icon(name: str, color: str = "current", size: int = 16, sw: float = 2.0) -> QIcon:
    return QIcon(pixmap(name, color, size, sw))


def icon_checked(name: str, off_color: str, on_color: str, size: int = 16, sw: float = 2.0,
                 disabled_color: str | None = None) -> QIcon:
    """Icon that swaps colour with the button's checked state (QIcon.State.On)."""
    ic = QIcon()
    off = pixmap(name, off_color, size, sw)
    on = pixmap(name, on_color, size, sw)
    dis = pixmap(name, disabled_color or theme.c("muted_fg"), size, sw)
    ic.addPixmap(off, QIcon.Mode.Normal, QIcon.State.Off)
    ic.addPixmap(on, QIcon.Mode.Normal, QIcon.State.On)
    ic.addPixmap(off, QIcon.Mode.Active, QIcon.State.Off)
    ic.addPixmap(on, QIcon.Mode.Active, QIcon.State.On)
    ic.addPixmap(dis, QIcon.Mode.Disabled, QIcon.State.Off)
    ic.addPixmap(dis, QIcon.Mode.Disabled, QIcon.State.On)
    ic.addPixmap(off, QIcon.Mode.Selected, QIcon.State.Off)
    ic.addPixmap(on, QIcon.Mode.Selected, QIcon.State.On)
    return ic


@lru_cache(maxsize=64)
def _logo_cached(size: int, dpr: int) -> QPixmap:
    svg_path = paths.asset_path("logo.svg")
    px = max(1, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    try:
        renderer = QSvgRenderer(svg_path.read_bytes())
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(p, QRectF(0, 0, px, px))
        p.end()
    except Exception:
        pass
    pm.setDevicePixelRatio(dpr)
    return pm


def logo_pixmap(size: int = 28, dpr: float = 2.0) -> QPixmap:
    return _logo_cached(int(size), int(round(dpr)))


def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256):
        ic.addPixmap(logo_pixmap(s, 1.0))
    return ic
