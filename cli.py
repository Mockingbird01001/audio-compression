"""Interface en ligne de commande.

    python audiocomp.py fichier.mp3                 # -> fichier.opus (profil transparent)
    python audiocomp.py dossier/ -f mp3 -p equilibre -o sortie/
    python audiocomp.py --compare original.wav encode.mp3
    python audiocomp.py album/ -p auto -f opus      # débit minimal inaudible
    python audiocomp.py f.wav -f flac --reduction-bits   # FLAC quasi sans perte
    python audiocomp.py                           # sans argument : interface graphique
"""
import argparse
import json
import os
import sys

from core import __version__
from core import (AUDIO_EXTENSIONS, FORMATS, LOSSLESS, PROFILES, AudioError, compress,
                   format_report, measure, same_format_ext)


def _collect(inputs):
    files = []
    for p in inputs:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files += [os.path.join(root, n) for n in sorted(names)
                          if os.path.splitext(n)[1].lower() in AUDIO_EXTENSIONS]
        else:
            files.append(p)
    return files


def _parse_cutoff(v):
    if v in ("auto", "none", "0"):
        return {"auto": "auto", "none": None, "0": None}[v]
    return float(v)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="audiocomp.py",
                                 description="Réduit la taille de fichiers audio de façon quasi inaudible.")
    ap.add_argument("inputs", nargs="*", help="fichiers ou dossiers audio (tout format lu par ffmpeg)")
    ap.add_argument("-f", "--format", default="opus", choices=[e[1:] for e in FORMATS] + ["origine"],
                    help="format de sortie ; « origine » garde le format et l'extension "
                         "de chaque fichier (défaut : opus)")
    ap.add_argument("-p", "--profile", default="transparent", choices=list(PROFILES) + ["auto"],
                    help="profil qualité/taille ; 'auto' cherche le plus petit débit inaudible "
                         "(défaut : transparent)")
    ap.add_argument("--cible", type=float, default=-10.0,
                    help="profil auto : NMR total maximal en dB (défaut -10 ; -15 = plus prudent)")
    ap.add_argument("--max-perturbe", type=float, default=1.0,
                    help="profil auto : %% maximal de trames perturbées (défaut 1)")
    g = ap.add_argument_group("fusion et lissage des fréquences (guidés par le masquage)")
    g.add_argument("--lissage", action="store_true",
                   help="lisse les amplitudes dans les bandes critiques >= 18 Bark")
    g.add_argument("--fusion", action="store_true",
                   help="fusionne (met à zéro) les raies masquées les plus faibles")
    g.add_argument("--reduction-bits", action="store_true",
                   help="retire les bits de poids faible inaudibles (gain réel en FLAC)")
    g.add_argument("--marge", type=float, default=6.0,
                   help="marge de sécurité sous le seuil de masquage, en dB (défaut 6)")
    ap.add_argument("-c", "--cutoff", default="auto", type=_parse_cutoff,
                    help="coupure du passe-bas en Hz, 'none' pour désactiver, 'auto' = profil")
    ap.add_argument("-o", "--outdir", help="dossier de sortie (défaut : à côté de la source)")
    ap.add_argument("--no-eval", action="store_true", help="ne pas mesurer la qualité")
    ap.add_argument("--json", help="écrit les rapports de mesure dans ce fichier JSON")
    ap.add_argument("--compare", nargs=2, metavar=("ORIGINAL", "ENCODE"),
                    help="mesure seulement la différence entre deux fichiers existants")
    ap.add_argument("--gui", action="store_true", help="ouvre l'interface graphique")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)

    if a.gui:
        from gui import run
        return run(a.inputs)

    reports = []
    try:
        if a.compare:
            r = measure(*a.compare)
            print(format_report(r))
            reports.append(r.to_dict())
        else:
            files = _collect(a.inputs)
            if not files:
                ap.error("aucun fichier audio fourni (ou utilisez --gui)")
            for src in files:
                base = os.path.splitext(os.path.basename(src))[0]
                outdir = a.outdir or os.path.dirname(os.path.abspath(src))
                os.makedirs(outdir, exist_ok=True)
                ext = same_format_ext(src) if a.format == "origine" else "." + a.format
                out = os.path.join(outdir, f"{base}{ext}")
                if os.path.abspath(out) == os.path.abspath(src):
                    out = os.path.join(outdir, f"{base}.compressed{ext}")
                profile = "transparent" if FORMATS[ext][0] in LOSSLESS else a.profile
                use_l = a.lissage or a.fusion or a.reduction_bits
                lopts = dict(marge_db=a.marge, fusion=a.fusion, bits=a.reduction_bits,
                             lissage_bark=18 if a.lissage else None)
                r = compress(src, out, profile, a.cutoff, evaluate=not a.no_eval,
                             progress=lambda m: print(f"  … {m}", file=sys.stderr),
                             lissage=use_l, lissage_opts=lopts,
                             cible_nmr=a.cible, max_perturbe_pct=a.max_perturbe)
                if r:
                    print(format_report(r), end="\n\n")
                    reports.append(r.to_dict())
                else:
                    print(f"{src} -> {out}")
    except AudioError as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 1

    if a.json and reports:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(reports, fh, ensure_ascii=False, indent=2)
    return 0
