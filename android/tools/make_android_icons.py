"""Generate the DiS for Android launcher icons.

The mark matches the desktop app (teal rounded square, dark download arrow).
Run from the DiS-Android folder:  python tools/make_android_icons.py
Requires Pillow.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "app" / "src" / "main" / "res"
TEAL = (0, 187, 167, 255)
INK = (4, 47, 46, 255)

# Design grid is 64 x 64, same as dis_app/assets/logo.svg on desktop.
DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
SS = 6  # supersampling factor


def _stroke(draw: ImageDraw.ImageDraw, points, width: float, fill) -> None:
    r = width / 2.0
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        draw.line([(x1, y1), (x2, y2)], fill=fill, width=int(round(width)))
        # round caps / joins
        for x, y in ((x1, y1), (x2, y2)):
            draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def render(size: int, round_icon: bool) -> Image.Image:
    s = size * SS
    scale = s / 64.0

    def p(x: float, y: float) -> tuple[float, float]:
        return (x * scale, y * scale)

    mask = Image.new("L", (s, s), 0)
    mdraw = ImageDraw.Draw(mask)
    if round_icon:
        mdraw.ellipse([0, 0, s - 1, s - 1], fill=255)
    else:
        mdraw.rounded_rectangle([0, 0, s - 1, s - 1], radius=15 * scale, fill=255)

    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    bg = Image.new("RGBA", (s, s), TEAL)
    img.paste(bg, (0, 0), mask)
    draw = ImageDraw.Draw(img)
    w = 5.5 * scale
    # Arrow shaft + chevron
    _stroke(draw, [p(32, 15), p(32, 40.5)], w, INK)
    _stroke(draw, [p(21, 30.5), p(32, 41.5), p(43, 30.5)], w, INK)
    # Tray
    _stroke(draw, [p(17, 45.5), p(17, 46.5), p(17, 51), p(21.5, 51), p(42.5, 51), p(47, 51), p(47, 46.5), p(47, 45.5)], w, INK)
    # Keep the strokes inside the circular mask for the round icon.
    if round_icon:
        clipped = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        clipped.paste(img, (0, 0), mask)
        img = clipped
    return img.resize((size, size), Image.LANCZOS)


def foreground_xml() -> str:
    # Adaptive foreground: 108x108 viewport, artwork scaled 1.125 and centred.
    def tx(v: float) -> float:
        return round(18 + v * 1.125, 2)

    def ty(v: float) -> float:
        return round(18 + v * 1.125, 2)

    w = round(5.5 * 1.125, 2)
    data = (
        f"M{tx(32)},{ty(15)} V{ty(40.5)} "
        f"M{tx(21)},{ty(30.5)} L{tx(32)},{ty(41.5)} L{tx(43)},{ty(30.5)} "
        f"M{tx(17)},{ty(45.5)} V{ty(46.5)} A{round(4.5*1.125,2)},{round(4.5*1.125,2)} 0 0 0 {tx(21.5)},{ty(51)} "
        f"H{tx(42.5)} A{round(4.5*1.125,2)},{round(4.5*1.125,2)} 0 0 0 {tx(47)},{ty(46.5)} V{ty(45.5)}"
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    android:width="108dp"\n'
        '    android:height="108dp"\n'
        '    android:viewportWidth="108"\n'
        '    android:viewportHeight="108">\n'
        '    <path\n'
        f'        android:pathData="{data}"\n'
        '        android:strokeColor="#042F2E"\n'
        f'        android:strokeWidth="{w}"\n'
        '        android:strokeLineCap="round"\n'
        '        android:strokeLineJoin="round" />\n'
        '</vector>\n'
    )


def main() -> None:
    for density, size in DENSITIES.items():
        out = RES / f"mipmap-{density}"
        out.mkdir(parents=True, exist_ok=True)
        render(size, False).save(out / "ic_launcher.png")
        render(size, True).save(out / "ic_launcher_round.png")
        print("wrote", out.relative_to(ROOT))
    fg = RES / "drawable" / "ic_launcher_foreground.xml"
    fg.write_text(foreground_xml(), encoding="utf-8")
    print("wrote", fg.relative_to(ROOT))


if __name__ == "__main__":
    main()
