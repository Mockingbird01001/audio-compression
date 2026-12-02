#!/usr/bin/env python3
"""
audiocomp — point d'entrée.

    python audiocomp.py                  # ouvre l'interface graphique (glisser-déposer)
    python audiocomp.py fichier.mp3 ...  # ligne de commande (voir --help)
"""
import sys

if __name__ == "__main__":
    if len(sys.argv) == 1:
        from gui import run
        sys.exit(run())
    from cli import main
    sys.exit(main())
