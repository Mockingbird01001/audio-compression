#!/usr/bin/env python3
"""
audiocomp — point d'entrée.

    python audiocomp.py                  # ouvre l'interface graphique (glisser-déposer)
    python audiocomp.py fichier.mp3 ...  # ligne de commande (voir --help)
"""
import os
import sys

FROZEN = getattr(sys, "frozen", False)  # application installée (PyInstaller)

if FROZEN:
    # application fenêtrée sous Windows : pas de console, donc pas de sortie standard
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    # ffmpeg et ffprobe livrés avec l'application, s'ils sont présents, passent en priorité
    base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    os.environ["PATH"] = os.path.join(base, "bin") + os.pathsep + os.environ.get("PATH", "")

if __name__ == "__main__":
    args = sys.argv[1:]
    # sans argument, ou (application installée) avec seulement des fichiers à ouvrir :
    # interface graphique, fichiers déjà chargés
    if not args or (FROZEN and all(os.path.exists(a) for a in args)):
        from gui import run
        sys.exit(run(args))
    from cli import main
    sys.exit(main())
