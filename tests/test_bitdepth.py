"""Les sorties sans perte gardent la résolution de la source (jusqu'à 24 bits)."""
import subprocess

import numpy as np
import pytest

from core import compress

SR = 48000


def ffmpeg(*args, data=None):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *args], input=data,
                          capture_output=True, check=True).stdout


def samples(path):
    """Échantillons entiers 32 bits : comparaison exacte, sans passer par core."""
    return np.frombuffer(ffmpeg("-i", str(path), "-f", "s32le", "-"), dtype="<i4")


def make(path, bits, codec):
    """Bruit stéréo qui utilise réellement `bits` bits."""
    rng = np.random.default_rng(0)
    top = 2 ** (bits - 2)
    x = (rng.integers(-top, top, size=(SR // 2, 2)) << (32 - bits)).astype("<i4")
    extra = ["-bits_per_raw_sample", str(bits)] if codec == "flac" else []
    if codec == "flac":
        extra += ["-sample_fmt", "s16" if bits == 16 else "s32"]
    ffmpeg("-f", "s32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", codec, *extra,
           str(path), data=x.tobytes())
    return path


def width(path):
    """Résolution effective : bits réellement utilisés par les échantillons."""
    v = int(np.bitwise_or.reduce(samples(path).view("<u4")))
    return 32 - ((v & -v).bit_length() - 1)


@pytest.mark.parametrize("src_name, codec", [("s.wav", "pcm_s24le"), ("s.flac", "flac"),
                                             ("s.aiff", "pcm_s24be")])
@pytest.mark.parametrize("ext", ["flac", "wav", "aiff"])
def test_24_bit_source_stays_bit_exact(tmp_path, src_name, codec, ext):
    src = make(tmp_path / src_name, 24, codec)
    out = tmp_path / f"out.{ext}"
    compress(str(src), str(out), evaluate=False)
    assert np.array_equal(samples(out), samples(src))


@pytest.mark.parametrize("ext", ["flac", "wav"])
def test_16_bit_source_stays_16_bit(tmp_path, ext):
    src = make(tmp_path / "s.wav", 16, "pcm_s16le")
    out = tmp_path / f"out.{ext}"
    compress(str(src), str(out), evaluate=False)
    assert np.array_equal(samples(out), samples(src))
    assert out.stat().st_size < src.stat().st_size * 1.1  # pas gonflé en 24 bits


def test_lossy_source_is_not_inflated_to_24_bits(tmp_path):
    wav = make(tmp_path / "s.wav", 16, "pcm_s16le")
    mp3 = tmp_path / "s.mp3"
    ffmpeg("-i", str(wav), str(mp3))
    out = tmp_path / "out.flac"
    compress(str(mp3), str(out), evaluate=False)
    assert width(out) == 16


def test_bit_reduction_of_24_bit_source_writes_16_bits(tmp_path):
    src = make(tmp_path / "s.wav", 24, "pcm_s24le")
    out = tmp_path / "out.flac"
    compress(str(src), str(out), evaluate=False, lissage=True,
             lissage_opts=dict(bits=True, lissage_bark=None))
    assert width(out) <= 16
