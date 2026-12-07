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
| FLAC (sans perte) | 12,81 Mo | −63 % | — | identique au bit près |
| **Opus `auto`** (72 kb/s retenu) | **1,66 Mo** | **−95 %** | −11,1 dB | quasi indétectable* |
| **MP3 `auto`** (V5 retenu) | **2,59 Mo** | **−92 %** | −12,4 dB | quasi indétectable* |
| **FLAC + `--reduction-bits`** | **8,63 Mo** | **−75 %** | −22,5 dB | quasi indétectable |

\* Le profil `auto` se place volontairement près de la limite fixée (NMR −10 dB).
Il dépend donc entièrement de la justesse du modèle : validez-le par un test ABX
(rapport §7), ou durcissez la cible avec `--cible -15`.

La justification complète (théorie, méthode, mesures, limites) se trouve dans
**[docs/RAPPORT.md](docs/RAPPORT.md)**.

---

## Installer l'application sur Windows

Téléchargez `audiocomp-<version>-setup.exe` (onglet **Actions** du dépôt, workflow
« Installateur Windows », ou page **Releases** pour une version taguée), puis lancez-le :
l'application s'installe avec son raccourci dans le menu Démarrer ; ffmpeg est inclus.
L'installateur reste sous les 100 Mo.

Pour construire l'installateur soi-même sur un PC Windows (Python 3.10+ et
[Inno Setup 6](https://jrsoftware.org/isdl.php)) :

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# -> dist\audiocomp-<version>-setup.exe
```

## Installation depuis les sources

Prérequis : **Python ≥ 3.9** et **ffmpeg** (avec libopus, libmp3lame, libvorbis).

```bash
# Debian / Ubuntu
sudo apt install ffmpeg
# macOS
brew install ffmpeg
# Windows : https://ffmpeg.org/download.html (ajouter ffmpeg au PATH)

pip install -r requirements.txt    # numpy, PySide6 (interface graphique)
```

## Utilisation rapide

### Interface graphique

```bash
python audiocomp.py          # sans argument : ouvre l'application
```

1. **Glissez-déposez** des fichiers ou des dossiers audio n'importe où dans la fenêtre,
   ou cliquez sur la zone de dépôt.
2. Dans le panneau de droite, choisissez le format : **Origine** (par défaut : chaque
   fichier garde son format et son extension, par exemple `morceau.mp3` →
   `morceau.compressed.mp3`), **Opus**, **MP3**, **AAC** ou **FLAC**. La qualité, les
   traitements et le dossier de destination se règlent juste en dessous.
3. Cliquez sur **Compresser**. Chaque fichier affiche son **pourcentage
   d'avancement** et l'étape en cours ; le bas du panneau donne l'avancement du lot entier. Le même
   bouton devient **Annuler** pendant le traitement.
4. À la fin, une fenêtre affiche le bilan du lot (espace gagné, taille totale, ratio
   moyen) et, pour chaque fichier :
   * le **ratio de compression** (ex. 20,7 : 1, soit 34,4 Mo → 1,7 Mo) ;
   * la **similarité** : part du morceau sans différence perceptible avec l'original ;
   * le **bruit** : énergie de l'écart avec l'original, en % de l'énergie du signal.

   Double-cliquez un fichier compressé pour revoir ses résultats.

### Ligne de commande

```bash
# un fichier -> morceau.opus à côté de la source (profil transparent)
python audiocomp.py morceau.mp3

# un dossier entier en MP3, profil equilibre, dans sortie/, rapport JSON
python audiocomp.py musique/ -f mp3 -p equilibre -o sortie/ --json rapport.json

# débit minimal inaudible, choisi fichier par fichier
python audiocomp.py album/ -p auto -f opus -o sortie/

# garder le format et l'extension d'origine (morceau.mp3 -> morceau.compressed.mp3)
python audiocomp.py musique/ -f origine -p auto

# FLAC « quasi sans perte » : bits inaudibles retirés
python audiocomp.py master.wav -f flac --reduction-bits

# mesurer la différence entre deux fichiers existants
python audiocomp.py --compare original.flac copie.mp3
```

| Option | Rôle | Défaut |
|---|---|---|
| `-f, --format` | `opus`, `mp3`, `m4a`, `aac`, `ogg`, `flac`, `wav`, `aiff`, ou `origine` (garde le format de chaque fichier) | `opus` |
| `-p, --profile` | `transparent`, `equilibre`, `compact`, `auto` | `transparent` |
| `--cible DB` | profil `auto` : NMR total maximal | `-10` |
| `--max-perturbe PCT` | profil `auto` : % maximal de trames perturbées | `1` |
| `--lissage` | lisse les amplitudes par bande critique (≥ 18 Bark) | — |
| `--fusion` | met à zéro les raies masquées les plus faibles | — |
| `--reduction-bits` | retire les bits de poids faible inaudibles (utile en FLAC) | — |
| `--marge DB` | marge de sécurité sous le masque pour ces trois traitements | `6` |
| `-c, --cutoff` | coupure du passe-bas en Hz, `none`, ou `auto` (selon profil) | `auto` |
| `-o, --outdir` | dossier de sortie | dossier source |
| `--json FICHIER` | enregistre les mesures | — |
| `--no-eval` | encode sans mesurer (plus rapide) | — |
| `--compare A B` | mesure seulement | — |
| `--gui` | ouvre l'interface (avec les fichiers donnés déjà chargés) | — |

### En Python

```python
from audiocomp import compress, format_report

rapport = compress("concert.flac", "concert.opus", profile="equilibre")
print(format_report(rapport))
```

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
un test d'écoute ABX (voir [docs/RAPPORT.md §7](docs/RAPPORT.md#7-validation-subjective-protocole-abx)).

## Structure du projet

```
audiocomp.py   point d'entrée : interface graphique sans argument, sinon ligne de commande
gui.py         interface graphique (Qt / PySide6, glisser-déposer)
cli.py         ligne de commande
core.py        décodage, passe-bas RIF, encodage, modèle psychoacoustique, métriques
auto.py        recherche du débit minimal inaudible
lissage.py     fusion / lissage des fréquences, réduction de bits
assets/        polices (Space Grotesk, Instrument Serif) et icônes de l'interface
tests/         tests unitaires et test de l'interface (pytest)
docs/
  GUIDE.md     documentation utilisateur et développeur
  RAPPORT.md   rapport technique et scientifique
  figures/     graphiques du rapport
  resultats_wave.json   mesures brutes (profils fixes)
  resultats_v2.json     mesures brutes (auto, lissage, fusion, bits)
```

## Tests

```bash
python -m pytest -q
```

## Licence

**GNU GPL v3** (fichier [LICENSE](LICENSE)) : utilisation, copie, modification et
redistribution **gratuites et libres**, y compris à des fins commerciales. Les
versions modifiées qui sont redistribuées doivent rester sous GPL v3 et fournir
leur code source.

Les polices Space Grotesk et Instrument Serif (`assets/fonts/`) sont sous licence
SIL Open Font License 1.1 ; leurs licences sont fournies à côté. Qt / PySide6 (LGPL v3), ffmpeg, libopus, LAME et libvorbis sont des logiciels tiers sous leurs propres
licences (LGPL/GPL/BSD) ; ils sont appelés comme programmes externes.
