"""Generate Windows icon + version resource for the DiS executable."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
BUILD.mkdir(parents=True, exist_ok=True)

VERSION = "1.0.0.0"


def make_ico() -> Path:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    data = (ROOT / "dis_app" / "assets" / "logo.svg").read_bytes()
    renderer = QSvgRenderer(data)
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    images = []
    for s in sizes:
        img = QImage(s, s, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(p, QRectF(0, 0, s, s))
        p.end()
        images.append((s, img))

    # Encode a proper multi-size .ico: ICONDIR + ICONDIRENTRY + PNG payloads.
    import struct
    blobs = []
    for s, img in images:
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        buf.close()
        blobs.append((s, bytes(ba)))

    header = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries = b""
    payload = b""
    for s, blob in blobs:
        w = 0 if s >= 256 else s
        h = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(blob), offset)
        payload += blob
        offset += len(blob)
    out = BUILD / "DiS.ico"
    out.write_bytes(header + entries + payload)
    print("wrote", out, out.stat().st_size)
    return out


def make_version_file() -> Path:
    text = f'''# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({VERSION.replace('.', ', ')}),
    prodvers=({VERSION.replace('.', ', ')}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', 'DiS'),
        StringStruct('FileDescription', 'DiS — Free & local YouTube downloader'),
        StringStruct('FileVersion', '{VERSION}'),
        StringStruct('InternalName', 'DiS'),
        StringStruct('LegalCopyright', 'DiS is a free, local-first app. Not affiliated with YouTube or MediaHuman.'),
        StringStruct('OriginalFilename', 'DiS.exe'),
        StringStruct('ProductName', 'DiS'),
        StringStruct('ProductVersion', '{VERSION}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
'''
    out = BUILD / "version_info.txt"
    out.write_text(text, encoding="utf-8")
    print("wrote", out)
    return out


if __name__ == "__main__":
    make_ico()
    make_version_file()
