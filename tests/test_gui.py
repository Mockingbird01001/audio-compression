import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtCore = pytest.importorskip("PySide6.QtCore")
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDropEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import gui  # noqa: E402
from core import encode  # noqa: E402

SR = 48000


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    gui.apply_theme(a)
    return a


def make_wav(path, dur=2.0):
    t = np.arange(int(SR * dur)) / SR
    x = 0.3 * np.sin(2 * np.pi * 440 * t) + 0.01 * np.random.default_rng(0).standard_normal(len(t))
    encode(np.stack([x, x], 1).astype(np.float32), SR, str(path))


def drop(window, paths):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    ev = QDropEvent(QPointF(10, 10), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
    window.dropEvent(ev)


def test_drag_and_drop_then_compress_shows_modal(app, tmp_path, monkeypatch):
    a, sub = tmp_path / "a.wav", tmp_path / "dossier"
    sub.mkdir()
    make_wav(a)
    make_wav(sub / "b.wav")
    (sub / "notes.txt").write_text("pas de l'audio")

    shown = []
    monkeypatch.setattr(gui.ResultsDialog, "exec", lambda self: shown.append(self) or 0)

    w = gui.MainWindow()
    drop(w, [a, sub])                       # un fichier + un dossier
    assert len(w.files) == 2                # notes.txt ignoré
    drop(w, [a])                            # doublon ignoré
    assert len(w.files) == 2

    w.formats.set_value("opus")
    w.profiles.set_value("transparent")
    seen_row, seen_total = [], []
    w.start()
    t0 = time.time()
    while w.is_running() and time.time() - t0 < 120:
        app.processEvents()
        if not w.rows[0].pct.isHidden():
            seen_row.append(w.rows[0].pct.text())
        if w.lbl_status.text().split(" %")[0].isdigit():
            seen_total.append(int(w.lbl_status.text().split(" %")[0]))
        time.sleep(0.01)
    assert not w.is_running()
    assert (tmp_path / "a.opus").exists() and (sub / "b.opus").exists()
    assert len(shown) == 1                  # une seule modale pour le lot
    # pourcentage affiché par fichier et pour le lot, croissant
    assert any(t.endswith(" %") for t in seen_row)
    assert seen_total and seen_total == sorted(seen_total) and seen_total[-1] >= 50
    for f in w.files:
        rep = w.results[f]
        assert rep.ratio > 1
        assert 0 <= rep.noise_pct <= 100 and 0 <= rep.similarity_pct <= 100


def run_batch(app, w):
    w.start()
    t0 = time.time()
    while w.is_running() and time.time() - t0 < 120:
        app.processEvents()
        time.sleep(0.01)
    assert not w.is_running()


def test_origin_format_keeps_extension(app, tmp_path, monkeypatch):
    """Format « Origine » (par défaut) : la sortie garde le format et l'extension."""
    monkeypatch.setattr(gui.ResultsDialog, "exec", lambda self: 0)
    t = np.arange(SR) / SR
    x = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    for name in ("m.mp3", "f.flac", "w.wav"):
        encode(np.stack([x, x], 1), SR, str(tmp_path / name))
    (tmp_path / "v.wma").write_bytes(b"pas un vrai wma")
    w = gui.MainWindow()
    assert w.formats.value() == "origine"
    drop(w, [tmp_path])
    w.profiles.set_value("transparent")
    run_batch(app, w)
    for name, ext in (("m", ".mp3"), ("f", ".flac"), ("w", ".wav")):
        out = tmp_path / f"{name}.compressed{ext}"
        assert out.exists(), out
        assert w.results[str(tmp_path / f"{name}{ext}")].output == str(out)
    assert isinstance(w.results[str(tmp_path / "v.wma")], str)   # format non réencodable


def test_lossless_format_disables_profile(app):
    w = gui.MainWindow()
    w.formats.set_value("flac")
    assert not w.profiles.isEnabled() and w.ck_bits.isEnabled()
    w.formats.set_value("opus")
    assert w.profiles.isEnabled() and not w.ck_bits.isEnabled()


def test_drop_zone_shrinks_once_files_added(app, tmp_path):
    a = tmp_path / "a.wav"
    make_wav(a, 0.5)
    w = gui.MainWindow()
    assert w.drop.minimumHeight() == 220 and w.list_frame.isHidden()
    drop(w, [a])
    assert w.drop.maximumHeight() == 56 and not w.list_frame.isHidden()
    w.remove_row(w.rows[0])
    assert w.drop.minimumHeight() == 220 and w.drop.maximumHeight() > 1000


def contrast(c1, c2):
    def lum(c):
        ch = [v / 255 for v in (c.red(), c.green(), c.blue())]
        ch = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    a, b = sorted((lum(c1), lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def test_theme_overrides_dark_system_palette(app):
    """Régression : sous un thème système sombre, du texte foncé tombait sur des
    fonds sombres (listes déroulantes, cases à cocher, fenêtre de résultat)."""
    from PySide6.QtGui import QColor, QPalette
    dark = QPalette()
    for role in (QPalette.Window, QPalette.Base, QPalette.Button):
        dark.setColor(role, QColor("#2a2a2a"))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        dark.setColor(role, QColor("#ffffff"))
    app.setPalette(dark)
    gui.apply_theme(app)
    pal = app.palette()
    for bg, fg in ((QPalette.Window, QPalette.WindowText), (QPalette.Base, QPalette.Text),
                   (QPalette.Button, QPalette.ButtonText)):
        assert contrast(pal.color(bg), pal.color(fg)) >= 4.5
    assert pal.color(QPalette.Window).name() == gui.C["paper"]


def test_results_dialog_renders_light_with_many_files(app, tmp_path):
    """La fenêtre de résultat (avec défilement) doit rester claire et lisible."""
    from types import SimpleNamespace
    rep = SimpleNamespace(ratio=20.7, size_in_bytes=34_375_758, size_out_bytes=1_660_000,
                          reduction_pct=95.2, similarity_pct=99.03, noise_pct=0.275)
    d = gui.ResultsDialog([(f"f{i}.wav", rep) for i in range(4)] + [("x.wav", "ffmpeg absent")])
    d.resize(760, 600)
    img = d.grab().toImage()
    # échantillonne le fond : aucune zone quasi noire hors des textes
    dark_px = sum(1 for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)
                  if img.pixelColor(x, y).lightness() < 60)
    total = len(range(0, img.width(), 7)) * len(range(0, img.height(), 7))
    assert dark_px / total < 0.08
