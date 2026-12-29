"""DiS design system — shadcn/ui preset ``b56mLA`` (nova · neutral · teal · lucide · Inter).

Tokens are the exact OKLCH values of the preset converted to sRGB:
base colour ``neutral``, theme ``teal``, radius ``0.625rem``, style ``nova``,
icon library ``lucide`` and font ``Inter``.

Everything in the interface is generated from :func:`tokens` so the whole app
can switch between the dark and light palettes without leftovers.
"""

from __future__ import annotations

import re
import string
from pathlib import Path
from typing import Optional

from PySide6.QtGui import QColor, QFont

PRESET_CODE = "b56mLA"
PRESET_META = {
    "style": "nova",
    "baseColor": "neutral",
    "theme": "teal",
    "iconLibrary": "lucide",
    "font": "Inter",
    "radius": "0.625rem",
    "version": "4.23.0",
}

# ---------------------------------------------------------------------------
# shadcn/ui tokens (exact sRGB conversions of the theme's OKLCH variables)
# ---------------------------------------------------------------------------
DARK = {
    "background": "#0A0A0A",
    "foreground": "#FAFAFA",
    "card": "#171717",
    "card_foreground": "#FAFAFA",
    "popover": "#171717",
    "popover_foreground": "#FAFAFA",
    "primary": "#005F5A",
    "primary_foreground": "#F0FDFA",
    "secondary": "#27272A",
    "secondary_foreground": "#FAFAFA",
    "muted": "#262626",
    "muted_foreground": "#A1A1A1",
    "accent": "#262626",
    "accent_foreground": "#FAFAFA",
    "destructive": "#FF6467",
    "border": "rgba(255, 255, 255, 0.10)",
    "input": "rgba(255, 255, 255, 0.15)",
    "ring": "#737373",
    # teal sidebar tokens
    "sidebar": "#171717",
    "sidebar_foreground": "#FAFAFA",
    "highlight": "#00BBA7",          # sidebar-primary (teal-500)
    "highlight_fg": "#022F2E",       # sidebar-primary-foreground
    "sidebar_accent": "#262626",
    "sidebar_border": "rgba(255, 255, 255, 0.10)",
    # charts (teal scale)
    "chart_1": "#46ECD5",
    "chart_2": "#00BBA7",
    "chart_3": "#009689",
    "chart_4": "#00786F",
    "chart_5": "#005F5A",
    "danger_foreground": "#FAFAFA",
}

LIGHT = {
    "background": "#FFFFFF",
    "foreground": "#0A0A0A",
    "card": "#FFFFFF",
    "card_foreground": "#0A0A0A",
    "popover": "#FFFFFF",
    "popover_foreground": "#0A0A0A",
    "primary": "#00786F",
    "primary_foreground": "#F0FDFA",
    "secondary": "#F4F4F5",
    "secondary_foreground": "#18181B",
    "muted": "#F5F5F5",
    "muted_foreground": "#737373",
    "accent": "#F5F5F5",
    "accent_foreground": "#171717",
    "destructive": "#E7000B",
    "border": "#E5E5E5",
    "input": "#E5E5E5",
    "ring": "#A1A1A1",
    "sidebar": "#FAFAFA",
    "sidebar_foreground": "#0A0A0A",
    "highlight": "#009689",          # sidebar-primary (teal-600)
    "highlight_fg": "#F0FDFA",
    "sidebar_accent": "#EFEFEF",
    "sidebar_border": "#E5E5E5",
    "chart_1": "#46ECD5",
    "chart_2": "#00BBA7",
    "chart_3": "#009689",
    "chart_4": "#00786F",
    "chart_5": "#005F5A",
    "danger_foreground": "#FAFAFA",
}

MODES = ("dark", "light")
_mode = "dark"

# ---------------------------------------------------------------------------
# colour helpers
# ---------------------------------------------------------------------------
_RGBA_RE = re.compile(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)")


def _rgb_of(value: str) -> tuple[int, int, int]:
    v = (value or "").strip()
    m = _RGBA_RE.fullmatch(v)
    if m:
        return int(float(m.group(1))), int(float(m.group(2))), int(float(m.group(3)))
    if v.startswith("#"):
        h = v[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) >= 6:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    try:
        c = QColor(v)
        return c.red(), c.green(), c.blue()
    except Exception:
        return 0, 0, 0


def _alpha_of(value: str) -> float:
    v = (value or "").strip()
    m = _RGBA_RE.fullmatch(v)
    if m:
        return float(m.group(4)) if m.group(4) is not None else 1.0
    if v.lower() == "transparent" or v == "":
        return 0.0
    return 1.0


def to_hex(r: int, g: int, b: int) -> str:
    return "#%02X%02X%02X" % (max(0, min(255, int(round(r)))), max(0, min(255, int(round(g)))), max(0, min(255, int(round(b)))))


def rgba(value: str, alpha: float) -> str:
    """CSS rgba() string for a hex/rgba colour with a new alpha."""
    r, g, b = _rgb_of(value)
    return f"rgba({r}, {g}, {b}, {max(0.0, min(1.0, float(alpha))):.3f})"


def alpha(value: str, extra: float = 1.0) -> str:
    return rgba(value, _alpha_of(value) * extra)


def mix(a: str, b: str, t: float) -> str:
    """Blend colour ``a`` toward ``b`` by ``t`` (0..1) in sRGB."""
    ar, ag, ab = _rgb_of(a)
    br, bg_, bb = _rgb_of(b)
    t = max(0.0, min(1.0, t))
    return to_hex(ar + (br - ar) * t, ag + (bg_ - ag) * t, ab + (bb - ab) * t)


def qcolor(value: str) -> QColor:
    v = (value or "").strip()
    m = _RGBA_RE.fullmatch(v)
    if m:
        c = QColor(int(float(m.group(1))), int(float(m.group(2))), int(float(m.group(3))))
        a = float(m.group(4)) if m.group(4) is not None else 1.0
        c.setAlpha(max(0, min(255, int(round(a * 255)))))
        return c
    if v.lower() == "transparent":
        return QColor(0, 0, 0, 0)
    return QColor(v)


def is_dark() -> bool:
    return _mode == "dark"


def mode() -> str:
    return _mode


def normalize_mode(value: Optional[str]) -> str:
    v = (value or "").strip().lower()
    return v if v in MODES else "dark"


def set_mode(value: str) -> str:
    global _mode
    _mode = normalize_mode(value)
    return _mode


def palette() -> dict[str, str]:
    return dict(DARK if _mode == "dark" else LIGHT)


def tokens() -> dict[str, str]:
    """All colours used across the UI for the active mode."""
    d = _mode == "dark"
    p = palette()
    hl = p["highlight"]
    destr = p["destructive"]
    t: dict[str, str] = dict(p)
    # aliases
    t.update({
        "bg": p["background"],
        "fg": p["foreground"],
        "muted_fg": p["muted_foreground"],
        "primary_fg": p["primary_foreground"],
        "secondary_fg": p["secondary_foreground"],
        "popover_fg": p["popover_foreground"],
        "card_fg": p["card_foreground"],
        "accent_fg": p["accent_foreground"],
        "sidebar_fg": p["sidebar_foreground"],
        "highlight_soft": rgba(hl, 0.13 if d else 0.09),
        "highlight_tint": rgba(hl, 0.10 if d else 0.07),
        "highlight_tint_strong": rgba(hl, 0.18 if d else 0.12),
        "highlight_border": rgba(hl, 0.40 if d else 0.32),
        "link": hl if d else p["primary"],
        "teal_text": p["chart_1"] if d else p["primary"],
        "input_bg": rgba("#FFFFFF", 0.045) if d else "#FFFFFF",
        "border_soft": rgba("#FFFFFF", 0.06) if d else "#EFEFEF",
        "border_hi": rgba("#FFFFFF", 0.16) if d else "#D4D4D8",
        "primary_hover": mix(p["primary"], p["background"], 0.18),
        "primary_pressed": mix(p["primary"], p["background"], 0.32),
        "primary_disabled_bg": mix(p["primary"], p["background"], 0.55),
        "primary_disabled_fg": mix(p["primary_foreground"], p["primary"], 0.45),
        "secondary_hover": mix(p["secondary"], p["foreground"], 0.05),
        "secondary_pressed": mix(p["secondary"], p["foreground"], 0.09),
        "outline_bg": rgba("#FFFFFF", 0.045) if d else p["background"],
        "outline_hover": rgba("#FFFFFF", 0.085) if d else p["muted"],
        "outline_pressed": rgba("#FFFFFF", 0.11) if d else "#EAEAEB",
        "ghost_hover": rgba("#FFFFFF", 0.06) if d else p["muted"],
        "ghost_pressed": rgba("#FFFFFF", 0.09) if d else "#EAEAEB",
        "hover": rgba("#FFFFFF", 0.06) if d else p["muted"],
        "hover_soft": rgba("#FFFFFF", 0.035) if d else rgba("#000000", 0.03),
        "row_hover": rgba("#FFFFFF", 0.04) if d else rgba("#000000", 0.03),
        "row_media_bg": rgba("#FFFFFF", 0.06) if d else p["muted"],
        "row_media_bg_on": rgba(hl, 0.16 if d else 0.12),
        "row_media_fg": p["muted_foreground"],
        "selected_border": rgba("#FFFFFF", 0.10) if d else p["border"],
        "card_hover": mix(p["card"], "#FFFFFF", 0.035) if d else "#FAFAFA",
        "destructive_bg": rgba(destr, 0.20 if d else 0.10),
        "destructive_hover": rgba(destr, 0.30 if d else 0.18),
        "destructive_pressed": rgba(destr, 0.38 if d else 0.24),
        "destructive_soft": rgba(destr, 0.12 if d else 0.08),
        "destructive_border": rgba(destr, 0.38 if d else 0.30),
        "destructive_desc": rgba(destr, 0.88 if d else 0.92),
        "destructive_fg": p["danger_foreground"],
        "seg_active_bg": rgba("#FFFFFF", 0.075) if d else "#FFFFFF",
        "seg_active_border": rgba("#FFFFFF", 0.15) if d else "#E4E4E7",
        "seg_hover": rgba("#FFFFFF", 0.04) if d else rgba("#000000", 0.03),
        "track": p["muted"],
        "scrollbar": rgba("#FFFFFF", 0.16) if d else rgba("#000000", 0.18),
        "scrollbar_hover": rgba("#FFFFFF", 0.28) if d else rgba("#000000", 0.32),
        "cover_bg": mix(p["card"], "#FFFFFF", 0.055) if d else p["muted"],
        "cover_fg": p["muted_foreground"],
        "placeholder": p["muted_foreground"],
        "window_border": rgba("#FFFFFF", 0.14) if d else rgba("#000000", 0.14),
        "toast_shadow_alpha": "110" if d else "48",
        "on_teal": p["highlight_fg"],
        "danger_on_soft": destr if d else "#B0000A",
    })
    # light-mode contrast adjustments for soft red text
    if not d:
        t["destructive_desc"] = "#B0000A"
        t["row_media_fg"] = p["muted_foreground"]
        t["placeholder"] = p["muted_foreground"]
    return t


def c(name: str) -> str:
    """Shortcut: current token or palette entry."""
    return tokens().get(name, name)


# ---------------------------------------------------------------------------
# fonts
# ---------------------------------------------------------------------------
_fonts_ready = False
_WEIGHTS = {
    400: QFont.Weight.Normal,
    500: QFont.Weight.Medium,
    600: QFont.Weight.DemiBold,
    700: QFont.Weight.Bold,
}


def ensure_fonts() -> None:
    """Register the bundled Inter faces (once per process)."""
    global _fonts_ready
    if _fonts_ready:
        return
    _fonts_ready = True
    try:
        from PySide6.QtGui import QFontDatabase
        from . import paths
        families = set(QFontDatabase.families())
        if "Inter" in families:
            return
        for name in ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf", "Inter-Bold.ttf"):
            fp = paths.asset_path("fonts", name)
            if fp.exists():
                QFontDatabase.addApplicationFont(str(fp))
    except Exception:
        pass


def font(px: int, weight: int = 400, family: str = "Inter") -> QFont:
    f = QFont(family)
    f.setPixelSize(int(px))
    f.setWeight(_WEIGHTS.get(int(weight), QFont.Weight.Normal))
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return f


def app_font() -> QFont:
    ensure_fonts()
    f = QFont("Inter")
    f.setPixelSize(13)
    f.setWeight(QFont.Weight.Normal)
    return f


# ---------------------------------------------------------------------------
# stylesheet (QSS)
# ---------------------------------------------------------------------------
_QSS = string.Template("""
/* ---------- base ---------- */
QWidget {
    color: $fg;
    font-family: "Inter";
    font-size: 13px;
}
QMainWindow, QDialog { background: transparent; }
QLabel { background: transparent; color: $fg; font-size: 13px; }

/* ---------- typography ---------- */
QLabel#h1 { font-size: 24px; font-weight: 600; color: $fg; }
QLabel#h2 { font-size: 17px; font-weight: 600; color: $fg; }
QLabel#h3 { font-size: 14px; font-weight: 600; color: $fg; }
QLabel#pageSub { font-size: 13px; color: $muted_fg; }
QLabel#cardTitle { font-size: 15px; font-weight: 600; color: $fg; }
QLabel#cardDesc { font-size: 13px; color: $muted_fg; }
QLabel#sectionTitle { font-size: 14px; font-weight: 600; color: $fg; }
QLabel#videoTitle { font-size: 18px; font-weight: 600; color: $fg; }
QLabel#muted { font-size: 13px; color: $muted_fg; }
QLabel#muted12 { font-size: 12px; color: $muted_fg; }
QLabel#caption { font-size: 11px; font-weight: 600; color: $muted_fg; }
QLabel#metric { font-size: 13px; font-weight: 600; color: $fg; }
QLabel#fieldLabel { font-size: 13px; font-weight: 500; color: $fg; }
QLabel#brandName { font-size: 18px; font-weight: 700; color: $fg; }
QLabel#brandSub { font-size: 11px; color: $muted_fg; }
QLabel#groupLabel { font-size: 11px; font-weight: 600; color: $muted_fg; }
QLabel#topCrumb { font-size: 12px; font-weight: 500; color: $muted_fg; }
QLabel#fieldKey { font-size: 13px; color: $muted_fg; }
QLabel#fieldVal { font-size: 13px; color: $fg; }
QLabel#linkText { font-size: 13px; font-weight: 500; color: $link; }
QLabel#tealText { font-size: 13px; font-weight: 600; color: $teal_text; }
QLabel#successTitle { font-size: 14px; font-weight: 600; color: $fg; }
QLabel#successDesc { font-size: 13px; color: $muted_fg; }
QLabel#errorTitle { font-size: 14px; font-weight: 600; color: $destructive; }
QLabel#errorBody { font-size: 13px; color: $destructive_desc; }
QLabel#errorAction { font-size: 12px; font-weight: 600; color: $destructive; }
QLabel#stepTitle { font-size: 13px; font-weight: 600; color: $fg; }
QLabel#stepDesc { font-size: 12px; color: $muted_fg; }
QLabel#toastMsg { font-size: 13px; font-weight: 500; color: $popover_fg; }
QLabel#accentPill { font-size: 11px; font-weight: 600; color: $teal_text; }
QLabel#destructiveText { color: $destructive; }

/* ---------- badges ---------- */
QLabel#badge {
    font-size: 11px;
    font-weight: 600;
    border-radius: 9px;
    padding: 2px 8px;
    min-height: 15px;
    border: 1px solid transparent;
}
QLabel#badge[variant="default"] { background-color: $primary; color: $primary_fg; }
QLabel#badge[variant="secondary"] { background-color: $secondary; color: $secondary_fg; }
QLabel#badge[variant="outline"] { background-color: transparent; border: 1px solid $border; color: $fg; }
QLabel#badge[variant="destructive"] { background-color: $destructive_bg; color: $destructive; }
QLabel#badge[variant="highlight"] { background-color: $highlight_tint; color: $link; border: 1px solid $highlight_border; }
QLabel#badge[variant="ghost"] { background-color: $row_hover; color: $muted_fg; }

/* ---------- buttons ---------- */
QPushButton {
    font-size: 13px;
    font-weight: 500;
    border-radius: 10px;
    padding: 0 10px;
    min-height: 32px;
    border: 1px solid transparent;
    background-color: transparent;
    color: $fg;
    outline: none;
}
QPushButton:disabled { color: $muted_fg; }

QPushButton#primary { background-color: $primary; color: $primary_fg; }
QPushButton#primary:hover { background-color: $primary_hover; }
QPushButton#primary:pressed { background-color: $primary_pressed; }
QPushButton#primary:disabled { background-color: $primary_disabled_bg; color: $primary_disabled_fg; }

QPushButton#secondary { background-color: $secondary; color: $secondary_fg; }
QPushButton#secondary:hover { background-color: $secondary_hover; }
QPushButton#secondary:pressed { background-color: $secondary_pressed; }
QPushButton#secondary:disabled { background-color: $muted; color: $muted_fg; }

QPushButton#outline { background-color: $outline_bg; border: 1px solid $input; color: $fg; }
QPushButton#outline:hover { background-color: $outline_hover; }
QPushButton#outline:pressed { background-color: $outline_pressed; }
QPushButton#outline:disabled { color: $muted_fg; border-color: $border; }

QPushButton#ghost { background-color: transparent; color: $fg; }
QPushButton#ghost:hover { background-color: $ghost_hover; }
QPushButton#ghost:pressed { background-color: $ghost_pressed; }
QPushButton#ghost:disabled { color: $muted_fg; }

QPushButton#ghostIcon { background-color: transparent; color: $muted_fg; padding: 0; }
QPushButton#ghostIcon:hover { background-color: $ghost_hover; }
QPushButton#ghostIcon:pressed { background-color: $ghost_pressed; }
QPushButton#ghostIcon:disabled { color: $muted_fg; }

QPushButton#outlineIcon { background-color: $outline_bg; border: 1px solid $input; padding: 0; }
QPushButton#outlineIcon:hover { background-color: $outline_hover; }
QPushButton#outlineIcon:pressed { background-color: $outline_pressed; }
QPushButton#outlineIcon:disabled { border-color: $border; }

QPushButton#destructive { background-color: $destructive_bg; color: $destructive; }
QPushButton#destructive:hover { background-color: $destructive_hover; }
QPushButton#destructive:pressed { background-color: $destructive_pressed; }
QPushButton#destructive:disabled { background-color: $muted; color: $muted_fg; }

QPushButton#destructiveIcon { background-color: transparent; padding: 0; }
QPushButton#destructiveIcon:hover { background-color: $destructive_soft; }
QPushButton#destructiveIcon:pressed { background-color: $destructive_hover; }

QPushButton#link { background-color: transparent; color: $link; padding: 0 4px; min-height: 26px; border-radius: 6px; }
QPushButton#link:hover { text-decoration: underline; }

QPushButton#winBtn {
    background-color: transparent; border-radius: 8px; padding: 0;
    min-height: 30px; max-height: 30px; min-width: 30px; max-width: 30px;
}
QPushButton#winBtn:hover { background-color: $ghost_hover; }
QPushButton#winBtn:pressed { background-color: $ghost_pressed; }
QPushButton#winClose {
    background-color: transparent; border-radius: 8px; padding: 0;
    min-height: 30px; max-height: 30px; min-width: 30px; max-width: 30px;
}
QPushButton#winClose:hover { background-color: $destructive_bg; }
QPushButton#winClose:pressed { background-color: $destructive_hover; }

/* ---------- tabs / segmented ---------- */
QFrame#segmented { background-color: $muted; border: 1px solid $border_soft; border-radius: 11px; }
QPushButton#segBtn {
    background-color: transparent; border: 1px solid transparent;
    border-radius: 8px; color: $muted_fg; padding: 0 12px; font-weight: 500; min-height: 26px;
}
QPushButton#segBtn:hover { color: $fg; background-color: $seg_hover; }
QPushButton#segBtn:checked {
    background-color: $seg_active_bg; color: $fg; border: 1px solid $seg_active_border; font-weight: 600;
}

/* ---------- containers ---------- */
QFrame#card { background-color: $card; border: 1px solid $border; border-radius: 14px; }
QFrame#listCard { background-color: $card; border: 1px solid $border; border-radius: 14px; }
QFrame#histCard { background-color: $card; border: 1px solid $border; border-radius: 12px; }
QFrame#histCard:hover { background-color: $card_hover; border-color: $border_hi; }
QFrame#empty { background-color: transparent; border: 1px dashed $input; border-radius: 14px; }
QFrame#errorAlert { background-color: $card; border: 1px solid $destructive_border; border-radius: 12px; }
QFrame#successCard { background-color: $card; border: 1px solid $highlight_border; border-radius: 14px; }
QFrame#toast { background-color: $popover; border: 1px solid $border_hi; border-radius: 12px; }
QFrame#divider { background-color: $border; border: none; min-height: 1px; max-height: 1px; }
QFrame#vdivider { background-color: $border; border: none; min-width: 1px; max-width: 1px; }
QFrame#infoTile { background-color: $row_media_bg; border-radius: 10px; }
QFrame#errorTile { background-color: $destructive_soft; border-radius: 10px; }
QFrame#successTile { background-color: $highlight_tint_strong; border-radius: 10px; }
QFrame#plain, QWidget#plain { background-color: transparent; }
QFrame#cover { background-color: $cover_bg; border: 1px solid $border_soft; border-radius: 10px; }
QFrame#qualityRow { background-color: transparent; border: 1px solid transparent; border-radius: 10px; }
QFrame#qualityRow:hover { background-color: $row_hover; }
QFrame#qualityRow[selected="true"] { background-color: $accent; border: 1px solid $selected_border; }
QFrame#qualityRow[selected="true"]:hover { background-color: $accent; }
QFrame#accountBtn { background-color: transparent; border: 1px solid transparent; border-radius: 10px; }
QFrame#accountBtn:hover { background-color: $ghost_hover; border-color: $border; }
QFrame#swatch { border: 1px solid $border; border-radius: 10px; background-color: $card; }
QFrame#swatch[variant="light"] { background-color: #FFFFFF; border-color: #E5E5E5; }
QFrame#themeCard { background-color: $card; border: 1px solid $border; border-radius: 12px; }
QFrame#themeCard:hover { border-color: $border_hi; }
QFrame#themeCard[selected="true"] { border: 1px solid $highlight_border; background-color: $highlight_tint; }
QFrame#previewFrame { background-color: $background; border: 1px solid $border; border-radius: 12px; }
QLabel#mono { font-family: "Cascadia Mono", "Consolas", monospace; font-size: 12px; color: $fg; }

QFrame#inputWrap[focused="true"] { border: 1px solid $ring; }
QFrame#searchWrap[focused="true"] { border: 1px solid $ring; }

/* ---------- navigation ---------- */
QPushButton#navBtn {
    background-color: transparent; border: 1px solid transparent; border-radius: 10px;
    color: $muted_fg; font-size: 13px; font-weight: 500; padding: 0 10px;
    text-align: left; min-height: 36px; max-height: 36px;
}
QPushButton#navBtn:hover { background-color: $ghost_hover; color: $fg; }
QPushButton#navBtn:checked { background-color: $sidebar_accent; color: $fg; font-weight: 600; }
QPushButton#navBtn:checked:hover { background-color: $sidebar_accent; }

/* ---------- optional nav group label in sidebar ---------- */

/* ---------- inputs ---------- */
QLineEdit {
    background-color: transparent; border: none; color: $fg;
    selection-background-color: $highlight; selection-color: $highlight_fg;
    font-size: 13px; padding: 0;
}
QLineEdit#urlEdit { font-size: 14px; }
QLineEdit#urlEdit:read-only { color: $muted_fg; }
QLineEdit#searchEdit { font-size: 13px; }
QFrame#inputWrap {
    background-color: $input_bg; border: 1px solid $input; border-radius: 10px;
}
QFrame#inputWrap[focused="true"] { border: 1px solid $ring; }
QFrame#inputWrap[invalid="true"] { border: 1px solid $destructive_border; }
QFrame#searchWrap {
    background-color: $input_bg; border: 1px solid $input; border-radius: 10px;
}
QFrame#searchWrap[focused="true"] { border: 1px solid $ring; }
QFrame#stepper { background-color: $secondary; border-radius: 9px; }
QLabel#chip {
    background-color: $muted; color: $fg; border: 1px solid $border; border-radius: 10px;
    padding: 3px 9px; font-size: 12px; font-weight: 500;
}
QLabel#chipTeal {
    background-color: $highlight_tint; color: $link; border: 1px solid $highlight_border;
    border-radius: 10px; padding: 3px 9px; font-size: 12px; font-weight: 600;
}
QLabel#linkHint { font-size: 12px; color: $muted_fg; }
QLabel#savingPill { font-size: 12px; color: $fg; }

/* ---------- scroll areas & scrollbars ---------- */
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px 2px 2px 0; }
QScrollBar::handle:vertical { background: $scrollbar; min-height: 36px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: $scrollbar_hover; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; background: transparent; border: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { height: 0; }
QAbstractScrollArea::corner { background: transparent; border: none; }

/* ---------- popups ---------- */
QMenu { background-color: $popover; border: 1px solid $border; border-radius: 10px; padding: 4px; }
QMenu::item { padding: 6px 12px; border-radius: 6px; color: $fg; }
QMenu::item:selected { background-color: $accent; }
QMenu::separator { height: 1px; background: $border; margin: 4px 6px; }
QToolTip {
    background-color: $popover; color: $popover_fg; border: 1px solid $border_hi;
    border-radius: 6px; padding: 5px 8px; font-size: 12px;
}
QMessageBox { background-color: $card; }
QMessageBox QLabel { color: $fg; font-size: 13px; }
QMessageBox QPushButton {
    min-height: 32px; min-width: 86px; border-radius: 10px; padding: 0 14px;
    background-color: $secondary; color: $secondary_fg; border: 1px solid transparent; font-weight: 500;
}
QMessageBox QPushButton:hover { background-color: $secondary_hover; }
QMessageBox QPushButton:default { background-color: $primary; color: $primary_fg; }
QMessageBox QPushButton:default:hover { background-color: $primary_hover; }
""")


def build_qss() -> str:
    t = tokens()
    out = _QSS.substitute(t)
    return out


def apply_to_app(app) -> None:
    app.setStyleSheet(build_qss())


# ---------------------------------------------------------------------------
# backwards-compatible helpers used by a few call sites
# ---------------------------------------------------------------------------
def qss_color(value: str) -> str:
    return value


def accent_soft_hex() -> str:
    return tokens()["highlight_soft"]
