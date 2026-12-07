# Limites et dépannage

## Écrasement de fichiers

Les sorties existantes sont remplacées **sans confirmation**, dans l'application comme en
ligne de commande. Seul le fichier en cours de traitement est protégé. Cas dangereux :

* un dossier contient `morceau.mp3` et `morceau.wav`, et vous convertissez en MP3 à côté
  des originaux : la sortie de `morceau.wav` **remplace l'original** `morceau.mp3` ;
* `a/piste.wav` et `b/piste.wav` envoyés vers le même dossier : un seul résultat reste ;
* relancer sur un dossier déjà traité recompresse aussi les sorties précédentes.

**Parade** : une destination séparée et vide, et une sauvegarde des originaux.

## Autres limites

| Limite | Conséquence |
|---|---|
| FLAC, WAV et AIFF sont écrits en **16 bits** | une source 24 bits ou flottante perd de la précision : le résultat n'est pas « sans perte » |
| Métadonnées non recopiées | titre, artiste, pochette disparaissent |
| Première piste audio seulement | les autres pistes et l'image des vidéos sont abandonnées |
| « Origine » conserve l'extension, pas toujours le codec | un `.m4a` ALAC devient de l'AAC (avec perte), un `.ogg` Opus devient du Vorbis |
| Signal au-delà de ±1,0 | écrêté avant encodage |
| Sortie parfois plus grosse que l'entrée | source déjà très compressée ; le fichier est quand même conservé |
| Recompression d'un format avec perte | les pertes s'additionnent ; la mesure compare à l'entrée, pas au master |
| Mesures prédites par un modèle | pas une preuve d'écoute ([protocole ABX](RAPPORT.md#7-validation-subjective--protocole-abx)) |
| Fichiers entièrement chargés en mémoire | les très longs enregistrements demandent beaucoup de RAM |

## Messages d'erreur

| Message | Solution |
|---|---|
| `'ffmpeg' est introuvable` (ou `'ffprobe'`) | `sudo apt install ffmpeg` |
| `impossible de garder le format .xxx` | choisir Opus, MP3, AAC ou FLAC au lieu d'« Origine » |
| `Aucun flux audio dans …` | le fichier ne contient pas de son |
| `Lecture impossible de …` | fichier corrompu, absent ou non lisible |
| `Encodage impossible` | vérifier l'espace disque, les droits et les codecs (`ffmpeg -encoders`) |
| `ModuleNotFoundError` | `pip install -r requirements.txt` |

## Questions fréquentes

**Le bouton Compresser est grisé.** La liste est vide ou tout est déjà compressé :
retirez un fichier et ajoutez-le de nouveau.

**La qualité Auto est lente.** Elle encode et mesure environ 5 fois par fichier.
Choisissez Maximale ou Équilibrée pour aller plus vite.

**L'application ne s'ouvre pas.** Lancez `audiocomp` (ou `python audiocomp.py`) dans un
terminal et lisez le message.
