"""
Interface graphique d'audiocomp (Qt / PySide6).

Un seul écran : on dépose ses fichiers, on choisit le format, on compresse.
Chaque fichier affiche son pourcentage d'avancement ; à la fin, une fenêtre
donne le ratio de compression, la similarité avec l'original et le bruit.
"""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QThread, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from core import AUDIO_EXTENSIONS, AudioError, __version__, compress

# (clé, libellé de la pastille, phrase d'aide)
FORMATS_UI = [
    ("opus", "Opus", "Le plus compact. Lu par les navigateurs, Android, VLC…"),
    ("mp3", "MP3", "Compatible avec tous les lecteurs."),
    ("m4a", "AAC", "Format des appareils Apple."),
    ("flac", "FLAC", "Sans perte : identique à l'original, gain plus modeste."),
]
PROFILES_UI = [
    ("auto", "Auto", "Le plus petit débit dont la différence reste inaudible (plus lent)."),
    ("transparent", "Maximale", "Débit fixe élevé, marge de sécurité maximale."),
    ("equilibre", "Équilibrée", "Débit moyen, coupure à 18 kHz."),
    ("compact", "Compacte", "Débit réduit, coupure à 16 kHz."),
]

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# Charte inspirée de nonote.fr, version sobre : papier, encre, une touche d'orange.
C = {
    "ink": "#1c1c1c", "paper": "#f5f4f0", "surface": "#ffffff", "line": "#e0dfdb",
    "brand": "#ff5623", "brand_contrast": "#cc441c", "brand_text": "#c2421a",
    "muted": "#6a6a6a", "muted_light": "#a3a3a0", "green_text": "#237a57",
    "tint": "#fff1eb", "control": "#b9b8b3",
}
SANS, SERIF = "Space Grotesk", "Instrument Serif"


def _asset(name):
    return os.path.join(ASSETS, name).replace(os.sep, "/")


STYLE = """
QMainWindow, QWidget#central, QDialog {{ background: {paper}; }}
QWidget {{ color: {ink}; font-family: "{sans}"; font-size: 10pt; }}
QToolTip {{ background: {ink}; color: {paper}; border: none; padding: 6px 9px; }}

QLabel#brand {{ font-size: 15pt; font-weight: 700; }}
QLabel#muted {{ color: {muted}; }}
QLabel#title {{ font-size: 20pt; font-weight: 700; }}

QFrame#drop {{ background: {surface}; border: 2px dashed {control}; border-radius: 20px; }}
QFrame#drop:hover, QFrame#drop[hover="true"] {{ border-color: {brand}; background: {tint}; }}
QFrame#drop QLabel {{ background: transparent; }}
QLabel#dropTitle {{ font-size: 14pt; font-weight: 700; }}
QLabel#dropArrow {{ font-size: 22pt; font-weight: 700; color: {brand}; }}

QFrame#list {{ background: {surface}; border: 1px solid {line}; border-radius: 16px; }}
QFrame#row {{ background: transparent; border: none; border-bottom: 1px solid {line}; }}
QFrame#row[last="true"] {{ border-bottom: none; }}
QFrame#row QLabel {{ background: transparent; }}
QLabel#fileName {{ font-weight: 600; }}
QLabel#ok {{ color: {green_text}; font-weight: 600; }}
QLabel#err {{ color: {brand_text}; font-weight: 600; }}
QLabel#pct {{ font-weight: 700; color: {brand_text}; }}
QToolButton#remove {{ border: none; color: {muted}; font-size: 13pt; padding: 0 4px; background: transparent; }}
QToolButton#remove:hover {{ color: {ink}; }}

QPushButton {{ background: transparent; color: {ink}; border: 1.5px solid {line};
              border-radius: 16px; padding: 6px 16px; min-height: 20px; font-weight: 600; }}
QPushButton:hover {{ border-color: {ink}; }}
QPushButton:disabled {{ color: {muted_light}; border-color: {line}; }}
QPushButton#pill {{ background: {surface}; padding: 6px 18px; }}
QPushButton#pill:checked {{ background: {ink}; color: {paper}; border-color: {ink}; }}
QPushButton#primary {{ background: {brand_contrast}; color: #ffffff; border: none;
                      border-radius: 18px; padding: 8px 28px; min-height: 20px; }}
QPushButton#primary:hover {{ background: #b33a17; }}
QPushButton#primary:disabled {{ background: #e6b5a6; }}
QPushButton#primary[running="true"] {{ background: {ink}; }}
QPushButton#link {{ border: none; padding: 4px 2px; color: {muted}; font-weight: 500; }}
QPushButton#link:hover {{ color: {ink}; }}
QToolButton#toggle {{ border: none; background: transparent; color: {ink}; font-weight: 600;
                     padding: 4px 0; }}

QFrame#advanced {{ background: {surface}; border: 1px solid {line}; border-radius: 16px; }}
QFrame#advanced QLabel {{ background: transparent; }}
QCheckBox {{ spacing: 10px; background: transparent; }}
QCheckBox:disabled {{ color: {muted_light}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1.5px solid {control};
    border-radius: 6px; background: {surface}; }}
QCheckBox::indicator:hover {{ border-color: {ink}; }}
QCheckBox::indicator:checked {{ background: {brand_contrast}; border-color: {brand_contrast};
    image: url({check}); }}
QCheckBox::indicator:disabled {{ background: {paper}; border-color: {line}; }}

QProgressBar {{ background: {line}; border: none; border-radius: 3px; max-height: 6px;
    min-height: 6px; color: transparent; }}
QProgressBar::chunk {{ background: {brand}; border-radius: 3px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {line}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}

QFrame#metric {{ background: {surface}; border: 1px solid {line}; border-radius: 16px; }}
QFrame#metric QLabel {{ background: transparent; }}
QLabel#metricValue {{ font-size: 24pt; font-weight: 700; }}
QLabel#metricValueAccent {{ font-size: 24pt; font-weight: 700; color: {brand_text}; }}
QLabel#metricName {{ font-size: 8pt; font-weight: 600; color: {muted}; }}
""".format(sans=SANS, check=_asset("check.svg"), **C)


def serif(text, color=C["brand_text"], size_pt=None):
    """Mot d'accent en Instrument Serif italique."""
    size = f" font-size:{size_pt}pt;" if size_pt else ""
    return (f'<span style="font-family:\'{SERIF}\'; font-style:italic; font-weight:400;{size} '
            f'color:{color};">{text}</span>')


def caps(text, object_name="metricName"):
    """Petite étiquette en capitales espacées."""
    lb = QLabel(text.upper(), objectName=object_name)
    f = lb.font()
    f.setLetterSpacing(QFont.AbsoluteSpacing, 2.0)
    lb.setFont(f)
    return lb


def apply_theme(app):
    """Palette complète, indépendante du thème du système (clair ou sombre)."""
    for f in ("SpaceGrotesk.ttf", "InstrumentSerif-Italic.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(ASSETS, "fonts", f))
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:  # Qt < 6.8
        pass
    app.setStyle("Fusion")
    pal = QPalette()
    roles = {
        QPalette.Window: C["paper"], QPalette.WindowText: C["ink"], QPalette.Base: C["surface"],
        QPalette.AlternateBase: C["paper"], QPalette.Text: C["ink"], QPalette.Button: C["surface"],
        QPalette.ButtonText: C["ink"], QPalette.BrightText: "#ffffff",
        QPalette.Highlight: C["brand_contrast"], QPalette.HighlightedText: "#ffffff",
        QPalette.ToolTipBase: C["ink"], QPalette.ToolTipText: C["paper"],
        QPalette.PlaceholderText: C["muted"], QPalette.Link: C["brand_text"],
        QPalette.Light: C["surface"], QPalette.Midlight: C["paper"], QPalette.Mid: C["line"],
        QPalette.Dark: C["control"], QPalette.Shadow: C["muted_light"],
    }
    for role, col in roles.items():
        pal.setColor(role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(C["muted_light"]))
    app.setPalette(pal)
    app.setFont(QFont(SANS, 10))
    app.setStyleSheet(STYLE)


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
    d = outdir or os.path.dirname(os.path.abspath(src))
    base = os.path.splitext(os.path.basename(src))[0]
    out = os.path.join(d, f"{base}.{fmt}")
    if os.path.abspath(out) == os.path.abspath(src):
        out = os.path.join(d, f"{base}.compressed.{fmt}")
    return out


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
                os.makedirs(os.path.dirname(out), exist_ok=True)
                rep = compress(src, out, s["profile"],
                               progress=lambda m, r=row: self.step.emit(r, m),
                               fraction=lambda f, r=row: self.pct.emit(r, f),
                               lissage=s["lissage_on"], lissage_opts=s["lissage_opts"])
                self.done.emit(row, rep)
            except (AudioError, ValueError, OSError) as e:
                self.failed.emit(row, str(e))
            except Exception as e:  # noqa: BLE001 — une erreur imprévue ne doit pas bloquer le lot
                self.failed.emit(row, f"erreur inattendue ({type(e).__name__}) : {e}")
        self.finished.emit()


# --------------------------------------------------------------------------
class PillGroup(QWidget):
    """Choix exclusif présenté en pastilles."""
    changed = Signal(str)

    def __init__(self, options, value):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for key, text, *_ in options:
            b = QPushButton(text, objectName="pill")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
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
        lay.setSpacing(2)
        self.arrow = QLabel("↓", objectName="dropArrow")
        self.title = QLabel("", objectName="dropTitle")
        self.sub = QLabel("ou cliquez pour parcourir", objectName="muted")
        for w in (self.arrow, self.title, self.sub):
            w.setAlignment(Qt.AlignCenter)
            lay.addWidget(w)
        self.set_compact(False)

    def set_compact(self, compact: bool):
        """Grande zone tant qu'il n'y a pas de fichier, bandeau fin ensuite."""
        self.arrow.setVisible(not compact)
        self.sub.setVisible(not compact)
        if compact:
            self.setFixedHeight(56)
        else:  # occupe toute la hauteur libre tant que la liste est vide
            self.setMinimumHeight(220)
            self.setMaximumHeight(16777215)
        self.title.setText("+  Ajouter d'autres fichiers" if compact else
                           f"Déposez vos fichiers audio {serif('ici', size_pt=17)}")
        self.title.setStyleSheet("font-size: 10.5pt; font-weight: 600;" if compact else "")

    def set_hover(self, on: bool):
        self.setProperty("hover", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e):
        self.clicked.emit()


class FileRow(QFrame):
    """Une ligne de la liste : nom, taille, état (pourcentage ou résultat)."""
    remove = Signal(object)
    open_results = Signal(object)

    def __init__(self, path):
        super().__init__(objectName="row")
        self.path = path
        self.result = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 10, 10)
        lay.setSpacing(12)
        name = QLabel(os.path.basename(path), objectName="fileName")
        name.setToolTip(path)
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.size = QLabel(human_size(os.path.getsize(path)), objectName="muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFixedWidth(120)
        self.bar.setTextVisible(False)
        self.pct = QLabel("", objectName="pct")
        self.pct.setMinimumWidth(44)
        self.pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.state = QLabel("")
        self.state.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.btn_remove = QToolButton(objectName="remove", text="×")
        self.btn_remove.setToolTip("Retirer de la liste")
        self.btn_remove.setCursor(Qt.PointingHandCursor)
        self.btn_remove.clicked.connect(lambda: self.remove.emit(self))
        for w in (self.size, self.bar, self.pct, self.state, self.btn_remove):
            lay.addWidget(w)
        lay.insertWidget(0, name, 1)
        self.set_waiting()

    def _show(self, bar=False, state_text="", state_name="muted"):
        self.bar.setVisible(bar)
        self.pct.setVisible(bar)
        self.state.setVisible(bool(state_text))
        self.state.setText(state_text)
        self.state.setObjectName(state_name)
        self.state.style().unpolish(self.state)
        self.state.style().polish(self.state)

    def set_waiting(self):
        self.result = None
        self._show(state_text="En attente")

    def set_progress(self, f: float):
        self._show(bar=True)
        self.bar.setValue(int(f * 1000))
        self.pct.setText(f"{int(f * 100)} %")

    def set_done(self, rep):
        self.result = rep
        self._show(state_text=f"✓  {fmt_ratio(rep.ratio)}", state_name="ok")
        self.setToolTip("Double-cliquez pour revoir le résultat.")

    def set_failed(self, err):
        self.result = err
        self._show(state_text="Échec", state_name="err")
        self.setToolTip(err)

    @property
    def is_done(self):
        return self.result is not None and not isinstance(self.result, str)

    def mouseDoubleClickEvent(self, e):
        if self.result is not None:
            self.open_results.emit(self)


# --------------------------------------------------------------------------
class ResultsDialog(QDialog):
    """Fenêtre modale : ratio de compression, similarité, bruit."""

    def __init__(self, items, parent=None, out_dir=None):
        super().__init__(parent)
        self.setWindowTitle("Résultat")
        self.setModal(True)
        self.setMinimumWidth(620)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.setSpacing(14)
        outer.addWidget(QLabel(f"Compression {serif('terminée', size_pt=23)}", objectName="title"))

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        for name, rep in items:
            lay.addWidget(QLabel(name, objectName="fileName"))
            if isinstance(rep, str):
                lay.addWidget(QLabel("Échec : " + rep, wordWrap=True, objectName="err"))
                continue
            row = QHBoxLayout()
            row.setSpacing(10)
            metrics = [
                ("ratio", fmt_ratio(rep.ratio), "metricValueAccent",
                 f"{human_size(rep.size_in_bytes)} → {human_size(rep.size_out_bytes)}"),
                ("similarité", fmt_pct(rep.similarity_pct), "metricValue",
                 "du morceau sans différence perceptible"),
                ("bruit", fmt_pct(rep.noise_pct, 2), "metricValue",
                 "écart d'énergie avec l'original"),
            ]
            for title, value, value_name, hint in metrics:
                fr = QFrame(objectName="metric")
                v = QVBoxLayout(fr)
                v.setContentsMargins(16, 12, 16, 14)
                v.setSpacing(2)
                v.addWidget(caps(title))
                v.addWidget(QLabel(value, objectName=value_name))
                h = QLabel(hint, wordWrap=True, objectName="muted")
                h.setMinimumWidth(140)
                v.addWidget(h)
                row.addWidget(fr, 1)
            lay.addLayout(row)
        if len(items) > 2:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(body)
            area.setMinimumHeight(420)
            outer.addWidget(area, 1)
        else:
            outer.addWidget(body)

        bl = QHBoxLayout()
        bl.addStretch(1)
        if out_dir:
            b_open = QPushButton("Ouvrir le dossier")
            b_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(out_dir)))
            bl.addWidget(b_open)
        b_close = QPushButton("Fermer", objectName="primary")
        b_close.setDefault(True)
        b_close.clicked.connect(self.accept)
        bl.addWidget(b_close)
        outer.addLayout(bl)


# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"audiocomp {__version__}")
        self.resize(760, 720)
        self.setMinimumSize(620, 560)
        self.setAcceptDrops(True)  # dépôt accepté n'importe où dans la fenêtre
        self.rows: list[FileRow] = []
        self.batch: list[FileRow] = []
        self.thread: QThread | None = None
        self.worker: Worker | None = None
        self.outdir: str | None = None
        self.current_step = ""

        central = QWidget(objectName="central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(16)

        head = QHBoxLayout()
        head.addWidget(QLabel("audiocomp", objectName="brand"))
        head.addStretch(1)
        self.lbl_summary = QLabel("", objectName="muted")
        head.addWidget(self.lbl_summary)
        root.addLayout(head)

        self.drop = DropZone()
        self.drop.clicked.connect(self.browse_files)
        root.addWidget(self.drop, 1)

        # --- liste des fichiers ---------------------------------------------
        self.list_frame = QFrame(objectName="list")
        lf = QVBoxLayout(self.list_frame)
        lf.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self.rows_layout = QVBoxLayout(inner)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        self.rows_layout.addStretch(1)
        scroll.setWidget(inner)
        lf.addWidget(scroll)
        root.addWidget(self.list_frame, 1)

        # --- format ------------------------------------------------------------
        self.formats = PillGroup(FORMATS_UI, "opus")
        root.addWidget(self.formats)
        self.lbl_format = QLabel("", objectName="muted")
        root.addWidget(self.lbl_format)

        # --- options avancées (repliées) ---------------------------------------
        self.btn_adv = QToolButton(objectName="toggle")
        self.btn_adv.setCheckable(True)
        self.btn_adv.setCursor(Qt.PointingHandCursor)
        self.btn_adv.toggled.connect(self.toggle_advanced)
        root.addWidget(self.btn_adv)

        self.adv = QFrame(objectName="advanced")
        av = QVBoxLayout(self.adv)
        av.setContentsMargins(18, 14, 18, 14)
        av.setSpacing(8)
        av.addWidget(caps("qualité"))
        self.profiles = PillGroup(PROFILES_UI, "auto")
        av.addWidget(self.profiles)
        self.lbl_profile = QLabel("", objectName="muted", wordWrap=True)
        av.addWidget(self.lbl_profile)
        av.addSpacing(6)
        av.addWidget(caps("traitements"))
        self.ck_bits = QCheckBox("Réduction de bits inaudibles (FLAC, −33 %)")
        self.ck_lissage = QCheckBox("Lissage des fréquences (expérimental)")
        self.ck_fusion = QCheckBox("Fusion des fréquences (expérimental)")
        for c in (self.ck_bits, self.ck_lissage, self.ck_fusion):
            av.addWidget(c)
        av.addSpacing(6)
        av.addWidget(caps("destination"))
        dest = QHBoxLayout()
        self.lbl_dir = QLabel("À côté des fichiers d'origine")
        self.lbl_dir.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.btn_dir = QPushButton("Changer…")
        self.btn_dir.clicked.connect(self.choose_outdir)
        self.btn_dir_reset = QPushButton("Rétablir", objectName="link")
        self.btn_dir_reset.clicked.connect(self.reset_outdir)
        self.btn_dir_reset.hide()
        dest.addWidget(self.lbl_dir, 1)
        dest.addWidget(self.btn_dir_reset)
        dest.addWidget(self.btn_dir)
        av.addLayout(dest)
        root.addWidget(self.adv)

        # --- action -----------------------------------------------------------
        act = QHBoxLayout()
        act.setSpacing(12)
        self.lbl_status = QLabel("", objectName="muted")
        self.lbl_status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.btn_clear = QPushButton("Vider la liste", objectName="link")
        self.btn_clear.clicked.connect(self.clear)
        self.btn_go = QPushButton("Compresser  →", objectName="primary")
        self.btn_go.setCursor(Qt.PointingHandCursor)
        self.btn_go.clicked.connect(self.start_or_cancel)
        act.addWidget(self.lbl_status, 1)
        act.addWidget(self.btn_clear)
        act.addWidget(self.btn_go)
        root.addLayout(act)

        self.formats.changed.connect(self.sync_options)
        self.profiles.changed.connect(self.sync_options)
        self.toggle_advanced(False)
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
        self.lbl_status.setText(f"{ignored} fichier(s) ignoré(s) : ce n'est pas de l'audio."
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
        for i, r in enumerate(self.rows):
            r.setProperty("last", "true" if i == len(self.rows) - 1 else "false")
            r.style().unpolish(r)
            r.style().polish(r)
            r.btn_remove.setVisible(not running)
        total = sum(os.path.getsize(p) for p in self.files if os.path.exists(p))
        self.lbl_summary.setText(f"{len(self.rows)} fichier(s) · {human_size(total)}" if has else "")
        self.btn_clear.setVisible(has and not running)
        self.btn_go.setEnabled(running or any(not r.is_done for r in self.rows))
        self.btn_go.setText("Annuler" if running else "Compresser  →")
        self.btn_go.setProperty("running", "true" if running else "false")
        self.btn_go.style().unpolish(self.btn_go)
        self.btn_go.style().polish(self.btn_go)
        for w in (self.formats, self.ck_lissage, self.ck_fusion, self.btn_dir, self.btn_dir_reset):
            w.setEnabled(not running)
        self.drop.setEnabled(not running)
        self.sync_options()

    # ---------------------------------------------------------------- réglages
    def toggle_advanced(self, on):
        self.adv.setVisible(on)
        self.btn_adv.setText(("▾" if on else "▸") + "  Options avancées")

    def sync_options(self, *_):
        fmt = self.formats.value()
        lossless = fmt == "flac"
        running = self.is_running()
        self.lbl_format.setText(dict((k, h) for k, _, h in FORMATS_UI)[fmt])
        self.profiles.setEnabled(not lossless and not running)
        self.lbl_profile.setText("Sans objet pour un format sans perte." if lossless else
                                 dict((k, h) for k, _, h in PROFILES_UI)[self.profiles.value()])
        self.ck_bits.setEnabled(lossless and not running)
        if not lossless:
            self.ck_bits.setChecked(False)

    def choose_outdir(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier de destination")
        if d:
            self.outdir = d
            self.lbl_dir.setText(d)
            self.lbl_dir.setToolTip(d)
            self.btn_dir_reset.show()

    def reset_outdir(self):
        self.outdir = None
        self.lbl_dir.setText("À côté des fichiers d'origine")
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
        text = f"{self.total_pct(current_fraction)} %  ·  fichier {min(finished + 1, n)}/{n}"
        if self.current_step:
            text += f"  ·  {self.current_step}"
        self.lbl_status.setText(text)

    @Slot()
    def on_finished(self):
        self.thread.quit()
        self.thread.wait()
        self.thread = self.worker = None
        self.current_step = ""
        ok = sum(1 for r in self.batch if r.is_done)
        for r in self.batch:
            if r.result is None:
                r.set_waiting()  # lot annulé avant ce fichier
        self.refresh()
        self.lbl_status.setText(f"Terminé : {ok}/{len(self.batch)} fichier(s) compressé(s).")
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
    apply_theme(app)
    w = MainWindow()
    if paths:
        w.add_paths(paths)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
