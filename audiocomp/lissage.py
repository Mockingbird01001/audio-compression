"""
Module « fusion et lissage des fréquences », guidé par le seuil de masquage.

Le signal est analysé par TFCT (fenêtre racine de Hann, recouvrement 50 %,
reconstruction parfaite). Pour chaque trame et chaque bande critique, le
modèle psychoacoustique fixe un « budget » d'erreur inaudible :

    budget_b = masque_b · 10^(-marge/10)

Ce budget est partagé entre trois opérations, chacune optionnelle :

1. lissage  : dans les bandes >= `lissage_bark`, les amplitudes des raies
              sont remplacées par leur moyenne quadratique de bande (phase
              conservée) : les fréquences de la bande sont « fusionnées » en
              une enveloppe lisse. Appliqué seulement si l'erreur créée tient
              dans le budget.
2. fusion   : les raies les plus faibles de chaque bande sont mises à zéro
              tant que leur énergie cumulée tient dans le budget (élagage
              des composantes masquées).
3. bits     : réduction adaptative de la précision (principe de lossyWAV) :
              par bloc de `bloc` échantillons, les bits de poids faible dont
              le bruit d'arrondi reste sous le masque de toutes les bandes
              sont mis à zéro. FLAC détecte ces « bits inutilisés » et les
              élimine : gain de taille réel en sortie FLAC/WavPack.

La sortie est un signal PCM : le gain de taille n'apparaît qu'après un
codage (FLAC surtout ; voir le rapport, section 10, pour les codecs avec perte).
"""

from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
from scipy import signal

from .core import _frames_spectrum, band_model, masking_threshold, hz_to_bark

N_FFT = 2048
BLOC = 4096  # doit correspondre à la taille de bloc FLAC (cf. encode)


@dataclass
class LissageStats:
    raies_fusionnees_pct: float      # % de raies (trame x bin) mises à zéro
    bandes_lissees_pct: float        # % de (trame x bande) lissées, parmi les bandes éligibles
    bits_supprimes_moy: float        # bits de poids faible retirés en moyenne par bloc
    marge_db: float

    def to_dict(self):
        return asdict(self)


def _stft(x, w, hop):
    n = len(x)
    pad = np.pad(x, (N_FFT, N_FFT + (-n) % hop))
    idx = np.arange(0, len(pad) - N_FFT + 1, hop)
    frames = np.lib.stride_tricks.sliding_window_view(pad, N_FFT)[idx] * w
    return np.fft.rfft(frames, axis=1), len(pad)


def _istft(X, w, hop, length_pad, n):
    frames = np.fft.irfft(X, n=N_FFT, axis=1) * w
    y = np.zeros(length_pad)
    for t in range(frames.shape[0]):  # overlap-add
        y[t * hop: t * hop + N_FFT] += frames[t]
    return y[N_FFT: N_FFT + n]


def _spectral(x, sr, marge_db, fusion, lissage_bark):
    """Fusion + lissage sur un canal. Renvoie (signal, nb raies fusionnées,
    nb raies totales, nb bandes lissées, nb bandes éligibles)."""
    w = np.sqrt(signal.get_window("hann", N_FFT))  # racine de Hann : w² somme à 1 à 50 %
    hop = N_FFT // 2
    X, Lp = _stft(x.astype(np.float64), w, hop)
    norm = 2.0 / (N_FFT * np.sum(w ** 2))
    bm = band_model(sr, N_FFT)
    P = np.abs(X) ** 2 * norm
    mask = masking_threshold(P, bm)
    # après resynthèse, l'erreur d'une trame déborde sur ses voisines (recouvrement) :
    # on retient le masque le plus bas des trames t-1, t, t+1 (évite le pré-écho)
    mask[1:-1] = np.minimum(np.minimum(mask[:-2], mask[1:-1]), mask[2:])
    budget = mask * 10.0 ** (-marge_db / 10.0)
    n_ops = int(fusion) + int(lissage_bark is not None)
    budget /= max(n_ops, 1)

    fused = smoothed = eligible = 0
    for b in range(bm.n_bands):
        idx = np.where((bm.band_of_bin == b) & (bm.freqs >= 20.0))[0]
        if idx.size == 0:
            continue
        Xb = X[:, idx]
        if lissage_bark is not None and b >= lissage_bark and idx.size > 1:
            mag = np.abs(Xb)
            rms = np.sqrt(np.mean(mag ** 2, axis=1, keepdims=True))
            err = np.sum((mag - rms) ** 2, axis=1) * norm
            ok = err <= budget[:, b]
            phase = np.exp(1j * np.angle(Xb))
            Xb = np.where(ok[:, None], rms * phase, Xb)
            smoothed += int(ok.sum())
            eligible += ok.size
        if fusion:
            Pb = np.abs(Xb) ** 2 * norm
            order = np.argsort(Pb, axis=1)
            cs = np.cumsum(np.take_along_axis(Pb, order, axis=1), axis=1)
            drop_sorted = cs <= budget[:, b:b + 1]
            drop = np.zeros_like(drop_sorted)
            np.put_along_axis(drop, order, drop_sorted, axis=1)
            Xb = np.where(drop, 0.0, Xb)
            fused += int(drop.sum())
        X[:, idx] = Xb
    y = _istft(X, w, hop, Lp, len(x))
    return y, fused, X.shape[0] * len(bm.freqs), smoothed, eligible


def _bits(x_ref, y, sr, marge_db, bloc):
    """Nombre de bits de poids faible supprimables par bloc (tous canaux)."""
    hop = N_FFT // 2
    bm = band_model(sr, N_FFT)
    nbins = np.maximum(bm.B.sum(axis=0), 1.0)
    n = len(y)
    nblocs = -(-n // bloc)
    allowed = np.full(nblocs, np.inf)  # puissance de bruit admise par raie
    for c in range(x_ref.shape[1]):
        P = np.abs(_frames_spectrum(x_ref[:, c].astype(np.float64), N_FFT, hop)) ** 2
        per_bin = (masking_threshold(P, bm) * 10.0 ** (-marge_db / 10.0)) / nbins[None, :]
        a = per_bin.min(axis=1)  # bande la plus exigeante de chaque trame
        starts = np.arange(len(a)) * hop
        first = starts // bloc
        last = np.minimum((starts + N_FFT - 1) // bloc, nblocs - 1)
        for t in range(len(a)):
            sl = slice(first[t], last[t] + 1)
            allowed[sl] = np.minimum(allowed[sl], a[t])
    allowed[~np.isfinite(allowed)] = 0.0
    # bruit d'arrondi blanc de pas D : D²/12 réparti sur N/2 raies -> D²/(6N) par raie
    delta = np.sqrt(6.0 * N_FFT * allowed)
    with np.errstate(divide="ignore"):
        k = np.floor(np.log2(np.maximum(delta * 32768.0, 1e-12)))
    return np.clip(k, 0, 12).astype(int)


def lisser(x: np.ndarray, sr: int, marge_db: float = 6.0, fusion: bool = False,
           lissage_bark: int | None = 18, bits: bool = False,
           bloc: int = BLOC) -> tuple[np.ndarray, LissageStats]:
    """Applique fusion / lissage / réduction de précision. x : float32 [n, ch]."""
    y = np.empty_like(x, dtype=np.float64)
    f_tot = f_n = s_tot = s_n = 0
    if fusion or lissage_bark is not None:
        for c in range(x.shape[1]):
            y[:, c], f, fn, s, sn = _spectral(x[:, c], sr, marge_db, fusion, lissage_bark)
            f_tot, f_n, s_tot, s_n = f_tot + f, f_n + fn, s_tot + s, s_n + sn
    else:
        y[:] = x
    kmoy = 0.0
    if bits:
        # le bruit d'arrondi s'ajoute à l'erreur spectrale : budget séparé (+3 dB de marge)
        k = _bits(x, y, sr, marge_db + 3.0, bloc)
        q = np.round(y * 32768.0)
        for j, kj in enumerate(k):
            if kj:
                s = slice(j * bloc, (j + 1) * bloc)
                step = 1 << int(kj)
                q[s] = np.clip(np.round(q[s] / step) * step, -32768, 32768 - step)
        y = q / 32768.0
        kmoy = float(k.mean())
    stats = LissageStats(
        raies_fusionnees_pct=round(100.0 * f_tot / max(f_n, 1), 2),
        bandes_lissees_pct=round(100.0 * s_tot / max(s_n, 1), 2),
        bits_supprimes_moy=round(kmoy, 2),
        marge_db=marge_db,
    )
    return y.astype(np.float32), stats


__all__ = ["lisser", "LissageStats", "hz_to_bark"]
