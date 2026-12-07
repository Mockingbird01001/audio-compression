"""
Cœur du projet : décodage multi-format, pré-filtrage, encodage perceptuel
et mesure objective de la dégradation (SNR, LSD, NMR psychoacoustique).

Tous les formats lus par ffmpeg sont acceptés en entrée (wav, mp3, flac,
ogg, opus, m4a/aac, aiff, wma, vidéo avec piste audio, ...).
"""

from __future__ import annotations

__version__ = "3.2.1"

import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, asdict, field

import numpy as np

# --------------------------------------------------------------------------
# Profils d'encodage
# --------------------------------------------------------------------------
# cutoff : fréquence de coupure du pré-filtre passe-bas (Hz) ; None = aucun.
# Les débits sont ceux reconnus comme transparents / quasi transparents dans
# les tests d'écoute publics (Hydrogenaudio, tests EBU/Opus).
PROFILES = {
    "transparent": {
        "cutoff": None,
        "opus": ["-b:a", "160k", "-vbr", "on"],
        "mp3": ["-q:a", "0"],          # LAME V0  (~245 kb/s)
        "aac": ["-b:a", "256k"],
        "ogg": ["-q:a", "7"],
    },
    "equilibre": {
        "cutoff": 18000.0,
        "opus": ["-b:a", "128k", "-vbr", "on"],
        "mp3": ["-q:a", "2"],          # LAME V2  (~190 kb/s)
        "aac": ["-b:a", "192k"],
        "ogg": ["-q:a", "5"],
    },
    "compact": {
        "cutoff": 16000.0,
        "opus": ["-b:a", "96k", "-vbr", "on"],
        "mp3": ["-q:a", "4"],          # LAME V4  (~165 kb/s)
        "aac": ["-b:a", "128k"],
        "ogg": ["-q:a", "3"],
    },
}

# extension de sortie -> (famille, codec ffmpeg, conteneur)
FORMATS = {
    ".opus": ("opus", "libopus", "opus"),
    ".mp3": ("mp3", "libmp3lame", "mp3"),
    ".m4a": ("aac", "aac", "ipod"),
    ".aac": ("aac", "aac", "adts"),
    ".ogg": ("ogg", "libvorbis", "ogg"),
    ".oga": ("ogg", "libvorbis", "ogg"),
    ".flac": ("flac", "flac", "flac"),
    ".wav": ("wav", "pcm_s16le", "wav"),
    ".aif": ("aiff", "pcm_s16be", "aiff"),
    ".aiff": ("aiff", "pcm_s16be", "aiff"),
}

# familles sans perte : pas de débit à choisir
LOSSLESS = {"flac", "wav", "aiff"}

AUDIO_EXTENSIONS = {
    ".wav", ".mp3", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac",
    ".aif", ".aiff", ".wma", ".alac", ".ape", ".wv", ".mka", ".webm", ".mp4",
}


# codecs sans perte susceptibles de porter plus de 16 bits (en plus du PCM)
HIRES_CODECS = {"flac", "alac", "wavpack", "ape", "tta", "truehd", "mlp", "wmalossless"}


def source_bits(codec: str | None, sample_fmt: str | None) -> int:
    """Résolution à donner à une sortie sans perte : 24 bits si la source est
    sans perte et dépasse 16 bits, sinon 16 (un codec avec perte décode en
    flottant, mais écrire 24 bits ne ferait que grossir le fichier)."""
    codec = codec or ""
    lossless = codec in HIRES_CODECS or (codec.startswith("pcm_")
                                         and codec not in ("pcm_alaw", "pcm_mulaw"))
    return 24 if lossless and sample_fmt not in (None, "u8", "u8p", "s16", "s16p") else 16


class AudioError(RuntimeError):
    pass


def same_format_ext(src: str) -> str:
    """Extension de sortie qui garde le format du fichier d'origine."""
    ext = os.path.splitext(src)[1].lower()
    if ext not in FORMATS:
        raise AudioError(f"impossible de garder le format {ext or '(sans extension)'} : "
                         "choisissez Opus, MP3, AAC ou FLAC")
    return ext


def output_path(src: str, fmt: str, outdir: str | None = None) -> str:
    """Chemin de sortie, toujours libre : aucun fichier existant n'est remplacé.

    fmt="origine" garde l'extension de la source. Si la sortie tombe sur la
    source, elle devient « nom.compressed.ext » ; si le nom est déjà pris,
    il est numéroté : « nom (2).ext », « nom (3).ext »…"""
    d = outdir or os.path.dirname(os.path.abspath(src))
    base, _ = os.path.splitext(os.path.basename(src))
    ext = same_format_ext(src) if fmt == "origine" else "." + fmt
    if os.path.abspath(os.path.join(d, base + ext)) == os.path.abspath(src):
        base += ".compressed"
    out, n = os.path.join(d, base + ext), 2
    while os.path.lexists(out):
        out, n = os.path.join(d, f"{base} ({n}){ext}"), n + 1
    return out


# sous Windows, une application fenêtrée ne doit pas ouvrir une console par appel à ffmpeg
_RUN = {"creationflags": 0x08000000} if os.name == "nt" else {}  # CREATE_NO_WINDOW


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        raise AudioError("'ffmpeg' est introuvable : installez ffmpeg.")


# --------------------------------------------------------------------------
# Entrées / sorties
# --------------------------------------------------------------------------
def probe(path: str) -> dict:
    """Renvoie sample_rate, channels, duration, codec, bit_rate et bits du 1er flux audio.

    Utilise ffmpeg seul (sans ffprobe) : fréquence et nombre de canaux sont lus
    dans l'en-tête WAV d'un court extrait décodé, donc exacts ; codec, durée et
    débit viennent de la description du fichier affichée par ffmpeg."""
    _require_ffmpeg()
    cmd = ["ffmpeg", "-hide_banner", "-i", path, "-map", "0:a:0", "-t", "0.05",
           "-f", "wav", "-acodec", "pcm_s16le", "pipe:1"]
    res = subprocess.run(cmd, capture_output=True, **_RUN)
    err = res.stderr.decode(errors="replace")
    head = res.stdout
    if res.returncode != 0 or len(head) < 28 or head[:4] != b"RIFF":
        if "matches no streams" in err or "does not contain any stream" in err:
            raise AudioError(f"Aucun flux audio dans {path}")
        lines = [l for l in err.strip().splitlines() if l.strip()]
        raise AudioError(f"Lecture impossible de {path} : {lines[-1] if lines else 'ffmpeg a échoué'}")
    channels = int.from_bytes(head[22:24], "little")
    sample_rate = int.from_bytes(head[24:28], "little")
    m_audio = re.search(r"Stream #\S+.*?: Audio: ([^,\s]+).*?(?:, (\d+) kb/s)?\s*$", err, re.M)
    m_dur = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", err)
    m_br = re.search(r"Duration: .*?bitrate: (\d+) kb/s", err)
    br = (m_audio and m_audio.group(2)) or (m_br and m_br.group(1))
    # format d'échantillon, après « … Hz, <canaux>, » (ex. s16, s32 (24 bit), fltp)
    m_fmt = m_audio and re.search(r" Hz, [^,]+, (\w+)", m_audio.group(0))
    return {
        "sample_rate": sample_rate,
        "channels": channels,
        "codec": m_audio.group(1) if m_audio else None,
        "bits": source_bits(m_audio and m_audio.group(1), m_fmt.group(1) if m_fmt else None),
        "duration": (int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
                     if m_dur else 0.0),
        "bit_rate": int(br) * 1000 if br else None,
    }


def decode(path: str, sample_rate: int | None = None,
           channels: int | None = None) -> tuple[np.ndarray, int]:
    """Décode n'importe quel fichier audio en float32 [n_echantillons, n_canaux]."""
    info = probe(path)
    sr = sample_rate or info["sample_rate"]
    ch = channels or info["channels"]
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0",
           "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(sr), "-ac", str(ch), "-"]
    res = subprocess.run(cmd, capture_output=True, **_RUN)
    if res.returncode != 0:
        raise AudioError(f"Décodage impossible de {path} : {res.stderr.decode(errors='replace')}")
    data = np.frombuffer(res.stdout, dtype="<f4").reshape(-1, ch)
    return data.copy(), sr


def encode(x: np.ndarray, sr: int, out_path: str, profile: str = "transparent",
           opts: list | None = None, bits: int = 16) -> None:
    """Encode un signal float32 [n, ch] vers out_path ; le format suit l'extension.
    `opts` remplace les options du profil (utilisé par la recherche de débit).
    `bits` (16 ou 24) fixe la résolution des sorties FLAC, WAV et AIFF."""
    _require_ffmpeg()
    ext = os.path.splitext(out_path)[1].lower()
    if ext not in FORMATS:
        raise AudioError(f"Format de sortie non géré : {ext} (choix : {', '.join(FORMATS)})")
    family, codec, container = FORMATS[ext]
    if opts is None:
        opts = PROFILES.get(profile, PROFILES["transparent"]).get(family, [])
    if family in ("wav", "aiff"):
        opts = []
        if bits == 24:
            codec = codec.replace("16", "24")
    elif family == "flac":
        # en 16 bits : conserve les bits nuls produits par le module de lissage ;
        # blocs de 4096 alignés sur ceux du module (audiocomp.lissage.BLOC)
        depth = (["-sample_fmt", "s32", "-bits_per_raw_sample", "24"] if bits == 24
                 else ["-sample_fmt", "s16"])
        opts = ["-compression_level", "8", *depth, "-frame_size", "4096"]
    ch = x.shape[1]
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", "-",
           "-c:a", codec, *opts]
    if family == "opus" and sr not in (8000, 12000, 16000, 24000, 48000):
        cmd += ["-ar", "48000"]
    cmd += ["-f", container, out_path]
    pcm = np.clip(x, -1.0, 1.0).astype("<f4").tobytes()
    res = subprocess.run(cmd, input=pcm, capture_output=True, **_RUN)
    if res.returncode != 0:
        raise AudioError(f"Encodage impossible : {res.stderr.decode(errors='replace')}")


# --------------------------------------------------------------------------
# Traitement du signal en NumPy pur (remplace scipy.signal, mêmes formules)
# --------------------------------------------------------------------------
def hann(n: int) -> np.ndarray:
    """Fenêtre de Hann périodique (équivalent de scipy.signal.get_window("hann", n))."""
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)


def kaiserord(ripple_db: float, width: float) -> tuple[int, float]:
    """Nombre de coefficients et beta d'un filtre de Kaiser (formules de Kaiser,
    comme scipy.signal.kaiserord) ; `width` est normalisée par Nyquist."""
    a = abs(ripple_db)
    if a > 50:
        beta = 0.1102 * (a - 8.7)
    elif a > 21:
        beta = 0.5842 * (a - 21) ** 0.4 + 0.07886 * (a - 21)
    else:
        beta = 0.0
    numtaps = (a - 7.95) / 2.285 / (np.pi * width) + 1
    return int(math.ceil(numtaps)), beta


def firwin_lowpass(numtaps: int, cutoff: float, beta: float, fs: float) -> np.ndarray:
    """Passe-bas RIF par fenêtrage de Kaiser, gain unitaire en continu
    (comme scipy.signal.firwin(..., window=("kaiser", beta)))."""
    c = cutoff / (fs / 2.0)
    m = np.arange(numtaps) - (numtaps - 1) / 2.0
    h = c * np.sinc(c * m) * np.kaiser(numtaps, beta)
    return h / h.sum()


def convolve_same(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Convolution de chaque canal de x [n, ch] par h, recentrée (mode « same »),
    par blocs FFT avec recouvrement-addition (mémoire bornée)."""
    n, taps = len(x), len(h)
    nfft = 1 << int(math.ceil(math.log2(max(4 * taps, 1 << 16))))
    step = nfft - taps + 1
    H = np.fft.rfft(h, nfft)[:, None]
    out = np.zeros((n + taps - 1, x.shape[1]))
    for s in range(0, n, step):
        y = np.fft.irfft(np.fft.rfft(x[s:s + step], nfft, axis=0) * H, nfft, axis=0)
        e = min(s + nfft, n + taps - 1)
        out[s:e] += y[:e - s]
    start = (taps - 1) // 2
    return out[start:start + n]


def correlate_full(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Intercorrélation complète de deux signaux 1-D (comme scipy.signal.correlate(b, a))."""
    m = len(b) + len(a) - 1
    nfft = 1 << int(math.ceil(math.log2(m)))
    return np.fft.irfft(np.fft.rfft(b, nfft) * np.fft.rfft(a[::-1], nfft), nfft)[:m]


def stft_spectrum(x: np.ndarray, nperseg: int) -> np.ndarray:
    """Spectre court terme [bins, trames], mêmes conventions que scipy.signal.stft
    par défaut : Hann, recouvrement 50 %, bords complétés de zéros, échelle « spectrum »."""
    w = hann(nperseg)
    step = nperseg - nperseg // 2
    x = np.concatenate([np.zeros(nperseg // 2), x, np.zeros(nperseg // 2)])
    x = np.concatenate([x, np.zeros((-(len(x) - nperseg) % step) % nperseg)])
    idx = np.arange(0, len(x) - nperseg + 1, step)
    frames = np.lib.stride_tricks.sliding_window_view(x, nperseg)[idx] * w
    return (np.fft.rfft(frames, axis=1) / w.sum()).T


# --------------------------------------------------------------------------
# Pré-filtrage : passe-bas FIR à phase linéaire (fenêtre de Kaiser)
# --------------------------------------------------------------------------
def design_lowpass(sr: int, cutoff: float, transition: float = 1000.0,
                   attenuation_db: float = 100.0) -> np.ndarray:
    """Filtre RIF passe-bas : bande passante plate jusqu'à `cutoff`,
    atténuation >= attenuation_db à partir de cutoff + transition."""
    nyq = sr / 2.0
    if cutoff + transition >= nyq:
        raise ValueError("cutoff + transition doit rester sous la fréquence de Nyquist")
    numtaps, beta = kaiserord(attenuation_db, transition / nyq)
    numtaps |= 1  # nombre impair -> retard entier (numtaps-1)/2
    # le point -6 dB est placé au milieu de la bande de transition
    return firwin_lowpass(numtaps, cutoff + transition / 2.0, beta, sr)


def lowpass(x: np.ndarray, sr: int, cutoff: float, transition: float = 1000.0) -> np.ndarray:
    """Applique le passe-bas sans retard (compensation du retard de groupe)."""
    h = design_lowpass(sr, cutoff, transition)
    y = convolve_same(x, h)
    return y.astype(np.float32)


# --------------------------------------------------------------------------
# Modèle psychoacoustique simplifié (inspiré de Johnston 1988 / ITU-R BS.1387)
# --------------------------------------------------------------------------
FULL_SCALE_SPL = 96.0  # hypothèse d'écoute : sinus pleine échelle = 96 dB SPL


def hz_to_bark(f):
    f = np.asarray(f, dtype=float)
    return 13.0 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500.0) ** 2)


def ath_db_spl(f):
    """Seuil absolu d'audition (Terhardt 1979), en dB SPL."""
    k = np.maximum(np.asarray(f, dtype=float), 20.0) / 1000.0
    return 3.64 * k ** -0.8 - 6.5 * np.exp(-0.6 * (k - 3.3) ** 2) + 1e-3 * k ** 4


def _spl_to_power(db):
    # puissance (moyenne quadratique) correspondant à un niveau en dB SPL
    return 0.5 * 10.0 ** ((np.asarray(db) - FULL_SCALE_SPL) / 10.0)


def _frames_spectrum(x_mono: np.ndarray, n_fft: int, hop: int) -> np.ndarray:
    """Spectre complexe one-sided normalisé (Parseval) : [frames, bins] ;
    |X|^2 donne directement la puissance moyenne par bin."""
    w = hann(n_fft)
    n = len(x_mono)
    if n < n_fft:
        x_mono = np.pad(x_mono, (0, n_fft - n))
    idx = np.arange(0, len(x_mono) - n_fft + 1, hop)
    frames = np.lib.stride_tricks.sliding_window_view(x_mono, n_fft)[idx]
    # retrait de la composante continue par trame : évite sa fuite spectrale
    # (lobe principal de Hann) dans les bins audibles 20-50 Hz
    frames = (frames - frames.mean(axis=1, keepdims=True)) * w
    X = np.fft.rfft(frames, axis=1)
    return X * np.sqrt(2.0 / (n_fft * np.sum(w ** 2)))


@dataclass
class NMRResult:
    total_nmr_db: float           # moyenne (énergétique) bruit/masque, toutes bandes et trames
    disturbed_frames_pct: float   # % trames où une bande dépasse le masque de > 1.5 dB
    max_band_nmr_db: float        # pire valeur observée
    band_nmr_db: list = field(default_factory=list)  # moyenne par bande critique (Bark)


@dataclass
class BandModel:
    """Découpage en bandes critiques et constantes du modèle de masquage."""
    freqs: np.ndarray        # fréquences des bins
    band_of_bin: np.ndarray  # index de bande (Bark) de chaque bin
    B: np.ndarray            # matrice bins -> bandes (bins < 20 Hz exclus)
    S: np.ndarray            # étalement inter-bandes (linéaire)
    ath_pow: np.ndarray      # seuil absolu par bande (puissance)
    n_bands: int


def band_model(sr: int, n_fft: int) -> BandModel:
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    bark = hz_to_bark(freqs)
    n_bands = int(np.floor(bark.max())) + 1
    band_of_bin = np.minimum(np.floor(bark).astype(int), n_bands - 1)
    B = np.zeros((len(freqs), n_bands))
    B[np.arange(len(freqs)), band_of_bin] = 1.0
    # sous 20 Hz (dont la composante continue) rien n'est audible : exclu.
    # (libopus supprime par exemple l'offset DC, ce qui n'est pas une dégradation)
    B[freqs < 20.0, :] = 0.0

    # fonction d'étalement (Schroeder) entre bandes, en linéaire
    dz = np.arange(n_bands)[None, :] - np.arange(n_bands)[:, None]  # masquée - masquante
    sf_db = 15.81 + 7.5 * (dz + 0.474) - 17.5 * np.sqrt(1 + (dz + 0.474) ** 2)
    S = 10.0 ** (sf_db / 10.0)
    # normalisation : l'étalement ne doit pas créer d'énergie dans la bande elle-même
    S /= np.diag(S)[:, None]

    # seuil absolu par bande : minimum de l'ATH sur les bins audibles de la bande
    ath_bins = ath_db_spl(freqs)
    audible = freqs >= 20.0
    ath_band = np.array([ath_bins[(band_of_bin == b) & audible].min()
                         if np.any((band_of_bin == b) & audible) else 120.0
                         for b in range(n_bands)])
    return BandModel(freqs, band_of_bin, B, S, _spl_to_power(ath_band), n_bands)


def masking_threshold(P: np.ndarray, bm: BandModel, mode: str = "peaq") -> np.ndarray:
    """Seuil de masquage par bande [trames, bandes] à partir du spectre de
    puissance normalisé P [trames, bins]."""
    Pb = P @ bm.B
    z = np.arange(bm.n_bands)[None, :] + 0.5
    if mode == "peaq":
        offset_db = np.where(z <= 12, 3.0, 0.25 * z)
    else:
        # tonalité (Johnston) via la platitude spectrale de chaque trame
        eps = 1e-20
        gm = np.exp(np.mean(np.log(P + eps), axis=1))
        am = np.mean(P, axis=1) + eps
        sfm_db = 10 * np.log10(gm / am + eps)
        alpha = np.clip(sfm_db / -60.0, 0.0, 1.0)[:, None]
        offset_db = alpha * (14.5 + z) + (1 - alpha) * 5.5
    return np.maximum((Pb @ bm.S) * 10.0 ** (-offset_db / 10.0), bm.ath_pow[None, :])


def nmr(reference: np.ndarray, test: np.ndarray, sr: int,
        n_fft: int = 2048, hop: int = 1024, mode: str = "peaq") -> NMRResult:
    """Noise-to-Mask Ratio : compare l'énergie de l'erreur au seuil de
    masquage calculé à partir de la référence, par bande critique (Bark).

    mode="peaq"   : bruit = (|X_ref| - |X_test|)^2 (insensible à la phase, comme
                    le modèle FFT de l'ITU-R BS.1387) ; décalage de masquage
                    3 dB jusqu'à 12 Bark puis 0.25·z dB.
    mode="strict" : bruit = |X_test - X_ref|^2 (différence de forme d'onde) ;
                    décalage de Johnston 1988 : α(14.5+z) + (1-α)·5.5 dB.
                    Borne très pessimiste (conçue pour dimensionner un codeur)."""
    bm = band_model(sr, n_fft)
    n_bands = bm.n_bands
    ratios_all, disturbed, nframes, worst = [], 0, 0, -np.inf
    band_acc = np.zeros(n_bands)
    for c in range(reference.shape[1]):
        X = _frames_spectrum(reference[:, c].astype(np.float64), n_fft, hop)
        Y = _frames_spectrum(test[:, c].astype(np.float64), n_fft, hop)
        P = np.abs(X) ** 2
        E = (np.abs(X) - np.abs(Y)) ** 2 if mode == "peaq" else np.abs(Y - X) ** 2
        mask = masking_threshold(P, bm, mode)
        r = (E @ bm.B + 1e-30) / mask
        r_db = 10 * np.log10(r)
        ratios_all.append(r)
        disturbed += int(np.sum(np.max(r_db, axis=1) > 1.5))
        nframes += r.shape[0]
        worst = max(worst, float(r_db.max()))
        band_acc += np.mean(r, axis=0)

    allr = np.concatenate(ratios_all, axis=0)
    total = 10 * np.log10(np.mean(allr))
    band_mean = 10 * np.log10(band_acc / reference.shape[1])
    return NMRResult(round(float(total), 2),
                     round(100.0 * disturbed / max(nframes, 1), 2),
                     round(worst, 2),
                     [round(float(v), 1) for v in band_mean])


# --------------------------------------------------------------------------
# Métriques classiques
# --------------------------------------------------------------------------
def align(reference: np.ndarray, test: np.ndarray, max_lag: int = 8192) -> tuple[np.ndarray, np.ndarray, int]:
    """Recale `test` sur `reference` (retard d'encodeur) par intercorrélation."""
    n = min(len(reference), len(test), 20 * 48000)
    a = reference[:n].mean(axis=1)
    b = test[:n].mean(axis=1)
    corr = correlate_full(b, a)
    lags = np.arange(-n + 1, n)
    keep = np.abs(lags) <= max_lag
    lag = int(lags[keep][np.argmax(corr[keep])])
    if lag > 0:
        test = test[lag:]
    elif lag < 0:
        reference = reference[-lag:]
    m = min(len(reference), len(test))
    return reference[:m], test[:m], lag


def snr_db(ref, test) -> float:
    noise = np.sum((test - ref) ** 2)
    return float("inf") if noise == 0 else float(10 * np.log10(np.sum(ref ** 2) / noise))


def segmental_snr_db(ref, test, sr, frame_ms=20.0) -> float:
    n = int(sr * frame_ms / 1000)
    k = len(ref) // n
    r = ref[: k * n].reshape(k, n, -1)
    e = (test[: k * n] - ref[: k * n]).reshape(k, n, -1)
    ps, pn = np.sum(r ** 2, axis=(1, 2)), np.sum(e ** 2, axis=(1, 2))
    active = ps > 1e-6 * n  # ignore les silences (< -60 dBFS)
    seg = 10 * np.log10((ps[active] + 1e-20) / (pn[active] + 1e-20))
    return float(np.mean(np.clip(seg, -10, 35))) if seg.size else float("nan")


def log_spectral_distance_db(ref, test, sr, n_fft=2048) -> float:
    R = stft_spectrum(ref.mean(axis=1), n_fft)
    T = stft_spectrum(test.mean(axis=1), n_fft)
    pr, pt = np.abs(R) ** 2 + 1e-12, np.abs(T) ** 2 + 1e-12
    active = pr.sum(axis=0) > 1e-8
    d = (10 * np.log10(pr[:, active]) - 10 * np.log10(pt[:, active])) ** 2
    return float(np.mean(np.sqrt(np.mean(d, axis=0))))


def spectral_noise_pct(ref, test, n_fft=2048, hop=1024) -> float:
    """Bruit en % de l'énergie du signal, mesuré sur les spectres d'amplitude
    (insensible à la phase, comme le NMR) : 100 · Σ(|X|-|Y|)² / Σ|X|²."""
    num = den = 0.0
    for c in range(ref.shape[1]):
        X = np.abs(_frames_spectrum(ref[:, c].astype(np.float64), n_fft, hop))
        Y = np.abs(_frames_spectrum(test[:, c].astype(np.float64), n_fft, hop))
        num += float(np.sum((X - Y) ** 2))
        den += float(np.sum(X ** 2))
    return 100.0 * num / den if den > 0 else 0.0


def energy_above_db(x, sr, f0) -> float:
    """Part d'énergie au-dessus de f0 (dB relatifs à l'énergie totale)."""
    X = np.abs(np.fft.rfft(x.mean(axis=1))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return float(10 * np.log10(X[f >= f0].sum() / X.sum() + 1e-20))


# --------------------------------------------------------------------------
# Rapport
# --------------------------------------------------------------------------
@dataclass
class Report:
    source: str
    output: str
    profile: str
    cutoff_hz: float | None
    sample_rate: int
    channels: int
    duration_s: float
    size_in_bytes: int
    size_out_bytes: int
    ratio: float
    reduction_pct: float
    bitrate_in_kbps: float
    bitrate_out_kbps: float
    lag_samples: int
    snr_db: float
    segmental_snr_db: float
    lsd_db: float
    energy_removed_above_cutoff_db: float | None
    noise_pct: float          # énergie du bruit / énergie du signal, en %
    similarity_pct: float     # % de la durée sans différence perceptible (100 - trames perturbées)
    nmr: NMRResult
    nmr_strict: NMRResult
    verdict: str
    extra: dict = field(default_factory=dict)  # paramètres choisis (débit auto, lissage)

    def to_dict(self):
        return asdict(self)


def verdict_from(n: NMRResult) -> str:
    if n.total_nmr_db < -10 and n.disturbed_frames_pct < 1:
        return "quasi indétectable (bruit nettement sous le seuil de masquage)"
    if n.total_nmr_db < -6 and n.disturbed_frames_pct < 5:
        return "très probablement transparent ; confirmer par un test ABX"
    if n.total_nmr_db < 0:
        return "artefacts possibles sur passages critiques ; test ABX recommandé"
    return "dégradation probablement audible"


def quick_nmr(ref: np.ndarray, sr: int, out: str) -> NMRResult:
    """NMR (modèle PEAQ) d'un fichier encodé par rapport à une référence déjà décodée."""
    tst, _ = decode(out, sample_rate=sr, channels=ref.shape[1])
    ref_a, tst_a, _ = align(ref, tst)
    return nmr(ref_a, tst_a, sr, mode="peaq")


def measure(src: str, out: str, profile: str = "?", cutoff: float | None = None,
            ref: np.ndarray | None = None, extra: dict | None = None) -> Report:
    if ref is None:
        ref, sr = decode(src)
    else:
        sr = probe(src)["sample_rate"]
    tst, _ = decode(out, sample_rate=sr, channels=ref.shape[1])
    ref_a, tst_a, lag = align(ref, tst)
    n = nmr(ref_a, tst_a, sr, mode="peaq")
    n_strict = nmr(ref_a, tst_a, sr, mode="strict")
    dur = len(ref) / sr
    s_in, s_out = os.path.getsize(src), os.path.getsize(out)
    return Report(
        source=src, output=out, profile=profile, cutoff_hz=cutoff,
        sample_rate=sr, channels=ref.shape[1], duration_s=round(dur, 2),
        size_in_bytes=s_in, size_out_bytes=s_out,
        ratio=round(s_in / s_out, 2), reduction_pct=round(100 * (1 - s_out / s_in), 1),
        bitrate_in_kbps=round(8 * s_in / dur / 1000, 1),
        bitrate_out_kbps=round(8 * s_out / dur / 1000, 1),
        lag_samples=lag,
        snr_db=round(snr_db(ref_a, tst_a), 2),
        segmental_snr_db=round(segmental_snr_db(ref_a, tst_a, sr), 2),
        lsd_db=round(log_spectral_distance_db(ref_a, tst_a, sr), 2),
        energy_removed_above_cutoff_db=(round(energy_above_db(ref, sr, cutoff), 1)
                                        if cutoff and cutoff < sr / 2 else None),
        noise_pct=round(spectral_noise_pct(ref_a, tst_a), 3),
        similarity_pct=round(100.0 - n.disturbed_frames_pct, 2),
        nmr=n, nmr_strict=n_strict, verdict=verdict_from(n),
        extra=extra or {},
    )


def compress(src: str, out: str, profile: str = "transparent",
             cutoff: float | None | str = "auto", evaluate: bool = True,
             progress=lambda msg: None, lissage: bool = False,
             lissage_opts: dict | None = None, cible_nmr: float = -10.0,
             max_perturbe_pct: float = 1.0, fraction=lambda f: None) -> Report | None:
    """Pipeline complet : décodage -> passe-bas -> [lissage] -> encodage -> mesure.

    profile="auto" : recherche le plus petit débit dont le NMR total reste
    sous `cible_nmr` avec moins de `max_perturbe_pct` % de trames perturbées.
    `fraction(f)` reçoit l'avancement du fichier, de 0.0 à 1.0."""
    if profile not in PROFILES and profile != "auto":
        raise ValueError(f"Profil inconnu : {profile} (choix : {', '.join(PROFILES)}, auto)")
    if cutoff == "auto":
        cutoff = PROFILES.get(profile, {}).get("cutoff")
    # avancement : poids des étapes, proportionnels à leur durée mesurée
    ext = os.path.splitext(out)[1].lower()
    n_trials = 0
    if profile == "auto":
        from auto import max_trials
        n_trials = max_trials(ext)
    total = 1 + 1 + 2 * bool(lissage) + 3 * n_trials + 1 + 4 * bool(evaluate)
    done = [0.0]

    def advance(units):
        done[0] += units
        fraction(min(done[0] / total, 1.0))

    fraction(0.0)
    progress(f"Décodage de {os.path.basename(src)}")
    ref, sr = decode(src)
    advance(1)
    x = ref
    if cutoff and cutoff + 1000 < sr / 2:
        progress(f"Passe-bas {cutoff:.0f} Hz")
        x = lowpass(x, sr, cutoff)
    else:
        cutoff = None
    advance(1)
    extra = {}
    if lissage:
        from lissage import lisser
        progress("Fusion / lissage des fréquences")
        x, st = lisser(x, sr, **(lissage_opts or {}))
        extra["lissage"] = st.to_dict()
        advance(2)
    opts = None
    if profile == "auto":
        from auto import search_bitrate
        opts, trace = search_bitrate(ref, x, sr, ext, cible_nmr, max_perturbe_pct, progress,
                                     on_trial=lambda: advance(3))
        advance(3 * (n_trials - len(trace["essais"])))  # dichotomie terminée plus tôt
        extra["recherche_debit"] = trace
    progress(f"Encodage -> {os.path.basename(out)}")
    # la réduction de bits travaille sur une grille 16 bits : sortie en 16 bits
    bits = 16 if lissage and (lissage_opts or {}).get("bits") else probe(src)["bits"]
    encode(x, sr, out, "transparent" if profile == "auto" else profile, opts=opts, bits=bits)
    advance(1)
    if not evaluate:
        fraction(1.0)
        return None
    progress("Mesure psychoacoustique")
    rep_ = measure(src, out, profile, cutoff, ref=ref, extra=extra)
    fraction(1.0)
    return rep_


def format_report(r: Report) -> str:
    n = r.nmr
    lines = [
        f"Source            : {r.source}",
        f"Sortie            : {r.output}  (profil {r.profile}, coupure {r.cutoff_hz or 'aucune'})",
        f"Format            : {r.sample_rate} Hz, {r.channels} canal(aux), {r.duration_s} s",
        f"Taille            : {r.size_in_bytes/1e6:.2f} Mo -> {r.size_out_bytes/1e6:.2f} Mo"
        f"  (x{r.ratio}, -{r.reduction_pct} %)",
        f"Débit             : {r.bitrate_in_kbps} -> {r.bitrate_out_kbps} kb/s",
        f"Similarité        : {r.similarity_pct} %   Bruit : {r.noise_pct} %",
        f"SNR / SNR segm.   : {r.snr_db} dB / {r.segmental_snr_db} dB",
        f"Distance log-spec.: {r.lsd_db} dB",
        f"NMR total         : {n.total_nmr_db} dB   (< 0 dB = bruit sous le masque)",
        f"Trames perturbées : {n.disturbed_frames_pct} %  (NMR max bande > 1.5 dB)",
        f"NMR strict        : {r.nmr_strict.total_nmr_db} dB, {r.nmr_strict.disturbed_frames_pct} %"
        f" trames  (borne pessimiste, forme d'onde)",
        f"Verdict           : {r.verdict}",
    ]
    if "recherche_debit" in r.extra:
        t = r.extra["recherche_debit"]
        lines.append(f"Débit auto        : {t['choisi']} ({len(t['essais'])} essais)")
    if "lissage" in r.extra:
        l = r.extra["lissage"]
        lines.append(f"Lissage           : {l['raies_fusionnees_pct']} % raies fusionnées, "
                     f"{l['bandes_lissees_pct']} % bandes lissées, "
                     f"{l['bits_supprimes_moy']} bits retirés/bloc")
    return "\n".join(lines)
