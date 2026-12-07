"""
Interface graphique d'audiocomp (Qt / PySide6).

Deux zones : à gauche les fichiers (dépôt, liste, avancement), à droite un
panneau fixe avec tous les réglages et le bouton Compresser. À la fin, une
fenêtre dans le même style donne, pour chaque fichier, les tailles, le ratio,
la similarité avec l'original et le bruit.
"""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QPointF, QThread, Qt, QUrl, Signal, Slot
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QIcon, QPainter, QPalette,
    QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from core import (
    AUDIO_EXTENSIONS, FORMATS, LOSSLESS, AudioError, __version__, compress, same_format_ext,
)

# (clé, libellé, phrase d'aide)
FORMATS_UI = [
    ("origine", "Origine", "Même format et même extension que chaque fichier d'origine."),
    ("opus", "Opus", "Le plus compact. Lu par les navigateurs, Android et VLC."),
    ("mp3", "MP3", "Compatible avec tous les lecteurs."),
    ("m4a", "AAC", "Format des appareils Apple."),
    ("flac", "FLAC", "Sans perte : identique à l'original, gain plus modeste."),
]
PROFILES_UI = [
    ("auto", "Auto", "Le plus petit débit qui reste inaudible (plus lent)."),
    ("transparent", "Maximale", "Débit fixe élevé, marge de sécurité maximale."),
    ("equilibre", "Équilibrée", "Débit moyen, coupure à 18 kHz."),
    ("compact", "Compacte", "Débit réduit, coupure à 16 kHz."),
]

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# Blanc, encre graphite, un seul accent bleu.
C = {
    "ink": "#15171c", "paper": "#ffffff", "side": "#f8f9fa", "surface": "#ffffff",
    "line": "#e7e8eb", "track": "#eff0f3", "control": "#cfd2d7",
    "muted": "#6b7079", "faint": "#a4a8b0",
    "accent": "#2f55d4", "accent_hover": "#2546b5", "accent_tint": "#f3f6fe",
    "ok": "#1f7a4d", "err": "#b4382a", "ink_hover": "#2c3039", "disabled": "#c9ccd2",
}
SANS = "Space Grotesk"


def _asset(name):
    return os.path.join(ASSETS, name).replace(os.sep, "/")


STYLE = """
QMainWindow, QWidget#central, QDialog {{ background: {paper}; }}
QWidget {{ color: {ink}; font-family: "{sans}"; font-size: 10pt; }}
QToolTip {{ background: {ink}; color: {paper}; border: none; padding: 6px 9px; }}

QLabel#brand {{ font-size: 13pt; font-weight: 600; }}
QLabel#version, QLabel#faint {{ color: {faint}; }}
QLabel#muted {{ color: {muted}; }}
QLabel#small {{ color: {muted}; font-size: 9pt; }}
QLabel#section {{ color: {muted}; font-size: 9pt; }}
QLabel#bigValue {{ font-size: 26pt; font-weight: 600; }}
QLabel#value {{ font-size: 13pt; font-weight: 600; }}

QFrame#side {{ background: {side}; border: none; border-left: 1px solid {line}; }}
QFrame#side QLabel {{ background: transparent; }}

QFrame#drop {{ background: {paper}; border: 1px dashed {control}; border-radius: 12px; }}
QFrame#drop[hover="true"] {{ border: 1px solid {accent}; background: {accent_tint}; }}
QFrame#drop:disabled {{ border-color: {line}; }}
QFrame#drop QLabel {{ background: transparent; }}
QLabel#dropTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#dropCompact {{ color: {muted}; }}

QFrame#list {{ background: {paper}; border: 1px solid {line}; border-radius: 12px; }}
QFrame#row {{ background: transparent; border: none; border-bottom: 1px solid {line}; }}
QFrame#row[last="true"] {{ border-bottom: none; }}
QFrame#row QLabel {{ background: transparent; }}
QFrame#row QLabel#icon {{ background: {track}; border-radius: 7px; }}
QLabel#fileName {{ font-weight: 500; }}
QLabel#ok {{ color: {ok}; font-weight: 500; }}
QLabel#err {{ color: {err}; font-weight: 500; }}
QLabel#errSub {{ color: {err}; font-size: 9pt; }}
QLabel#pct {{ color: {ink}; }}
QToolButton#remove {{ border: none; color: {faint}; font-size: 12pt; padding: 0 4px;
                      background: transparent; }}
QToolButton#remove:hover {{ color: {ink}; }}

QProgressBar {{ background: transparent; border: none; max-height: 2px; min-height: 2px;
               color: transparent; }}
QProgressBar::chunk {{ background: {accent}; }}
QProgressBar#total {{ background: {line}; border-radius: 1px; max-height: 3px; min-height: 3px; }}
QProgressBar#total::chunk {{ border-radius: 1px; }}

QFrame#seg {{ background: {track}; border-radius: 9px; }}
QFrame#seg:disabled {{ background: {side}; }}
QPushButton#segBtn {{ background: transparent; border: none; border-radius: 7px;
                      color: {muted}; font-weight: 500; padding: 6px 4px; min-height: 16px; }}
QPushButton#segBtn:hover {{ color: {ink}; }}
QPushButton#segBtn:checked {{ background: {paper}; color: {ink}; border: 1px solid {line}; }}
QPushButton#segBtn:disabled {{ color: {faint}; }}
QPushButton#segBtn:checked:disabled {{ background: transparent; border-color: {line}; }}

QPushButton {{ background: {paper}; color: {ink}; border: 1px solid {control};
              border-radius: 9px; padding: 8px 16px; min-height: 20px; font-weight: 500; }}
QPushButton:hover {{ border-color: {ink}; }}
QPushButton:disabled {{ color: {faint}; border-color: {line}; }}
QPushButton#primary {{ background: {ink}; color: #ffffff; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ink_hover}; }}
QPushButton#primary:disabled {{ background: {disabled}; color: #ffffff; }}
QPushButton#primary[running="true"] {{ background: {paper}; color: {ink};
                                       border: 1px solid {control}; }}
QPushButton#primary[running="true"]:hover {{ border-color: {ink}; }}
QPushButton#link {{ background: transparent; border: none; padding: 2px 0; min-height: 0;
                    color: {accent}; font-weight: 500; }}
QPushButton#link:hover {{ color: {accent_hover}; }}
QPushButton#link:disabled {{ color: {faint}; }}
QPushButton#quiet {{ background: transparent; border: none; padding: 2px 0; min-height: 0;
                     color: {muted}; font-weight: 500; }}
QPushButton#quiet:hover {{ color: {ink}; }}

QCheckBox {{ spacing: 9px; background: transparent; padding: 2px 0; }}
QCheckBox:disabled {{ color: {faint}; }}
QCheckBox::indicator {{ width: 15px; height: 15px; border: 1px solid {control};
    border-radius: 4px; background: {paper}; }}
QCheckBox::indicator:hover {{ border-color: {ink}; }}
QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent};
    image: url({check}); }}
QCheckBox::indicator:disabled {{ background: {side}; border-color: {line}; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {line}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
""".format(sans=SANS, check=_asset("check.svg"), **C)


def apply_theme(app):
    """Palette complète, indépendante du thème du système (clair ou sombre)."""
    # graisses statiques (400, 500, 600) tirées de la police variable : Qt les
    # associe correctement aux font-weight de la feuille de style
    for f in ("SpaceGrotesk-Regular.ttf", "SpaceGrotesk-Medium.ttf", "SpaceGrotesk-SemiBold.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(ASSETS, "fonts", f))
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:  # Qt < 6.8
        pass
    app.setStyle("Fusion")
    pal = QPalette()
    roles = {
        QPalette.Window: C["paper"], QPalette.WindowText: C["ink"], QPalette.Base: C["surface"],
        QPalette.AlternateBase: C["side"], QPalette.Text: C["ink"], QPalette.Button: C["paper"],
        QPalette.ButtonText: C["ink"], QPalette.BrightText: "#ffffff",
        QPalette.Highlight: C["accent"], QPalette.HighlightedText: "#ffffff",
        QPalette.ToolTipBase: C["ink"], QPalette.ToolTipText: C["paper"],
        QPalette.PlaceholderText: C["muted"], QPalette.Link: C["accent"],
        QPalette.Light: C["paper"], QPalette.Midlight: C["side"], QPalette.Mid: C["line"],
        QPalette.Dark: C["control"], QPalette.Shadow: C["faint"],
    }
    for role, col in roles.items():
        pal.setColor(role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(C["faint"]))
    app.setPalette(pal)
    app.setFont(QFont(SANS, 10))
    app.setStyleSheet(STYLE)


def wave_pixmap(color: str, size: int, ratio: float = 2.0) -> QPixmap:
    """Petite icône de forme d'onde (cinq barres arrondies)."""
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), max(1.4, size / 15))
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    u = size / 24
    for x, h in ((4, 2), (8, 5), (12, 8), (16, 4), (20, 1)):
        p.drawLine(QPointF(x * u, (12 - h) * u), QPointF(x * u, (12 + h) * u))
    p.end()
    return pm


def label(text="", name=None, wrap=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


# --------------------------------------------------------------------------
def human_size(n: float) -> str:
    for unit in ("o", "Ko", "Mo", "Go"):
        if n < 1000 or unit == "Go":
            return f"{n:.1f} {unit}".replace(".", ",") if unit != "o" else f"{int(n)} o"
        n /= 1000.0
    return str(n)


def fmt_ratio(r: float) -> str:
    return f"{r:.1f} : 1".replace(".", ",")


def fmt_pct(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f} %".replace(".", ",")


def expand_paths(paths):
    """Fichiers déposés -> fichiers audio (les dossiers sont parcourus)."""
    found, ignored = [], 0
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in sorted(names):
                    if os.path.splitext(n)[1].lower() in AUDIO_EXTENSIONS:
                        found.append(os.path.join(root, n))
        elif os.path.isfile(p):
            if os.path.splitext(p)[1].lower() in AUDIO_EXTENSIONS:
                found.append(p)
            else:
                ignored += 1
    return found, ignored


def output_path(src: str, fmt: str, outdir: str | None) -> str:
    """Chemin de sortie. fmt="origine" garde l'extension du fichier source ;
    si la sortie tomberait sur la source, elle devient « nom.compressed.ext »."""
    d = outdir or os.path.dirname(os.path.abspath(src))
    base, src_ext = os.path.splitext(os.path.basename(src))
    ext = same_format_ext(src) if fmt == "origine" else "." + fmt
    out = os.path.join(d, f"{base}{ext}")
    if os.path.abspath(out) == os.path.abspath(src):
        out = os.path.join(d, f"{base}.compressed{ext}")
    return out


def job_settings(src: str, s: dict) -> tuple[str, dict]:
    """Profil et options de traitement effectifs pour un fichier donné."""
    ext = os.path.splitext(output_path(src, s["format"], s["outdir"]))[1].lower()
    family = FORMATS[ext][0]
    profile = "transparent" if family in LOSSLESS else s["profile"]
    lopts = dict(s["lissage_opts"])
    if family != "flac":  # la réduction de bits ne fait gagner qu'en FLAC
        lopts["bits"] = False
    on = lopts["fusion"] or lopts["bits"] or lopts["lissage_bark"] is not None
    return profile, {"lissage": on, "lissage_opts": lopts}


# --------------------------------------------------------------------------
class Worker(QObject):
    """Traite les fichiers un par un dans un fil séparé."""
    started = Signal(int)
    step = Signal(int, str)
    pct = Signal(int, float)
    done = Signal(int, object)
    failed = Signal(int, str)
    finished = Signal()

    def __init__(self, jobs, settings):
        super().__init__()
        self.jobs, self.s, self._cancel = jobs, settings, False

    def cancel(self):
        self._cancel = True

    @Slot()
    def run(self):
        s = self.s
        for row, src in self.jobs:
            if self._cancel:
                break
            self.started.emit(row)
            try:
                out = output_path(src, s["format"], s["outdir"])
                profile, extra = job_settings(src, s)
                os.makedirs(os.path.dirname(out), exist_ok=True)
                rep = compress(src, out, profile,
                               progress=lambda m, r=row: self.step.emit(r, m),
                               fraction=lambda f, r=row: self.pct.emit(r, f), **extra)
                self.done.emit(row, rep)
            except (AudioError, ValueError, OSError) as e:
                self.failed.emit(row, str(e))
            except Exception as e:  # noqa: BLE001 — une erreur imprévue ne doit pas bloquer le lot
                self.failed.emit(row, f"erreur inattendue ({type(e).__name__}) : {e}")
        self.finished.emit()


# --------------------------------------------------------------------------
class PillGroup(QFrame):
    """Choix exclusif présenté en contrôle segmenté (une ou plusieurs lignes)."""
    changed = Signal(str)

    def __init__(self, options, value, columns=None):
        super().__init__(objectName="seg")
        grid = QGridLayout(self)
        grid.setContentsMargins(3, 3, 3, 3)
        grid.setSpacing(2)
        cols = columns or len(options)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for i, (key, text, *_) in enumerate(options):
            b = QPushButton(text, objectName="segBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self.group.addButton(b)
            self.buttons[key] = b
            grid.addWidget(b, i // cols, i % cols)
        self.set_value(value)

    def value(self):
        return next(k for k, b in self.buttons.items() if b.isChecked())

    def set_value(self, key):
        self.buttons[key].setChecked(True)
        self.changed.emit(key)


class DropZone(QFrame):
    clicked = Signal()

    def __init__(self):
        super().__init__(objectName="drop")
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(4)
        self.icon = QLabel()
        self.icon.setPixmap(wave_pixmap(C["muted"], 44))
        self.title = label("Déposez vos fichiers audio", "dropTitle")
        self.sub = label(f'ou <span style="color:{C["accent"]}">parcourez votre ordinateur</span>',
                         "muted")
        self.formats = label("WAV · MP3 · FLAC · OGG · Opus · M4A · AIFF · vidéos", "faint")
        self.compact_text = label("+   Ajouter des fichiers", "dropCompact")
        for w in (self.icon, self.title, self.sub, self.formats, self.compact_text):
            w.setAlignment(Qt.AlignCenter)
            lay.addWidget(w)
        lay.insertSpacing(1, 8)
        lay.insertSpacing(5, 6)
        self.set_compact(False)

    def set_compact(self, compact: bool):
        """Grande zone tant qu'il n'y a pas de fichier, bandeau fin ensuite."""
        for w in (self.icon, self.title, self.sub, self.formats):
            w.setVisible(not compact)
        self.compact_text.setVisible(compact)
        if compact:
            self.setFixedHeight(56)
        else:  # occupe toute la hauteur libre tant que la liste est vide
            self.setMinimumHeight(220)
            self.setMaximumHeight(16777215)

    def set_hover(self, on: bool):
        self.setProperty("hover", "true" if on else "false")
        repolish(self)

    def mousePressEvent(self, e):
        if self.isEnabled():
            self.clicked.emit()


class ElidedLabel(QLabel):
    """Libellé sur une ligne, tronqué avec « … » s'il manque de place."""

    def __init__(self, text="", name=None):
        super().__init__(objectName=name or "")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.full = ""
        self.setText(text)

    def setText(self, text):
        self.full = text
        self.setToolTip(text)
        self._elide()

    def text(self):
        return self.full

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def _elide(self):
        w = max(self.width(), 40)
        super().setText(QFontMetrics(self.font()).elidedText(self.full, Qt.ElideRight, w))


class FileRow(QFrame):
    """Une ligne de la liste : icône, nom, détail (taille, étape, résultat), état."""
    remove = Signal(object)
    open_results = Signal(object)

    def __init__(self, path):
        super().__init__(objectName="row")
        self.path = path
        self.result = None
        self.size_text = human_size(os.path.getsize(path))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        line = QHBoxLayout()
        line.setContentsMargins(14, 11, 10, 11)
        line.setSpacing(12)
        self.icon = QLabel(objectName="icon")
        self.icon.setFixedSize(30, 30)
        self.icon.setAlignment(Qt.AlignCenter)
        self.icon.setPixmap(wave_pixmap(C["muted"], 16))
        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.name = ElidedLabel(os.path.basename(path), "fileName")
        self.name.setToolTip(path)
        self.sub = ElidedLabel(self.size_text, "small")
        texts.addWidget(self.name)
        texts.addWidget(self.sub)
        self.pct = label("", "pct")
        self.pct.setMinimumWidth(44)
        self.pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.state = label("")
        self.state.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.btn_remove = QToolButton(objectName="remove", text="×")
        self.btn_remove.setToolTip("Retirer de la liste")
        self.btn_remove.setCursor(Qt.PointingHandCursor)
        self.btn_remove.setFixedWidth(22)
        self.btn_remove.clicked.connect(lambda: self.remove.emit(self))
        line.addWidget(self.icon)
        line.addLayout(texts, 1)
        line.addWidget(self.pct)
        line.addWidget(self.state)
        line.addWidget(self.btn_remove)
        outer.addLayout(line)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        outer.addWidget(self.bar)
        self.size = self.sub  # compatibilité
        self._show(sub=self.size_text)

    def _show(self, bar=False, state_text="", state_name="muted", sub=None, sub_name="small"):
        self.bar.setVisible(bar)
        self.pct.setVisible(bar)
        self.state.setVisible(bool(state_text))
        self.state.setText(state_text)
        self.state.setObjectName(state_name)
        repolish(self.state)
        if sub is not None:
            self.sub.setText(sub)
        self.sub.setObjectName(sub_name)
        repolish(self.sub)

    def set_waiting(self):
        self.result = None
        self.setToolTip("")
        self._show(state_text="En attente", sub=self.size_text)

    def set_idle(self):
        self.result = None
        self.setToolTip("")
        self._show(sub=self.size_text)

    def set_progress(self, f: float):
        self._show(bar=True)
        self.bar.setValue(int(f * 1000))
        self.pct.setText(f"{int(f * 100)} %")

    def set_step(self, msg: str):
        if self.result is None:
            self.sub.setText(msg)

    def set_done(self, rep):
        self.result = rep
        self._show(state_text=fmt_ratio(rep.ratio), state_name="ok",
                   sub=f"{human_size(rep.size_in_bytes)} → {human_size(rep.size_out_bytes)}")
        self.setToolTip("Double-cliquez pour revoir le résultat.")

    def set_failed(self, err):
        self.result = err
        self._show(state_text="Échec", state_name="err", sub=err, sub_name="errSub")
        self.setToolTip(err)

    @property
    def is_done(self):
        return self.result is not None and not isinstance(self.result, str)

    def mouseDoubleClickEvent(self, e):
        if self.result is not None:
            self.open_results.emit(self)


def section(title, *widgets, hint=None):
    """Bloc du panneau de réglages : titre discret, contenu, aide facultative."""
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(7)
    v.addWidget(label(title, "section"))
    for w in widgets:
        v.addWidget(w) if isinstance(w, QWidget) else v.addLayout(w)
    if hint is not None:
        v.addWidget(hint)
    return box


def make_list():
    """Cadre arrondi contenant une colonne de lignes, avec défilement."""
    frame = QFrame(objectName="list")
    lf = QVBoxLayout(frame)
    lf.setContentsMargins(1, 1, 1, 1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    inner = QWidget()
    rows = QVBoxLayout(inner)
    rows.setContentsMargins(0, 0, 0, 0)
    rows.setSpacing(0)
    rows.addStretch(1)
    scroll.setWidget(inner)
    lf.addWidget(scroll)
    return frame, rows


# --------------------------------------------------------------------------
class ResultRow(QFrame):
    """Ligne de résultat, dans le style des lignes de la fenêtre principale."""

    def __init__(self, name, rep):
        super().__init__(objectName="row")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 11, 16, 11)
        lay.setSpacing(12)
        failed = isinstance(rep, str)
        icon = QLabel(objectName="icon")
        icon.setFixedSize(30, 30)
        icon.setAlignment(Qt.AlignCenter)
        icon.setPixmap(wave_pixmap(C["err"] if failed else C["muted"], 16))
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(ElidedLabel(name, "fileName"))
        if failed:
            sub, state = ElidedLabel(rep, "errSub"), label("Échec", "err")
        else:
            sub = ElidedLabel(
                f"{human_size(rep.size_in_bytes)} → {human_size(rep.size_out_bytes)}"
                f"  ·  similarité {fmt_pct(rep.similarity_pct)}  ·  bruit {fmt_pct(rep.noise_pct, 2)}",
                "small")
            state = label(fmt_ratio(rep.ratio), "ok")
        texts.addWidget(sub)
        lay.addWidget(icon)
        lay.addLayout(texts, 1)
        lay.addWidget(state)


class ResultsDialog(QDialog):
    """Fenêtre de résultat : la liste des fichiers à gauche, le bilan à droite."""

    def __init__(self, items, parent=None, out_dir=None):
        super().__init__(parent)
        self.setWindowTitle("Résultats")
        self.setModal(True)
        self.resize(860, 520)
        self.setMinimumSize(700, 420)
        ok = [rep for _, rep in items if not isinstance(rep, str)]
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        main = QWidget()
        m = QVBoxLayout(main)
        m.setContentsMargins(28, 24, 28, 24)
        m.setSpacing(16)
        head = QHBoxLayout()
        head.addWidget(label("Compression terminée", "brand"))
        head.addStretch(1)
        head.addWidget(label(f"{len(ok)} sur {len(items)} fichier{'s' if len(items) > 1 else ''}",
                             "muted"))
        m.addLayout(head)
        frame, rows = make_list()
        widgets = [ResultRow(name, rep) for name, rep in items]
        for i, w in enumerate(widgets):
            w.setProperty("last", "true" if i == len(widgets) - 1 else "false")
            rows.insertWidget(rows.count() - 1, w)
        if len(widgets) <= 5:  # hauteur ajustée au contenu, sans vide sous la liste
            frame.setFixedHeight(sum(w.sizeHint().height() for w in widgets) + 4)
        m.addWidget(frame, 1 if len(widgets) > 5 else 0)
        if ok:
            m.addWidget(label("Similarité : part du morceau sans différence perceptible. "
                              "Bruit : énergie de l'écart avec l'original.", "small", wrap=True))
        m.addStretch(0 if len(widgets) > 5 else 1)
        root.addWidget(main, 1)

        side = QFrame(objectName="side")
        side.setFixedWidth(300)
        s = QVBoxLayout(side)
        s.setContentsMargins(22, 24, 22, 22)
        s.setSpacing(18)
        if ok:
            size_in = sum(r.size_in_bytes for r in ok)
            size_out = sum(r.size_out_bytes for r in ok)
            gain = 100 * (1 - size_out / size_in) if size_in else 0
            stats = [("Espace gagné", f"−{fmt_pct(gain, 0)}", "bigValue"),
                     ("Taille totale", f"{human_size(size_in)} → {human_size(size_out)}", "value"),
                     ("Ratio moyen", fmt_ratio(size_in / size_out) if size_out else "–", "value")]
            for title, value, name in stats:
                s.addWidget(section(title, label(value, name)))
        else:
            s.addWidget(section("Bilan", label("Aucun fichier compressé.", "muted", wrap=True)))
        s.addStretch(1)
        if out_dir:
            b_open = QPushButton("Ouvrir le dossier")
            b_open.setCursor(Qt.PointingHandCursor)
            b_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(out_dir)))
            s.addWidget(b_open)
        b_close = QPushButton("Fermer", objectName="primary")
        b_close.setCursor(Qt.PointingHandCursor)
        b_close.setDefault(True)
        b_close.clicked.connect(self.accept)
        s.addWidget(b_close)
        root.addWidget(side)


# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("audiocomp")
        self.resize(940, 620)
        self.setMinimumSize(780, 560)
        self.setAcceptDrops(True)  # dépôt accepté n'importe où dans la fenêtre
        self.rows: list[FileRow] = []
        self.batch: list[FileRow] = []
        self.thread: QThread | None = None
        self.worker: Worker | None = None
        self.outdir: str | None = None
        self.current_step = ""

        central = QWidget(objectName="central")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- colonne des fichiers ---------------------------------------------
        main = QWidget()
        self.main_layout = m = QVBoxLayout(main)
        m.setContentsMargins(28, 24, 28, 24)
        m.setSpacing(14)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(label("audiocomp", "brand"))
        head.addWidget(label(__version__, "version"), 0, Qt.AlignBottom)
        head.addStretch(1)
        self.btn_clear = QPushButton("Vider la liste", objectName="quiet")
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.clicked.connect(self.clear)
        self.lbl_summary = label("", "muted")
        head.addWidget(self.lbl_summary)
        head.addSpacing(10)
        head.addWidget(self.btn_clear)
        m.addLayout(head)

        self.list_frame, self.rows_layout = make_list()
        m.addWidget(self.list_frame, 1)
        self.drop = DropZone()
        self.drop.clicked.connect(self.browse_files)
        m.addWidget(self.drop, 1)
        m.addStretch(0)
        root.addWidget(main, 1)

        # --- panneau de réglages ----------------------------------------------
        side = QFrame(objectName="side")
        side.setFixedWidth(312)
        s = QVBoxLayout(side)
        s.setContentsMargins(22, 24, 22, 20)
        s.setSpacing(18)

        self.formats = PillGroup(FORMATS_UI, "origine")
        self.lbl_format = label("", "small", wrap=True)
        s.addWidget(section("Format", self.formats, hint=self.lbl_format))

        self.profiles = PillGroup(PROFILES_UI, "auto", columns=2)
        self.lbl_profile = label("", "small", wrap=True)
        s.addWidget(section("Qualité", self.profiles, hint=self.lbl_profile))

        self.ck_bits = QCheckBox("Réduction de bits (FLAC)")
        self.ck_bits.setToolTip("Retire les bits de poids faible inaudibles : FLAC environ 33 % plus petit.")
        self.ck_lissage = QCheckBox("Lissage des fréquences")
        self.ck_lissage.setToolTip("Expérimental : lisse les amplitudes là où l'oreille ne perçoit pas la différence.")
        self.ck_fusion = QCheckBox("Fusion des fréquences")
        self.ck_fusion.setToolTip("Expérimental : met à zéro les raies masquées les plus faibles.")
        s.addWidget(section("Traitements", self.ck_bits, self.ck_lissage, self.ck_fusion))

        dest = QHBoxLayout()
        dest.setSpacing(10)
        self.lbl_dir = ElidedLabel("À côté des originaux")
        self.btn_dir_reset = QPushButton("Rétablir", objectName="quiet")
        self.btn_dir_reset.setCursor(Qt.PointingHandCursor)
        self.btn_dir_reset.clicked.connect(self.reset_outdir)
        self.btn_dir_reset.hide()
        self.btn_dir = QPushButton("Changer", objectName="link")
        self.btn_dir.setCursor(Qt.PointingHandCursor)
        self.btn_dir.clicked.connect(self.choose_outdir)
        dest.addWidget(self.lbl_dir, 1)
        dest.addWidget(self.btn_dir_reset)
        dest.addWidget(self.btn_dir)
        s.addWidget(section("Destination", dest))
        s.addStretch(1)

        self.btn_go = QPushButton("Compresser", objectName="primary")
        self.btn_go.setCursor(Qt.PointingHandCursor)
        self.btn_go.setMinimumHeight(40)
        self.btn_go.clicked.connect(self.start_or_cancel)
        self.total_bar = QProgressBar(objectName="total")
        self.total_bar.setRange(0, 100)
        self.total_bar.setTextVisible(False)
        self.lbl_status = label("", "small", wrap=True)
        self.lbl_status.setAlignment(Qt.AlignCenter)
        foot = QVBoxLayout()
        foot.setSpacing(9)
        foot.addWidget(self.btn_go)
        foot.addWidget(self.total_bar)
        foot.addWidget(self.lbl_status)
        s.addLayout(foot)
        root.addWidget(side)

        self.formats.changed.connect(self.sync_options)
        self.profiles.changed.connect(self.sync_options)
        self.refresh()

    # ---------------------------------------------------------------- glisser-déposer
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and not self.is_running():
            e.acceptProposedAction()
            self.drop.set_hover(True)
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.drop.set_hover(False)

    def dropEvent(self, e):
        self.drop.set_hover(False)
        self.add_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
        e.acceptProposedAction()

    # ---------------------------------------------------------------- liste
    @property
    def files(self):
        return [r.path for r in self.rows]

    @property
    def results(self):
        return {r.path: r.result for r in self.rows if r.result is not None}

    def add_paths(self, paths):
        found, ignored = expand_paths(paths)
        added = 0
        for p in map(os.path.abspath, found):
            if p in self.files:
                continue
            row = FileRow(p)
            row.remove.connect(self.remove_row)
            row.open_results.connect(lambda r: self.show_results([r]))
            self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)
            self.rows.append(row)
            added += 1
        self.lbl_status.setText(f"{ignored} fichier{'s' if ignored > 1 else ''} ignoré"
                                f"{'s' if ignored > 1 else ''} : ce n'est pas de l'audio."
                                if ignored else "")
        self.refresh()
        return added

    def remove_row(self, row):
        if self.is_running():
            return
        self.rows.remove(row)
        row.deleteLater()
        self.refresh()

    def clear(self):
        if self.is_running():
            return
        for r in self.rows:
            r.deleteLater()
        self.rows = []
        self.lbl_status.setText("")
        self.refresh()

    def browse_files(self):
        if self.is_running():
            return
        pattern = " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS))
        paths, _ = QFileDialog.getOpenFileNames(self, "Fichiers audio", "",
                                                f"Audio ({pattern});;Tous les fichiers (*)")
        self.add_paths(paths)

    def refresh(self):
        """Met à jour l'affichage selon la liste (vide ou non) et l'état."""
        has = bool(self.rows)
        running = self.is_running()
        self.drop.set_compact(has)
        self.list_frame.setVisible(has)
        self.main_layout.setStretchFactor(self.drop, 0 if has else 1)
        # la liste prend la hauteur de son contenu ; au-delà, elle défile
        content = sum(r.sizeHint().height() for r in self.rows) + 10
        self.list_frame.setMaximumHeight(max(content, 60))
        for i, r in enumerate(self.rows):
            r.setProperty("last", "true" if i == len(self.rows) - 1 else "false")
            repolish(r)
            r.btn_remove.setVisible(not running)
        total = sum(os.path.getsize(p) for p in self.files if os.path.exists(p))
        n = len(self.rows)
        self.lbl_summary.setText(f"{n} fichier{'s' if n > 1 else ''} · {human_size(total)}"
                                 if has else "")
        self.btn_clear.setVisible(has and not running)
        self.btn_go.setEnabled(running or any(not r.is_done for r in self.rows))
        self.btn_go.setText("Annuler" if running else "Compresser")
        self.btn_go.setProperty("running", "true" if running else "false")
        repolish(self.btn_go)
        self.total_bar.setVisible(running)
        for w in (self.formats, self.ck_lissage, self.ck_fusion, self.btn_dir, self.btn_dir_reset):
            w.setEnabled(not running)
        self.drop.setEnabled(not running)
        self.sync_options()

    # ---------------------------------------------------------------- réglages
    def sync_options(self, *_):
        fmt = self.formats.value()
        running = self.is_running()
        self.lbl_format.setText(dict((k, h) for k, _, h in FORMATS_UI)[fmt])
        profile_on = fmt != "flac"       # « Origine » : s'applique aux fichiers avec perte
        bits_on = fmt in ("flac", "origine")  # « Origine » : s'applique aux fichiers FLAC
        self.profiles.setEnabled(profile_on and not running)
        self.lbl_profile.setText("Sans objet pour un format sans perte." if not profile_on else
                                 dict((k, h) for k, _, h in PROFILES_UI)[self.profiles.value()])
        self.ck_bits.setEnabled(bits_on and not running)
        if not bits_on:
            self.ck_bits.setChecked(False)

    def choose_outdir(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier de destination")
        if d:
            self.outdir = d
            self.lbl_dir.setText(d)
            self.btn_dir_reset.show()

    def reset_outdir(self):
        self.outdir = None
        self.lbl_dir.setText("À côté des originaux")
        self.btn_dir_reset.hide()

    def settings(self):
        fmt = self.formats.value()
        profile = "transparent" if fmt == "flac" else self.profiles.value()
        lopts = dict(fusion=self.ck_fusion.isChecked(), bits=self.ck_bits.isChecked(),
                     lissage_bark=18 if self.ck_lissage.isChecked() else None)
        return {
            "format": fmt, "profile": profile, "outdir": self.outdir,
            "lissage_on": lopts["fusion"] or lopts["bits"] or lopts["lissage_bark"] is not None,
            "lissage_opts": lopts,
        }

    # ---------------------------------------------------------------- traitement
    def is_running(self):
        return self.thread is not None

    def start_or_cancel(self):
        if self.is_running():
            self.worker.cancel()
            self.lbl_status.setText("Annulation après le fichier en cours…")
        else:
            self.start()

    def start(self):
        if not self.rows or self.is_running():
            return
        self.batch = [r for r in self.rows if not r.is_done]
        if not self.batch:
            return
        for r in self.batch:
            r.set_waiting()
        jobs = [(self.rows.index(r), r.path) for r in self.batch]
        self.thread = QThread(self)
        self.worker = Worker(jobs, self.settings())
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.started.connect(lambda i: self.on_pct(i, 0.0))
        self.worker.pct.connect(self.on_pct)
        self.worker.step.connect(self.on_step)
        self.worker.done.connect(self.on_done)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_finished)
        self.current_step = ""
        self.refresh()
        self.update_total()
        self.thread.start()

    @Slot(int, float)
    def on_pct(self, i, f):
        self.rows[i].set_progress(f)
        self.update_total(f)

    @Slot(int, str)
    def on_step(self, i, msg):
        self.current_step = msg
        self.rows[i].set_step(msg)
        self.update_total(self.rows[i].bar.value() / 1000)

    @Slot(int, object)
    def on_done(self, i, rep):
        self.rows[i].set_done(rep)
        self.update_total()

    @Slot(int, str)
    def on_failed(self, i, err):
        self.rows[i].set_failed(err)
        self.update_total()

    def total_pct(self, current_fraction=0.0) -> int:
        """Avancement global du lot : fichiers finis + fraction du fichier en cours."""
        n = len(self.batch)
        finished = sum(1 for r in self.batch if r.result is not None)
        part = current_fraction if finished < n else 0.0
        return int(100 * (finished + part) / n) if n else 0

    def update_total(self, current_fraction=0.0):
        if not self.is_running() or not self.batch:
            return
        n = len(self.batch)
        finished = sum(1 for r in self.batch if r.result is not None)
        pct = self.total_pct(current_fraction)
        self.total_bar.setValue(pct)
        self.lbl_status.setText(f"{pct} %  ·  fichier {min(finished + 1, n)} sur {n}")

    @Slot()
    def on_finished(self):
        self.thread.quit()
        self.thread.wait()
        self.thread = self.worker = None
        self.current_step = ""
        ok = sum(1 for r in self.batch if r.is_done)
        for r in self.batch:
            if r.result is None:
                r.set_idle()  # lot annulé avant ce fichier
        self.refresh()
        n = len(self.batch)
        self.lbl_status.setText(f"Terminé : {ok} sur {n} fichier{'s' if n > 1 else ''}.")
        self.show_results([r for r in self.batch if r.result is not None])

    def show_results(self, rows):
        items = [(os.path.basename(r.path), r.result) for r in rows if r.result is not None]
        if not items:
            return
        first_ok = next((r for r in rows if r.is_done), None)
        out_dir = os.path.dirname(first_ok.result.output) if first_ok else None
        ResultsDialog(items, self, out_dir).exec()

    def closeEvent(self, e):
        if self.is_running():
            ok = QMessageBox.question(
                self, "audiocomp",
                "Une compression est en cours. Quitter après le fichier en cours ?")
            if ok != QMessageBox.Yes:
                e.ignore()
                return
            self.worker.cancel()
            self.lbl_status.setText("Fin du fichier en cours avant fermeture…")
            QApplication.processEvents()
            self.thread.quit()
            self.thread.wait()
        e.accept()


def run(paths=None):
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("audiocomp")
    app.setDesktopFileName("audiocomp")  # associe la fenêtre au lanceur sous Linux
    app.setWindowIcon(QIcon(os.path.join(ASSETS, "icon.png")))
    apply_theme(app)
    w = MainWindow()
    if paths:
        w.add_paths(paths)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
