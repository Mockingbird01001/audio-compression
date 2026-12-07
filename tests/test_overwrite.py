"""Aucune compression ne doit remplacer un fichier déjà présent."""
import os

import numpy as np
import pytest

import cli
from core import encode

SR = 48000


def make(path, freq=440):
    t = np.arange(SR // 2) / SR
    x = (0.3 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    path.parent.mkdir(exist_ok=True)
    encode(np.stack([x, x], 1), SR, str(path))
    return path.read_bytes()


def names(folder):
    return sorted(p.name for p in folder.iterdir())


def test_cli_keeps_neighbouring_original(tmp_path):
    mp3 = make(tmp_path / "song.mp3", 300)
    make(tmp_path / "song.wav", 900)
    assert cli.main([str(tmp_path / "song.wav"), "-f", "mp3", "--no-eval"]) == 0
    assert (tmp_path / "song.mp3").read_bytes() == mp3
    assert names(tmp_path) == ["song (2).mp3", "song.mp3", "song.wav"]


def test_cli_never_replaces_a_previous_output(tmp_path):
    make(tmp_path / "song.mp3")
    args = [str(tmp_path / "song.mp3"), "-f", "mp3", "--no-eval"]
    cli.main(args)
    first = (tmp_path / "song.compressed.mp3").read_bytes()
    cli.main(args)
    assert (tmp_path / "song.compressed.mp3").read_bytes() == first
    assert names(tmp_path) == ["song.compressed (2).mp3", "song.compressed.mp3", "song.mp3"]


def test_cli_same_names_into_one_folder(tmp_path):
    make(tmp_path / "a" / "piste.wav", 300)
    make(tmp_path / "b" / "piste.wav", 900)
    out = tmp_path / "sortie"
    cli.main([str(tmp_path / "a"), str(tmp_path / "b"), "-f", "flac", "--no-eval",
              "-o", str(out)])
    assert names(out) == ["piste (2).flac", "piste.flac"]


def test_gui_keeps_neighbouring_original(tmp_path):
    pytest.importorskip("PySide6.QtCore")
    import gui

    mp3 = make(tmp_path / "song.mp3", 300)
    make(tmp_path / "song.wav", 900)
    settings = {"format": "mp3", "profile": "transparent", "outdir": None,
                "lissage_opts": {"fusion": False, "bits": False, "lissage_bark": None}}
    worker = gui.Worker([(0, str(tmp_path / "song.wav"))], settings)
    done, failed = [], []
    worker.done.connect(lambda i, rep: done.append(rep))
    worker.failed.connect(lambda i, err: failed.append(err))
    worker.run()
    assert not failed
    assert (tmp_path / "song.mp3").read_bytes() == mp3
    assert os.path.basename(done[0].output) == "song (2).mp3"
