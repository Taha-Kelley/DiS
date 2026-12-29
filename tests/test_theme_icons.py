"""Design-system checks for the shadcn/ui preset b56mLA (dark + light)."""

from __future__ import annotations

import pytest

from dis_app import icons, lucide_data, theme


@pytest.fixture(autouse=True)
def _restore_mode():
    yield
    theme.set_mode("dark")


def test_preset_metadata():
    assert theme.PRESET_CODE == "b56mLA"
    assert theme.PRESET_META["style"] == "nova"
    assert theme.PRESET_META["baseColor"] == "neutral"
    assert theme.PRESET_META["theme"] == "teal"
    assert theme.PRESET_META["iconLibrary"] == "lucide"
    assert theme.PRESET_META["font"] == "Inter"
    assert theme.PRESET_META["radius"] == "0.625rem"


def test_dark_and_light_palettes_differ():
    assert theme.set_mode("dark") == "dark"
    dark = dict(theme.tokens())
    assert theme.set_mode("light") == "light"
    light = dict(theme.tokens())
    assert theme.mode() == "light"

    assert dark["background"] == "#0A0A0A"
    assert dark["primary"] == "#005F5A"
    assert dark["highlight"] == "#00BBA7"
    assert light["background"] == "#FFFFFF"
    assert light["primary"] == "#00786F"
    assert light["fg"] == "#0A0A0A"
    assert dark["fg"] != light["fg"]
    assert dark["card"] != light["card"]
    # Every key used by the QSS template must resolve for both palettes.
    assert set(dark.keys()) == set(light.keys())


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_qss_is_generated_for_each_mode(mode):
    theme.set_mode(mode)
    qss = theme.build_qss()
    assert len(qss) > 10_000
    assert "$" not in qss  # every template placeholder was substituted
    assert "QPushButton#primary" in qss
    assert "QFrame#card" in qss
    assert "QPushButton#navBtn:checked" in qss
    assert theme.tokens()["primary"] in qss


def test_unknown_mode_falls_back_to_dark():
    assert theme.set_mode("totally-unknown") == "dark"
    assert theme.mode() == "dark"


def test_icons_render_to_pixmaps(qapp):
    pm = icons.pixmap("download", "#00BBA7", 20)
    assert not pm.isNull()
    assert pm.width() >= 20 and pm.height() >= 20
    ic = icons.icon("settings", "#FAFAFA", 18)
    assert not ic.isNull()
    # Aliases and the Lucide data table.
    assert "house" in lucide_data.LUCIDE
    assert lucide_data.VERSION
    assert len(lucide_data.LUCIDE) >= 60
    assert not icons.pixmap("house", "#FAFAFA", 18).isNull()


def test_logo_and_app_icon_exist(qapp):
    from dis_app import paths

    assert paths.asset_path("logo.svg").exists()
    assert not icons.logo_pixmap(48).isNull()
    assert not icons.app_icon().isNull()


def test_fonts_are_registered(qapp):
    from PySide6.QtGui import QFontDatabase

    families = set(QFontDatabase.families())
    assert "Inter" in families
    f = theme.font(14, 600)
    assert f.pixelSize() == 14
    assert theme.app_font().family() == "Inter"
