"""
Recherche automatique du débit minimal inaudible.

Les encodeurs du marché appliquent un débit ou une qualité fixés à l'avance,
identiques pour tous les morceaux. Ici, chaque fichier est encodé à plusieurs
réglages ; le modèle psychoacoustique mesure le NMR de chaque essai, et une
dichotomie retient le réglage le plus économe qui respecte la cible :

    NMR total <= cible_nmr   ET   trames perturbées <= max_perturbe_pct

Le NMR est mesuré par rapport à l'ORIGINAL (avant passe-bas et lissage) :
le pré-traitement est donc compté dans l'erreur.
"""
from __future__ import annotations

import math
import os
import tempfile

import numpy as np

from core import FORMATS, AudioError, encode, quick_nmr

# échelles de réglage, de la plus économe à la plus fidèle
LADDERS = {
    "opus": [(f"{b}k", ["-b:a", f"{b}k", "-vbr", "on"]) for b in range(32, 257, 8)],
    "mp3": [(f"V{q}", ["-q:a", str(q)]) for q in range(9, -1, -1)],
    "aac": [(f"{b}k", ["-b:a", f"{b}k"]) for b in range(64, 321, 16)],
    "ogg": [(f"q{q}", ["-q:a", str(q)]) for q in range(0, 11)],
}


def max_trials(ext: str) -> int:
    """Nombre maximal d'essais de la dichotomie pour ce format."""
    family = FORMATS.get(ext, (None,))[0]
    n = len(LADDERS.get(family, []))
    return math.ceil(math.log2(n + 1)) if n else 0


def search_bitrate(ref: np.ndarray, x: np.ndarray, sr: int, ext: str,
                   cible_nmr: float = -10.0, max_perturbe_pct: float = 1.0,
                   progress=lambda m: None, on_trial=lambda: None):
    family = FORMATS.get(ext, (None,))[0]
    if family not in LADDERS:
        raise AudioError(f"Débit automatique impossible pour {ext} "
                         f"(formats avec perte uniquement : opus, mp3, m4a, aac, ogg)")
    ladder = LADDERS[family]
    essais = []
    lo, hi = 0, len(ladder) - 1
    best = hi
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "essai" + ext)
        while lo <= hi:
            mid = (lo + hi) // 2
            label, opts = ladder[mid]
            progress(f"Essai {label}")
            encode(x, sr, path, opts=opts)
            n = quick_nmr(ref, sr, path)
            ok = n.total_nmr_db <= cible_nmr and n.disturbed_frames_pct <= max_perturbe_pct
            essais.append({"reglage": label, "taille": os.path.getsize(path),
                           "nmr_db": n.total_nmr_db, "perturbe_pct": n.disturbed_frames_pct,
                           "ok": ok})
            on_trial()
            if ok:
                best, hi = mid, mid - 1
            else:
                lo = mid + 1
    label, opts = ladder[best]
    if not any(e["ok"] for e in essais):
        progress(f"Cible non atteinte : réglage maximal {label} retenu")
    return opts, {"choisi": label, "cible_nmr_db": cible_nmr,
                  "max_perturbe_pct": max_perturbe_pct, "essais": essais}
