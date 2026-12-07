# audiocomp — compression audio quasi transparente

Réduit la taille de **n'importe quel fichier audio** (WAV, MP3, FLAC, OGG, Opus,
M4A/AAC, AIFF, WMA, pistes audio de vidéos…) sans différence audible prédite, et
**mesure objectivement** la dégradation avec un modèle psychoacoustique
(rapport bruit/masque, NMR, inspiré de l'ITU-R BS.1387 / PEAQ).

Ce qui le distingue d'un simple convertisseur :

* **Débit automatique par fichier** (`-p auto`) : au lieu d'un débit fixe identique pour
  tous les morceaux, il essaie plusieurs réglages et garde **le plus petit qui reste
  sous le seuil de masquage**. Sur le fichier de test, c'est **−55 %** par rapport à
  Opus 160k et **−49 %** par rapport à MP3 V0.
* **Fusion et lissage des fréquences guidés par le masquage** (`--lissage`,
  `--fusion`, `--reduction-bits`) : ils ne modifient le spectre que là où le
  modèle prédit que l'oreille ne le percevra pas. La réduction de bits donne un
  **FLAC 33 % plus petit**, quasi sans perte.
* **Une application à glisser-déposer**, qui affiche pour chaque fichier le ratio de
  compression, la similarité avec l'original et le pourcentage de bruit.

| Exemple (`wave.wav`, 3 min, stéréo 48 kHz, 34,4 Mo) | Taille | Gain | NMR total | Verdict |
|---|---|---|---|---|
| Opus 160 kb/s — profil `transparent` | 3,71 Mo | −89 % | −17,7 dB | quasi indétectable |
| Opus 128 kb/s + passe-bas 18 kHz — `equilibre` | 2,97 Mo | −91 % | −15,5 dB | quasi indétectable |
| Opus 96 kb/s + passe-bas 16 kHz — `compact` | 2,22 Mo | −94 % | −12,7 dB | quasi indétectable |
| MP3 LAME V0 — `transparent` | 5,06 Mo | −85 % | −22,5 dB | quasi indétectable |
| FLAC (sans perte) | 12,81 Mo | −63 % | — | identique au bit près (source 16 bits) |
| **Opus `auto`** (72 kb/s retenu) | **1,66 Mo** | **−95 %** | −11,1 dB | quasi indétectable* |
| **MP3 `auto`** (V5 retenu) | **2,59 Mo** | **−92 %** | −12,4 dB | quasi indétectable* |
| **FLAC + `--reduction-bits`** | **8,63 Mo** | **−75 %** | −22,5 dB | quasi indétectable |

\* Le profil `auto` se place volontairement près de la limite fixée (NMR −10 dB).
Il dépend donc entièrement de la justesse du modèle : validez-le par un test ABX
(rapport §7), ou durcissez la cible avec `--cible -15`.

## Documentation

| Document | Contenu |
|---|---|
| [Guide d'utilisation](docs/GUIDE.md) | application graphique, choix du format et de la qualité, lecture des mesures |
| [Ligne de commande](docs/CLI.md) | toutes les options, exemples, rapport JSON |
| [Limites et dépannage](docs/DEPANNAGE.md) | **à lire avant de traiter une vraie bibliothèque**, messages d'erreur |
| [Architecture et développement](docs/ARCHITECTURE.md) | modules, API Python, ajout d'un format, tests |
| [Rapport scientifique](docs/RAPPORT.md) | théorie, méthode, mesures, protocole ABX |

> **Attention** : les fichiers de sortie existants sont **écrasés sans confirmation**, et il
> peut s'agir d'un original (`morceau.wav` converti en MP3 remplace un `morceau.mp3`
> voisin). Choisissez un dossier de destination séparé et vide.
> Détails : [Limites et dépannage](docs/DEPANNAGE.md#écrasement-de-fichiers).

---

## Installation

### Paquet Ubuntu (24.04 ou plus récent, amd64)

Le paquet est publié sur la branche
[`installateur-ubuntu`](https://github.com/Mockingbird01001/audio-compression/tree/installateur-ubuntu/installateur).
Depuis un clone du dépôt :

```bash
git fetch origin
git show origin/installateur-ubuntu:installateur/audiocomp_3.2.0_amd64.deb > /tmp/audiocomp.deb
sudo apt install /tmp/audiocomp.deb     # installe aussi ffmpeg
audiocomp                               # ou « audiocomp » dans le menu des applications
sudo apt remove audiocomp               # désinstallation
```

### Windows

L'installateur `audiocomp-3.2.0-setup.exe` (ffmpeg inclus) est sur la branche
[`installateur-windows`](https://github.com/Mockingbird01001/audio-compression/tree/installateur-windows/installateur).

Il est aussi disponible dans l'onglet **Actions** du dépôt (workflow « Installateur
Windows ») ou sur la page **Releases** pour une version taguée. Pour le construire
soi-même (Python 3.10+ et [Inno Setup 6](https://jrsoftware.org/isdl.php)) :

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# -> dist\audiocomp-<version>-setup.exe
```

### Depuis les sources

Prérequis : **Python ≥ 3.9** et **ffmpeg** (avec libopus, libmp3lame, libvorbis).

```bash
sudo apt install ffmpeg            # Debian / Ubuntu
brew install ffmpeg                # macOS
# Windows : https://ffmpeg.org/download.html (ajouter ffmpeg au PATH)

pip install -r requirements.txt    # numpy, PySide6
python audiocomp.py
```

Avec le paquet installé, remplacez `python audiocomp.py` par `audiocomp` dans les
exemples ci-dessous.

## Utilisation rapide

### Application

```bash
python audiocomp.py          # sans argument : ouvre l'application
```

1. **Glissez-déposez** des fichiers ou des dossiers dans la fenêtre.
2. À droite, réglez le **format** (« Origine » par défaut), la **qualité** et la **destination**.
3. Cliquez sur **Compresser**. Un bilan donne l'espace gagné et, pour chaque fichier, le
   ratio, la similarité avec l'original et le bruit.

### Ligne de commande

```bash
python audiocomp.py morceau.wav                          # -> morceau.opus
python audiocomp.py album/ -p auto -o sortie/            # débit minimal inaudible
python audiocomp.py musique/ -f origine -p auto -o sortie/
python audiocomp.py master.wav -f flac --reduction-bits  # FLAC plus petit
python audiocomp.py --compare original.flac copie.mp3    # mesure seule
```

Toutes les options : [docs/CLI.md](docs/CLI.md).

## Lire le rapport de mesure

```
Taille            : 34.38 Mo -> 3.71 Mo  (x9.27, -89.2 %)
SNR / SNR segm.   : 23.78 dB / 24.35 dB
Distance log-spec.: 2.03 dB
NMR total         : -17.66 dB   (< 0 dB = bruit sous le masque)
Trames perturbées : 0.0 %  (NMR max bande > 1.5 dB)
NMR strict        : 7.9 dB, 94.5 % trames  (borne pessimiste, forme d'onde)
Verdict           : quasi indétectable (bruit nettement sous le seuil de masquage)
```

* **NMR total** : énergie de l'erreur divisée par le seuil de masquage, par bande
  critique. En dessous de 0 dB, l'erreur est théoriquement masquée par la musique.
  Le verdict « quasi indétectable » exige moins de −10 dB.
* **Trames perturbées** : pourcentage de fenêtres de 43 ms où au moins une bande dépasse
  son masque de plus de 1,5 dB (même seuil que la grandeur *RelDistFrames* de PEAQ).
* **SNR** : un SNR modeste (20–35 dB) est **normal** pour un codec perceptuel, qui
  place volontairement son bruit sous le seuil de masquage plutôt que de le minimiser.
  Le SNR seul ne dit rien de l'audibilité ; voir le rapport, section 4.
* **NMR strict** : variante très pessimiste fondée sur la forme d'onde, donnée
  pour information.

Ces mesures sont des **estimations objectives**. Pour une preuve formelle, faites
un test d'écoute ABX (voir [docs/RAPPORT.md §7](docs/RAPPORT.md#7-validation-subjective--protocole-abx)).

## Structure du projet

```
audiocomp.py   point d'entrée : application sans argument, sinon ligne de commande
gui.py         application (Qt / PySide6)
cli.py         ligne de commande
core.py        décodage, filtre, encodage, modèle psychoacoustique, mesures
auto.py        recherche du débit minimal inaudible
lissage.py     fusion / lissage des fréquences, réduction de bits
assets/        polices et icônes
tests/         tests (pytest)
docs/          documentation, rapport et mesures brutes
```

## Tests

```bash
pip install pytest
python -m pytest -q
```

## Licence

**GNU GPL v3** (fichier [LICENSE](LICENSE)) : utilisation, copie, modification et
redistribution **gratuites et libres**, y compris à des fins commerciales. Les
versions modifiées qui sont redistribuées doivent rester sous GPL v3 et fournir
leur code source.

Les polices Space Grotesk et Instrument Serif (`assets/fonts/`) sont sous licence
SIL Open Font License 1.1 ; leurs licences sont fournies à côté. Qt / PySide6 (LGPL v3), ffmpeg, libopus, LAME et libvorbis sont des logiciels tiers sous
leurs propres licences (LGPL/GPL/BSD).
