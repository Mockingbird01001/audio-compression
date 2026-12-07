# Ligne de commande

```
python audiocomp.py [options] fichiers_ou_dossiers…
```

Avec le paquet installé : `audiocomp [options] …`. Sans aucun argument, l'application
graphique s'ouvre. Les dossiers sont parcourus avec leurs sous-dossiers.

## Options

| Option | Rôle | Défaut |
|---|---|---|
| `-f, --format` | `opus`, `mp3`, `m4a`, `aac`, `ogg`, `oga`, `flac`, `wav`, `aif`, `aiff`, `origine` | `opus` |
| `-p, --profile` | `transparent`, `equilibre`, `compact`, `auto` (ignoré en FLAC, WAV, AIFF) | `transparent` |
| `--cible DB` | profil `auto` : NMR total maximal | `-10` |
| `--max-perturbe PCT` | profil `auto` : % maximal de trames perturbées | `1` |
| `--lissage` | lisse les amplitudes par bande critique (≥ 18 Bark) | non |
| `--fusion` | met à zéro les raies masquées les plus faibles | non |
| `--reduction-bits` | retire les bits de poids faible inaudibles (utile en FLAC) | non |
| `--marge DB` | marge sous le seuil de masquage pour ces trois traitements | `6` |
| `-c, --cutoff` | passe-bas en Hz, `none` (ou `0`), `auto` (selon le profil) | `auto` |
| `-o, --outdir` | dossier de sortie, créé au besoin | dossier de la source |
| `--no-eval` | ne mesure pas le résultat (les essais du profil `auto` restent mesurés) | non |
| `--json FICHIER` | enregistre les mesures | aucun |
| `--compare A B` | compare deux fichiers existants, sans rien encoder | aucun |
| `--gui` | ouvre l'application avec les fichiers donnés | non |
| `--version`, `-h` | version, aide | |

Un passe-bas trop proche de la moitié de la fréquence d'échantillonnage (coupure
+ 1 kHz au-delà) est ignoré.

## Noms de sortie

`<dossier>/<nom>.<format>`. Si ce chemin est la source elle-même :
`<nom>.compressed.<format>`. Aucun fichier existant n'est remplacé : un nom déjà pris est
numéroté (`<nom> (2).<format>`). Avec `-o`, tous les fichiers arrivent dans le même
dossier, sans l'arborescence d'origine. Relancer sur un dossier déjà traité recompresse
aussi les sorties précédentes.

## Exemples

```bash
# un dossier en MP3, profil equilibre, avec rapport
python audiocomp.py musique/ -f mp3 -p equilibre -o sortie/ --json rapport.json

# débit automatique plus prudent
python audiocomp.py album/ -p auto --cible -15 -o sortie/

# garder le format de chaque fichier
python audiocomp.py musique/ -f origine -p auto -o sortie/

# FLAC avec réduction de bits, marge plus large
python audiocomp.py master.wav -f flac --reduction-bits --marge 9 -o sortie/

# mesurer une conversion faite ailleurs
python audiocomp.py --compare original.flac copie.mp3
```

## Rapport JSON

Une liste, un objet par fichier :

| Clés | Contenu |
|---|---|
| `source`, `output`, `profile`, `cutoff_hz` | ce qui a été fait |
| `sample_rate`, `channels`, `duration_s` | signal |
| `size_in_bytes`, `size_out_bytes`, `ratio`, `reduction_pct`, `bitrate_in_kbps`, `bitrate_out_kbps` | taille |
| `similarity_pct`, `noise_pct`, `snr_db`, `segmental_snr_db`, `lsd_db`, `lag_samples`, `energy_removed_above_cutoff_db` | mesures |
| `nmr`, `nmr_strict` | `total_nmr_db`, `disturbed_frames_pct`, `max_band_nmr_db`, `band_nmr_db` |
| `verdict` | texte |
| `extra.recherche_debit` | réglage choisi et essais (profil `auto`) |
| `extra.lissage` | statistiques des traitements |

## Code de retour

`0` en cas de succès, `1` sur une erreur audio, `2` sur une option invalide. À la
première erreur audio, **le lot s'arrête** et le JSON n'est pas écrit.
