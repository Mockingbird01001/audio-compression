# Guide d'utilisation

Voir aussi : [ligne de commande](CLI.md) · [limites et dépannage](DEPANNAGE.md) ·
[architecture](ARCHITECTURE.md)

## 1. Choisir un format et un profil

| Besoin | Recommandation |
|---|---|
| Taille minimale, lecteurs récents (navigateurs, Android, VLC…) | `-f opus -p auto` (ou `-p equilibre` pour un débit fixe) |
| Taille minimale, prudence maximale | `-f opus -p auto --cible -15` |
| Archive presque sans perte, beaucoup plus petite que FLAC | `-f flac --reduction-bits` |
| Compatibilité maximale (autoradio, vieux baladeurs) | `-f mp3 -p transparent` (LAME V0) |
| Écosystème Apple | `-f m4a -p transparent` |
| Archivage, aucune perte acceptée (source jusqu'à 24 bits) | `-f flac` (−40 à −65 % selon le contenu) |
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
* **Destination séparée.** Rien n'est écrasé, mais les résultats sont plus faciles à retrouver dans
  un dossier à part.
* **Ne pas recompresser en boucle** (génération de pertes).
* **Écrêtage.** Un signal décodé au-delà de ±1,0 est écrêté avant encodage. Les sources
  masterisées très fort peuvent donc légèrement saturer après filtrage.
* **Métadonnées.** Les tags (titre, artiste, pochette) ne sont pas recopiés dans cette
  version.

## 3. Application

Ouvrez **audiocomp** depuis le menu des applications (paquet installé), ou lancez
`python audiocomp.py`. `--gui fichiers…` l'ouvre avec des fichiers déjà chargés.

La fenêtre a deux zones : les fichiers à gauche, les réglages à droite.

| Élément | Rôle |
|---|---|
| Zone de dépôt | glisser-déposer de fichiers **et de dossiers**, n'importe où dans la fenêtre ; un clic ouvre le sélecteur. Elle se réduit à un bandeau « Ajouter des fichiers » dès que la liste n'est plus vide |
| Liste | nom et taille, puis *En attente*, **pourcentage** et étape en cours, enfin le ratio ou *Échec*. Le × retire un fichier ; un double-clic rouvre son résultat |
| Vider la liste | retire tous les fichiers (les fichiers sur le disque ne sont pas touchés) |
| **Format** | **Origine** (par défaut), Opus, MP3, AAC, FLAC. Ogg Vorbis, WAV et AIFF se choisissent en ligne de commande |
| **Qualité** | Auto (par défaut), Maximale, Équilibrée, Compacte. Sans objet en FLAC |
| **Traitements** | réduction de bits (fichiers FLAC), lissage, fusion |
| **Destination** | à côté des originaux (par défaut), ou un dossier au choix ; *Rétablir* revient au défaut |
| **Compresser** | devient **Annuler** pendant le traitement ; en dessous, l'avancement du lot |

**Format « Origine »** : chaque fichier garde son extension. À côté de l'original, la
sortie s'appelle `nom.compressed.ext`. Dans tous les formats, un nom déjà pris est numéroté
(`nom (2).ext`) : aucun fichier existant n'est remplacé. Les entrées WMA, ALAC (`.alac`), APE, WavPack,
MKA, WebM et MP4 ne peuvent pas être réécrites dans leur format et finissent en *Échec* :
choisissez alors un autre format.

Un fichier déjà compressé n'est pas retraité. Pour le recompresser avec d'autres
réglages, retirez-le de la liste puis ajoutez-le de nouveau.

Le pourcentage suit les étapes réelles (décodage, filtrage, essais de débit, encodage,
mesure). En qualité Auto, la recherche peut finir tôt : le pourcentage saute alors en avant.

**Fenêtre de résultat** : elle s'ouvre à la fin du lot, avec le bilan (espace gagné,
taille totale, ratio moyen), le bouton *Ouvrir le dossier* et, par fichier :

| Valeur | Définition |
|---|---|
| Ratio de compression | taille d'origine ÷ taille compressée |
| Similarité | 100 % − part des fenêtres de 43 ms où une bande critique dépasse son seuil de masquage de plus de 1,5 dB, c'est-à-dire la part du morceau sans différence perceptible prédite |
| Bruit | 100 × Σ(\|X\| − \|Y\|)² / Σ\|X\|², sur les spectres d'amplitude : énergie de l'écart rapportée à celle du signal |

Le bruit en % ne suffit pas à juger l'audibilité. Le témoin MP3 64 kb/s n'a que
0,72 % de bruit, mais 52,8 % de similarité seulement : son bruit tombe là où il
s'entend. Opus automatique a 0,28 % de bruit et 99,0 % de similarité.

**Annuler** s'arrête après le fichier en cours. Fermer la fenêtre pendant un traitement
demande une confirmation.

## 4. Lire le rapport de la ligne de commande

| Ligne | Sens |
|---|---|
| NMR total | bruit rapporté au seuil de masquage ; sous 0 dB, l'erreur est théoriquement masquée |
| Trames perturbées | % de fenêtres de 43 ms où une bande dépasse son masque de plus de 1,5 dB |
| SNR, distance log-spectrale | mesures classiques ; elles ne disent rien de l'audibilité à elles seules |
| NMR strict | borne très pessimiste fondée sur la forme d'onde, pour information |

| Verdict | Condition |
|---|---|
| quasi indétectable | NMR total < −10 dB et moins de 1 % de trames perturbées |
| très probablement transparent | NMR total < −6 dB et moins de 5 % |
| artefacts possibles | NMR total < 0 dB |
| dégradation probablement audible | sinon |

Ces mesures sont des estimations. Pour trancher, faites un
[test d'écoute ABX](RAPPORT.md#7-validation-subjective--protocole-abx).
