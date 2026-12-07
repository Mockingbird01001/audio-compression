# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller : construit l'application autonome dans dist/audiocomp/.

    pyinstaller --noconfirm --clean packaging/audiocomp.spec

Si la variable AUDIOCOMP_FFMPEG pointe vers un exécutable ffmpeg, il est livré
dans l'application (bin/ffmpeg), sinon celui du système est utilisé.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
WIN = sys.platform == "win32"

with open(os.path.join(ROOT, "core.py"), encoding="utf-8") as fh:
    VERSION = re.search(r'__version__ = "([^"]+)"', fh.read()).group(1)

binaries = []
ffmpeg = os.environ.get("AUDIOCOMP_FFMPEG")
if ffmpeg:
    if not os.path.isfile(ffmpeg):
        raise SystemExit(f"{ffmpeg} introuvable")
    # copié sous le nom attendu par l'application (bin/ffmpeg[.exe])
    import shutil
    staged = os.path.join(ROOT, "build", "ffmpeg-bin")
    os.makedirs(staged, exist_ok=True)
    target = os.path.join(staged, "ffmpeg.exe" if WIN else "ffmpeg")
    shutil.copy2(ffmpeg, target)
    binaries.append((target, "bin"))

a = Analysis(
    [os.path.join(ROOT, "audiocomp.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=[(os.path.join(ROOT, "assets"), "assets")],
    hiddenimports=["gui", "cli", "core", "auto", "lissage"],
    excludes=[
        "tkinter", "matplotlib", "pytest", "IPython", "scipy", "yaml", "cffi",
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
        "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
        "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
        "PySide6.QtPdf", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSql",
        "PySide6.QtNetwork", "PySide6.QtDBus", "PySide6.QtOpenGLWidgets",
    ],
    noarchive=False,
)
# --- allègement -------------------------------------------------------------
# Modules Qt, greffons et traductions inutiles pour une application Widgets.
UNUSED_QT = (
    "qt6qml", "qt6quick", "qt6pdf", "qt6virtualkeyboard", "qt6network", "qt6eglfs",
    "qt6openglwidgets",
    "opengl32sw", "d3dcompiler",                                  # rendu logiciel / Direct3D
    "/platforms/libqeglfs", "/platforms/libqlinuxfb", "/platforms/libqminimalegl",
    "/platforms/libqvkkhrdisplay", "/platforms/libqvnc", "/platforms/qdirect2d",
    "/platformthemes/libqgtk3", "/platforminputcontexts/", "/egldeviceintegrations/",
    "/tls/", "/networkinformation/", "/generic/", "/iconengines/", "/qmltooling/",
    "/wayland-graphics-integration-server/",
)
KEEP_IMAGEFORMATS = ("qsvg", "qico")


def unused(dest, src):
    d = dest.replace("\\", "/").lower()
    if any(p in d for p in UNUSED_QT):
        return True
    if "/imageformats/" in d and not any(k in d for k in KEEP_IMAGEFORMATS):
        return True
    if "/translations/" in d and not os.path.basename(d).startswith("qtbase_fr"):
        return True
    # Linux : les bibliothèques du système (X11, GLib, fontconfig, OpenSSL…) ne sont
    # pas embarquées ; le paquet .deb les déclare en dépendances.
    if sys.platform.startswith("linux") and src and os.path.realpath(src).startswith(("/usr/lib/", "/lib/")):
        return True
    return False


a.binaries = [b for b in a.binaries if not unused(b[0], b[1])]
a.datas = [d for d in a.datas if not unused(d[0], d[1])]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="audiocomp",
    console=False,                      # application fenêtrée
    icon=os.path.join(ROOT, "assets", "icon.ico") if WIN else None,
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=not WIN, upx=False, name="audiocomp")
