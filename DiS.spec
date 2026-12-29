# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for DiS — a local, free YouTube downloader."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH)

datas = []
datas += collect_data_files("yt_dlp_ejs")
datas += collect_data_files("yt_dlp")
datas += collect_data_files("certifi")
datas += [(str(p), "dis_app/assets/" + p.parent.relative_to(ROOT / "dis_app" / "assets").as_posix())
          if p.parent != ROOT / "dis_app" / "assets" else (str(p), "dis_app/assets")
          for p in sorted((ROOT / "dis_app" / "assets").rglob("*")) if p.is_file()]

# Local runtime (Node.js + FFmpeg) staged by tools/make_runtime.py
RUNTIME = ROOT / "runtime"
if (RUNTIME / "node.exe").exists():
    datas += [(str(RUNTIME / "node.exe"), "runtime")]
if (RUNTIME / "ffmpeg").exists():
    datas += [(str(p), "runtime/ffmpeg") for p in sorted((RUNTIME / "ffmpeg").glob("*.exe"))]

hiddenimports = []
hiddenimports += collect_submodules("yt_dlp_ejs")
hiddenimports += collect_submodules("yt_dlp.extractor")
hiddenimports += collect_submodules("mutagen")

binaries = []

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "pytest",
        "numpy",
        "matplotlib",
        "pandas",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtQuickWidgets",
        "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtOpenGL",
        "PySide6.QtOpenGLWidgets",
        "PySide6.QtPdf",
        "PySide6.QtSql",
        "PySide6.QtTest",
        "PySide6.QtDesigner",
        "PySide6.QtHelp",
        "PySide6.QtBluetooth",
        "PySide6.QtNfc",
        "PySide6.QtPositioning",
        "PySide6.QtSensors",
        "PySide6.QtSerialPort",
        "PySide6.QtWebChannel",
        "PySide6.QtWebSockets",
        "Cryptodome.SelfTest",
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DiS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "build" / "DiS.ico"),
    version=str(ROOT / "build" / "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="DiS",
)
