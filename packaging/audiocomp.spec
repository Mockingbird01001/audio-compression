# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller : construit l'application autonome dans dist/audiocomp/.

    pyinstaller --noconfirm --clean packaging/audiocomp.spec

Si la variable AUDIOCOMP_FFMPEG_DIR pointe vers un dossier contenant ffmpeg et
ffprobe, ils sont livrés dans l'application (dossier bin/), sinon ceux du
système sont utilisés.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
WIN = sys.platform == "win32"

with open(os.path.join(ROOT, "core.py"), encoding="utf-8") as fh:
    VERSION = re.search(r'__version__ = "([^"]+)"', fh.read()).group(1)

binaries = []
ffmpeg_dir = os.environ.get("AUDIOCOMP_FFMPEG_DIR")
if ffmpeg_dir:
    for tool in ("ffmpeg", "ffprobe"):
        path = os.path.join(ffmpeg_dir, tool + (".exe" if WIN else ""))
        if not os.path.isfile(path):
            raise SystemExit(f"{path} introuvable")
        binaries.append((path, "bin"))

a = Analysis(
    [os.path.join(ROOT, "audiocomp.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=[(os.path.join(ROOT, "assets"), "assets")],
    hiddenimports=["gui", "cli", "core", "auto", "lissage"],
    excludes=[
        "tkinter", "matplotlib", "pytest", "IPython",
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
        "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
        "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
        "PySide6.QtPdf", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSql",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="audiocomp",
    console=False,                      # application fenêtrée
    icon=os.path.join(ROOT, "assets", "icon.ico") if WIN else None,
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="audiocomp")
