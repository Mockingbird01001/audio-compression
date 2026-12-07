# Architecture et développement

| Module | Rôle |
|---|---|
| `audiocomp.py` | point d'entrée |
| `cli.py` | options et boucle de traitement en ligne de commande |
| `gui.py` | application Qt : `MainWindow`, `Worker` (fil séparé), `ResultsDialog` |
| `core.py` | entrées/sorties ffmpeg, passe-bas, modèle psychoacoustique, `Report`, version |
| `auto.py` | recherche du débit par dichotomie |
| `lissage.py` | traitements guidés par le masquage |

L'application impose sa palette claire et la police Space Grotesk (`assets/fonts/`),
quel que soit le thème du système. Les installateurs sont construits sur les branches
`installateur-ubuntu` et `installateur-windows`, qui contiennent aussi des allègements
absents de `main` (NumPy à la place de SciPy, ffmpeg sans ffprobe).

## 1. Chaîne de traitement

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
| `output_path(src, fmt, outdir)` | nom de sortie libre, jamais un fichier existant |
| `probe(path)` | fréquence, canaux, durée, codec (ffprobe) |
| `decode(path, sr, ch)` | tout format → `np.ndarray float32 [n, ch]` |
| `design_lowpass / lowpass` | filtre RIF à phase linéaire, 100 dB de réjection, retard compensé |
| `encode(x, sr, out, profile, bits=16)` | format choisi par l'extension de `out` ; `bits` : 16 ou 24 pour FLAC, WAV, AIFF |
| `nmr(ref, test, sr, mode)` | modèle psychoacoustique (voir rapport §3) |
| `align(ref, test)` | compense le retard de l'encodeur par intercorrélation |
| `measure(src, out)` | rapport complet (`Report`) |
| `auto.search_bitrate(...)` | dichotomie sur l'échelle de réglages du format |
| `lissage.lisser(x, sr, ...)` | fusion / lissage / réduction de bits sous le masque |
| `compress(src, out, profile)` | chaîne complète |

## 2. API Python

```python
from core import compress, format_report   # depuis la racine du projet

rapport = compress("concert.flac", "concert.opus", profile="auto")
print(format_report(rapport))
print(rapport.ratio, rapport.similarity_pct)
```

`compress(src, out, profile="transparent", cutoff="auto", evaluate=True, progress=…,
lissage=False, lissage_opts=None, cible_nmr=-10.0, max_perturbe_pct=1.0, fraction=…)`
renvoie un `Report`, ou `None` si `evaluate=False`. Le format suit l'extension de `out`.
`progress` reçoit un message par étape, `fraction` l'avancement de 0 à 1. Les erreurs
de lecture et d'encodage lèvent `AudioError`. `compress` écrit à l'endroit demandé : pour
ne rien écraser, construisez `out` avec `output_path`.

## 3. Étendre

### Ajouter un format

1. Ajouter l'extension dans `FORMATS` : `".ext": (famille, codec_ffmpeg, conteneur)`.
2. Ajouter les options de la famille dans chaque entrée de `PROFILES`.
3. Pour un format avec perte, ajouter son échelle de réglages dans `LADDERS` (`auto.py`).
4. Pour l'application, ajouter un bouton dans `FORMATS_UI` (`gui.py`).
5. Ajouter l'extension au test paramétré `test_roundtrip_all_formats`.

### Ajouter un profil

Ajouter une entrée dans `PROFILES` (clé `cutoff` + options par famille). Elle
apparaît automatiquement dans la CLI. Pour l'interface, ajoutez-le aussi à
`PROFILES_UI` dans `gui.py`, avec son libellé et sa description.

## 4. Tests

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

## 5. Reproduire les mesures du rapport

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
