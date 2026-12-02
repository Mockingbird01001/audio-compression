import numpy as np
import pytest

from core import (ath_db_spl, compress, decode, design_lowpass, encode,
                            hz_to_bark, lowpass, nmr, snr_db)

SR = 48000


def tone(f, dur=1.0, amp=0.5, ch=2):
    t = np.arange(int(SR * dur)) / SR
    return np.repeat((amp * np.sin(2 * np.pi * f * t))[:, None], ch, axis=1).astype(np.float32)


def test_bark_and_ath_are_sane():
    assert hz_to_bark(1000) == pytest.approx(8.5, abs=0.2)
    assert ath_db_spl(3500) < ath_db_spl(1000) < ath_db_spl(100)
    assert ath_db_spl(18000) > 60


def test_lowpass_passband_flat_and_stopband_attenuated():
    x = tone(1000) + tone(20000)
    y = lowpass(x, SR, 18000)
    spec_x = np.abs(np.fft.rfft(x[:, 0]))
    spec_y = np.abs(np.fft.rfft(y[:, 0]))
    f = np.fft.rfftfreq(len(x), 1 / SR)
    i1, i20 = np.argmin(abs(f - 1000)), np.argmin(abs(f - 20000))
    assert spec_y[i1] / spec_x[i1] == pytest.approx(1.0, abs=1e-3)
    assert 20 * np.log10(spec_y[i20] / spec_x[i20]) < -90


def test_lowpass_has_no_delay():
    x = tone(500)
    y = lowpass(x, SR, 18000)
    assert snr_db(x[5000:-5000], y[5000:-5000]) > 80


def test_design_rejects_cutoff_above_nyquist():
    with pytest.raises(ValueError):
        design_lowpass(SR, 23800)


def test_nmr_identical_signals_has_no_disturbance():
    x = tone(1000)
    r = nmr(x, x.copy(), SR)
    assert r.disturbed_frames_pct == 0
    assert r.total_nmr_db < -100


def test_nmr_detects_loud_noise():
    x = tone(1000)
    rng = np.random.default_rng(0)
    y = x + 0.05 * rng.standard_normal(x.shape).astype(np.float32)
    r = nmr(x, y, SR)
    assert r.total_nmr_db > 0
    assert r.disturbed_frames_pct > 90


@pytest.mark.parametrize("ext", ["opus", "mp3", "flac", "ogg", "m4a"])
def test_roundtrip_all_formats(tmp_path, ext):
    src = tmp_path / "src.wav"
    rng = np.random.default_rng(1)
    x = (tone(440, 2.0) + 0.05 * rng.standard_normal((2 * SR, 2))).astype(np.float32)
    encode(x, SR, str(src))
    out = tmp_path / f"out.{ext}"
    r = compress(str(src), str(out), "transparent")
    assert out.exists()
    y, sr = decode(str(out), sample_rate=SR)
    assert y.shape[1] == 2
    assert r.size_out_bytes < r.size_in_bytes or ext == "flac"
    if ext == "flac":
        assert r.snr_db > 80  # sans perte (hors quantification 16/24 bits)


def test_nmr_ignores_dc_offset_removal():
    x = tone(1000) + 0.01  # offset continu
    y = tone(1000)
    assert nmr(x, y, SR).disturbed_frames_pct == 0


# ---------------------------------------------------------------- lissage / auto
from lissage import lisser  # noqa: E402


def music_like(dur=3.0):
    rng = np.random.default_rng(2)
    t = np.arange(int(SR * dur)) / SR
    x = sum(0.1 / k * np.sin(2 * np.pi * 220 * k * t) for k in range(1, 30))
    x = x * (0.6 + 0.4 * np.sin(2 * np.pi * 2 * t)) + 0.01 * rng.standard_normal(len(t))
    return np.stack([x, 0.9 * x], axis=1).astype(np.float32)


def test_lissage_identity_when_all_disabled():
    x = music_like(1.0)
    y, _ = lisser(x, SR, fusion=False, lissage_bark=None, bits=False)
    assert np.max(np.abs(y - x)) < 1e-5  # reconstruction parfaite de la TFCT


@pytest.mark.parametrize("kw", [dict(fusion=True, lissage_bark=None),
                                dict(lissage_bark=18), dict(bits=True, lissage_bark=None)])
def test_lissage_stays_under_mask(kw):
    x = music_like()
    y, st = lisser(x, SR, marge_db=6.0, **kw)
    r = nmr(x, y, SR)
    assert r.total_nmr_db < -10
    assert r.disturbed_frames_pct < 2


def test_bit_reduction_zeroes_low_bits():
    x = music_like()
    y, st = lisser(x, SR, fusion=False, lissage_bark=None, bits=True)
    assert st.bits_supprimes_moy >= 1
    q = np.round(y * 32768).astype(int)
    blocs = [q[i:i + 4096] for i in range(0, len(q), 4096)]
    assert any(np.all(b % 2 == 0) for b in blocs)  # au moins un bloc a perdu son bit 0


def test_auto_bitrate_picks_cheapest_passing(tmp_path):
    src = tmp_path / "s.wav"
    encode(music_like(), SR, str(src))
    r = compress(str(src), str(tmp_path / "o.opus"), "auto")
    tr = r.extra["recherche_debit"]
    ok = [e for e in tr["essais"] if e["ok"]]
    assert ok and tr["choisi"] == min(ok, key=lambda e: e["taille"])["reglage"]
    assert r.nmr.total_nmr_db <= -10 + 0.5


@pytest.mark.parametrize("profile", ["auto", "transparent"])
def test_compress_reports_monotonic_fraction(tmp_path, profile):
    src = tmp_path / "s.wav"
    encode(music_like(), SR, str(src))
    seen = []
    compress(str(src), str(tmp_path / "o.opus"), profile, fraction=seen.append)
    assert seen[0] == 0.0 and seen[-1] == 1.0
    assert all(b >= a for a, b in zip(seen, seen[1:]))
    assert len(set(seen)) >= 4  # plusieurs étapes intermédiaires
