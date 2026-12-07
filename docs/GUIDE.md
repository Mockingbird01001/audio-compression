# Guide d'utilisation et de développement

## 1. Choisir un format et un profil

| Besoin | Recommandation |
|---|---|
| Taille minimale, lecteurs récents (navigateurs, Android, VLC…) | `-f opus -p auto` (ou `-p equilibre` pour un débit fixe) |
| Taille minimale, prudence maximale | `-f opus -p auto --cible -15` |
| Archive presque sans perte, beaucoup plus petite que FLAC | `-f flac --reduction-bits` |
| Compatibilité maximale (autoradio, vieux baladeurs) | `-f mp3 -p transparent` (LAME V0) |
| Écosystème Apple | `-f m4a -p transparent` |
| Archivage, aucune perte acceptée | `-f flac` (−40 à −65 % selon le contenu) |
| Conserver un WAV (ex. pour un logiciel exigeant du PCM) | `-f wav -c none` (aucun gain de taille) |

### Profils

| Profil | Pré-filtre passe-bas | Opus | MP3 (LAME VBR) | AAC | Vorbis |
|---|---|---|---|---|---|
| `transparent` | aucun | 160 kb/s | V0 (~245 kb/s) | 256 kb/s | q7 |
| `equilibre` | 18 kHz | 128 kb/s | V2 (~190 kb/s) | 192 kb/s | q5 |
| `compact` | 16 kHz | 96 kb/s | V4 (~165 kb/s) | 128 kb/s | q3 |

Les débits indiqués sont nominaux. En VBR, le débit réel dépend du contenu.

### Profil `auto`

Échelles de réglage explorées par dichotomie (environ 5 encodages par fichier) :

| Format | Réglages essayés |
|---|---|
| Opus | 32 à 256 kb/s, pas de 8 |
| MP3 | V9 à V0 |
| AAC | 64 à 320 kb/s, pas de 16 |
| Vorbis | q0 à q10 |

Un réglage est accepté si NMR total ≤ `--cible` (défaut −10 dB) **et** si les trames
perturbées ≤ `--max-perturbe` (défaut 1 %). L'historique des essais est écrit dans le
JSON (`extra.recherche_debit`). Le temps de traitement est environ 5 fois plus long
qu'en profil fixe.

### Fusion, lissage, réduction de bits

| Option | Effet mesuré (fichier de test, rapport §10) | À utiliser |
|---|---|---|
| `--reduction-bits` | FLAC −33 %, NMR −22,5 dB | **oui, avec FLAC/WAV** |
| `--lissage` | Opus : même taille, un peu moins de trames perturbées ; FLAC : **+10 à +14 %** | expérimental, avant Opus |
| `--fusion` | Opus : **+23 %** ; FLAC : −3 % | expérimental |

`--marge` (défaut 6 dB) fixe la distance minimale sous le seuil de masquage.
Une marge plus grande est plus sûre, mais l'effet est plus faible.

## 2. Bonnes pratiques

* **Partir de la meilleure source.** Recompresser un MP3 en Opus additionne les deux
  pertes. Le programme le fait, mais le gain est faible et la mesure ne compare qu'au
  fichier d'entrée, pas au master d'origine.
* **Ne pas recompresser en boucle** (génération de pertes).
* **Écrêtage.** Un signal décodé au-delà de ±1,0 est écrêté avant encodage. Les sources
  masterisées très fort peuvent donc légèrement saturer après filtrage.
* **Métadonnées.** Les tags (titre, artiste, pochette) ne sont pas recopiés dans cette
  version.

## 3. Interface graphique

`python audiocomp.py`, sans argument, ouvre l'application (Qt / PySide6).
`python audiocomp.py --gui fichiers…` l'ouvre avec des fichiers déjà chargés.

L'application tient sur un seul écran :

| Élément | Rôle |
|---|---|
| Zone de dépôt | glisser-déposer de fichiers **et de dossiers**, n'importe où dans la fenêtre ; un clic ouvre le sélecteur. Elle occupe tout l'écran tant que la liste est vide, puis se réduit à un bandeau « Ajouter d'autres fichiers » |
| Liste | nom, taille, puis l'état : *En attente*, barre et **pourcentage** pendant le traitement, *✓ ratio* une fois terminé, *Échec* (détail en infobulle). Le × retire un fichier ; un double-clic rouvre ses résultats |
| Format | pastilles Opus, MP3, AAC, FLAC, avec une phrase d'aide sous le choix. Ogg Vorbis et WAV restent disponibles en ligne de commande |
| Options avancées (repliées) | **Qualité** : Auto, Maximale, Équilibrée, Compacte (désactivée en FLAC). **Traitements** : réduction de bits (FLAC uniquement), lissage, fusion. **Destination** : à côté des originaux, ou un dossier au choix |
| Barre du bas | avancement du lot (« 47 % · fichier 2/3 · Essai 80k »), *Vider la liste*, bouton **Compresser** qui devient **Annuler** pendant le traitement |

Le pourcentage d'un fichier suit les étapes réelles de la compression, pondérées par
leur durée : décodage, filtrage, essais de débit du profil Auto, encodage et mesure.
En profil Auto, la dichotomie peut finir avant le nombre maximal d'essais : le
pourcentage fait alors un saut en avant. Il ne recule jamais.

**Fenêtre de résultat** : elle s'ouvre à la fin du lot, avec trois valeurs par fichier.

| Valeur | Définition |
|---|---|
| Ratio de compression | taille d'origine ÷ taille compressée |
| Similarité | 100 % − part des fenêtres de 43 ms où une bande critique dépasse son seuil de masquage de plus de 1,5 dB, c'est-à-dire la part du morceau sans différence perceptible prédite |
| Bruit | 100 × Σ(\|X\| − \|Y\|)² / Σ\|X\|², sur les spectres d'amplitude : énergie de l'écart rapportée à celle du signal |

Le bruit en % ne suffit pas à juger l'audibilité. Le témoin MP3 64 kb/s n'a que
0,72 % de bruit, mais 52,8 % de similarité seulement : son bruit tombe là où il
s'entend. Opus automatique a 0,28 % de bruit et 99,0 % de similarité.

**Apparence.** L'interface applique sa propre palette claire (papier, encre, orange)
et ses polices, embarquées dans `assets/fonts/`. Elle reste donc identique et lisible
quel que soit le thème du système, y compris en thème sombre (GNOME `prefer-dark`).
`tests/test_gui.py` vérifie ce point en démarrant l'application avec une palette sombre.

Le traitement tourne dans un fil séparé (`QThread`) : la fenêtre reste utilisable.
**Annuler** arrête après le fichier en cours. Fermer la fenêtre pendant un traitement
demande une confirmation.

## 4. Architecture

```
            ┌────────────┐   float32    ┌──────────────┐   float32   ┌────────────┐
 fichier ──►│ decode()   │─────────────►│ lowpass()    │────────────►│ encode()   │──► fichier
 (ffmpeg)   │ ffmpeg→PCM │  [n, canaux] │ RIF Kaiser   │             │ PCM→ffmpeg │    compressé
            └────────────┘              └──────────────┘             └────────────┘
                   │                                                        │
                   └──────────────► measure() ◄─────────────────────────────┘
                                    align() → snr / lsd / nmr(peaq) / nmr(strict)
```

| Fonction (`core.py`) | Rôle |
|---|---|
| `probe(path)` | fréquence, canaux, durée, codec (ffmpeg seul) |
| `decode(path, sr, ch)` | tout format → `np.ndarray float32 [n, ch]` |
| `design_lowpass / lowpass` | filtre RIF à phase linéaire, 100 dB de réjection, retard compensé |
| `encode(x, sr, out, profile)` | format choisi par l'extension de `out` |
| `nmr(ref, test, sr, mode)` | modèle psychoacoustique (voir rapport §3) |
| `align(ref, test)` | compense le retard de l'encodeur par intercorrélation |
| `measure(src, out)` | rapport complet (`Report`) |
| `auto.search_bitrate(...)` | dichotomie sur l'échelle de réglages du format |
| `lissage.lisser(x, sr, ...)` | fusion / lissage / réduction de bits sous le masque |
| `compress(src, out, profile)` | chaîne complète |

### Ajouter un format

1. Ajouter l'extension dans `FORMATS` : `".ext": (famille, codec_ffmpeg, conteneur)`.
2. Ajouter les options de la famille dans chaque entrée de `PROFILES`.
3. Pour l'interface, ajouter une pastille dans `FORMATS_UI` (`gui.py`).
4. Ajouter l'extension au test paramétré `test_roundtrip_all_formats`.

### Ajouter un profil

Ajouter une entrée dans `PROFILES` (clé `cutoff` + options par famille). Elle
apparaît automatiquement dans la CLI. Pour l'interface, ajoutez-le aussi à
`PROFILES_UI` dans `gui.py`, avec son libellé et sa description.

## 5. Tests

```bash
python -m pytest -q
```

Les tests couvrent : l'échelle de Bark et le seuil absolu d'audition, la planéité
du passe-bas en bande passante (< 0,01 dB) et sa réjection (> 90 dB), l'absence de
retard, le NMR (signal identique, bruit fort, offset DC), l'aller-retour
d'encodage dans chaque format, la reconstruction parfaite de la TFCT du module de
lissage, le respect du masque par chaque traitement, l'effacement réel des bits, et
le choix du réglage le plus économe par la recherche automatique.

`tests/test_gui.py` lance l'interface sans écran (`QT_QPA_PLATFORM=offscreen`). Il
simule un glisser-déposer d'un fichier et d'un dossier, puis vérifie que les fichiers
non audio et les doublons sont écartés. Il lance ensuite la compression et vérifie
les fichiers produits, l'ouverture d'une seule fenêtre de résultat et les bornes des
trois valeurs affichées.

## 6. Reproduire les mesures du rapport

```bash
for p in transparent equilibre compact; do
  python audiocomp.py wave.wav -f opus -p $p -o bench/$p --json bench/opus_$p.json
done
for f in mp3 m4a ogg flac; do
  python audiocomp.py wave.wav -f $f -o bench/transparent
done
# témoins volontairement dégradés
ffmpeg -i wave.wav -c:a libmp3lame -b:a 64k bench/ctrl_mp3_64.mp3
python audiocomp.py --compare wave.wav bench/ctrl_mp3_64.mp3
```

Les mesures brutes sont dans `docs/resultats_wave.json`.
