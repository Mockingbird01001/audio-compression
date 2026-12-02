# Rapport technique et scientifique
## Réduction de taille de fichiers audio : pourquoi la perte est quasi indétectable

*Projet audiocomp v3.2, décembre 2026*

---

### Résumé

Le programme réduit la taille d'un fichier audio PCM de **85 à 94 %**. Pour cela, il
retire l'information que l'oreille humaine ne peut pas percevoir, et non l'information
« en trop » au sens mathématique. Trois mécanismes y contribuent :

1. **Seuil absolu d'audition** : le passe-bas optionnel (16 ou 18 kHz) supprime un
   contenu dont le niveau est très inférieur au seuil d'audition dans ces fréquences.
2. **Masquage fréquentiel** : le bruit de quantification du codec (Opus, MP3,
   AAC, Vorbis) est réparti bande critique par bande critique, sous le seuil de
   masquage créé par la musique elle-même.
3. **Masquage temporel et résolution adaptative** : les codecs changent de taille de
   fenêtre pour éviter le pré-écho sur les transitoires.

Ces résultats sont **mesurés**, et pas seulement affirmés. Un modèle psychoacoustique
inspiré de la recommandation ITU-R BS.1387 (PEAQ) calcule, pour chaque fenêtre de
43 ms et chaque bande critique, le rapport bruit/masque (NMR). Sur le fichier de
test, avec les profils proposés :

* l'erreur de codage reste en moyenne **12,7 à 22,5 dB sous le seuil de masquage** ;
* au plus **0,6 % des fenêtres** ont une bande qui dépasse son masque de plus de 1,5 dB.

Des encodages témoins volontairement dégradés (MP3 64 kb/s, Opus 32 kb/s) sont
correctement détectés : NMR d'environ −6,5 dB et 26 à 47 % de fenêtres perturbées.

**Version 3.1** : deux extensions sont mesurées aux §9 et §10.
* **Débit automatique par fichier** : il cherche le plus petit réglage qui reste sous le
  masque. Gain de −55 % (Opus) et −49 % (MP3) par rapport aux profils fixes.
* **Fusion et lissage des fréquences guidés par le masquage**. Le seul traitement qui
  réduit réellement la taille est la réduction de bits (FLAC −33 %, NMR −22,5 dB).
  Le lissage et la fusion n'apportent pas de gain de taille avec Opus, qui effectue
  déjà ces opérations en interne.

**Limite à garder en tête.** Un modèle objectif ne remplace pas un test d'écoute.
Ce rapport démontre que la dégradation est *prédite* inaudible, à l'aide d'un modèle
reconnu et calibré par des témoins. La preuve formelle d'indétectabilité pour un
auditeur donné passe par un test ABX (§7).

---

### 1. Problème posé

Un fichier PCM 16 bits / 48 kHz stéréo représente 1 536 kb/s (11,5 Mo/min).
Un codage sans perte (FLAC) exploite la redondance statistique et ne gagne que 40 à 65 %.
Pour aller au-delà, il faut retirer de l'information. La question scientifique est
donc : **quelle information peut-on retirer sans que la différence soit perceptible ?**

La réponse vient de la psychoacoustique : l'oreille est un capteur à
résolution finie, en fréquence, en temps et en niveau. Tout ce qui tombe sous ses
seuils de détection peut être supprimé ou remplacé par du bruit sans effet audible.

---

### 2. Analyse de l'ancien script (`Compression_2.1.py`)

*Ce script a été supprimé du dépôt en version 3.2. Il reste consultable dans l'historique git (commit `a2f9388`).*

L'ancien script reposait sur une idée valable (filtrer passe-bas puis réduire), mais
son implémentation ne produisait pas l'effet attendu :

| Constat | Conséquence |
|---|---|
| Taille de fenêtre `N = int(sqrt(randint(0,1) + r²) / r)`, avec `randint(0,1)` qui vaut toujours 0 | `N = int(r / r) = 1` : la moyenne glissante sur 1 échantillon est l'identité, **aucun filtrage** n'a lieu |
| Seul `channels[0]` est écrit | sortie **mono** (canal gauche) : le gain de 50 % vient uniquement de la suppression du canal droit |
| Fréquence de coupure prévue : 900 Hz | si le filtre avait fonctionné, il aurait supprimé presque tout le timbre (voix, instruments) : dégradation **massivement audible** |
| Moyenne glissante (sinus cardinal en fréquence) | lobes secondaires à −13 dB seulement : très mauvais filtre passe-bas |
| WAV 8/16 bits uniquement | aucun autre format |

Mesure sur `filtered.wav` (sortie de l'ancien script) : NMR −7,1 dB, **9,9 % de
fenêtres perturbées**, SNR 8,4 dB. La perte de l'image stéréo est détectable.
Le gain de taille (×2) est par ailleurs inférieur à celui de FLAC, qui est sans perte (×2,7).

La nouvelle version conserve l'idée du pré-filtrage, mais avec un filtre correct
(§5.1). Elle confie la réduction principale à un codec perceptuel et **mesure** le
résultat.

---

### 3. Fondements psychoacoustiques

#### 3.1 Seuil absolu d'audition

Un son pur n'est perçu, en silence, qu'au-dessus d'un niveau qui dépend de sa
fréquence. L'approximation de Terhardt (1979), utilisée dans le modèle, s'écrit :

$$
T_q(f) = 3{,}64\,f^{-0{,}8} - 6{,}5\,e^{-0{,}6\,(f-3{,}3)^2} + 10^{-3}\,f^4 \quad \text{(dB SPL, } f \text{ en kHz)}
$$

| f | 1 kHz | 3,5 kHz | 10 kHz | 16 kHz | 18 kHz | 20 kHz |
|---|---|---|---|---|---|---|
| T_q (dB SPL) | 3,4 | −5,0 | 10,4 | 65,5 | 105 | 160 |

Le seuil remonte très vite au-delà de 15 kHz. Il augmente en plus avec l'âge
(presbyacousie, ISO 7029) : la plupart des adultes de plus de 30 à 40 ans n'entendent
plus de sons purs au-dessus de 15 à 17 kHz, même à fort niveau.

#### 3.2 Bandes critiques (échelle de Bark)

La cochlée analyse le son comme un banc d'environ 24 filtres passe-bande, les
**bandes critiques**. Leur largeur est d'environ 100 Hz sous 500 Hz, puis
d'environ 20 % de la fréquence centrale au-dessus. La conversion de Zwicker &
Terhardt (1980) est :

$$
z(f) = 13\,\arctan(0{,}00076\,f) + 3{,}5\,\arctan\!\big((f/7500)^2\big) \quad \text{(Bark)}
$$

#### 3.3 Masquage fréquentiel

Un son fort rend inaudibles les sons plus faibles qui tombent dans la même bande
critique ou dans une bande voisine. Le seuil de masquage s'étale de façon asymétrique :
environ +25 dB/Bark vers les graves et environ −10 dB/Bark vers les aigus. Le modèle
utilise la fonction d'étalement de Schroeder et al. (1979) :

$$
SF(\Delta z) = 15{,}81 + 7{,}5\,(\Delta z + 0{,}474) - 17{,}5\,\sqrt{1 + (\Delta z + 0{,}474)^2}\ \ \text{dB}
$$

Le **seuil de masquage** de la bande *k* vaut l'énergie étalée, moins un décalage
(offset), avec pour plancher le seuil absolu :

$$
M_k = \max\!\Big(\sum_j E_j \cdot 10^{SF(k-j)/10} \cdot 10^{-O_k/10},\ T_{q,k}\Big)
$$

#### 3.4 Masquage temporel

Un son fort masque aussi ce qui le suit (post-masquage, 50 à 200 ms) et, plus
faiblement, ce qui le précède (pré-masquage, environ 5 à 20 ms). Les codecs
modernes en tiennent compte en commutant vers des fenêtres courtes (2,5 à 5 ms) sur
les attaques. Cela confine le bruit dans la zone de pré-masquage et évite le
« pré-écho ».

#### 3.5 Conséquence pour le codage

Si le bruit introduit par la compression reste, **dans chaque bande critique et à
chaque instant**, sous le seuil de masquage, il est théoriquement inaudible.
C'est le critère du *Noise-to-Mask Ratio* (Brandenburg, 1987) :

$$
\text{NMR}_k = 10\log_{10}\frac{N_k}{M_k}, \qquad \text{inaudible si } \text{NMR}_k < 0\ \text{dB}
$$

---

### 4. Pourquoi le SNR ne mesure pas l'audibilité

Les mesures montrent un SNR de 22 à 36 dB pour des encodages jugés transparents.
C'est un SNR comparable à celui d'une cassette audio. Ce n'est pas une contradiction :

* le SNR additionne l'erreur **sur tout le spectre**, sans tenir compte du masquage ;
* un codec perceptuel **met en forme** son bruit : il le laisse monter là où la
  musique le cache et le réduit ailleurs. Le SNR global est mauvais, mais le NMR est
  excellent ;
* certains outils (repliement spectral d'Opus/CELT, *spectral band replication*,
  *noise filling*) remplacent volontairement la forme d'onde des aigus par un bruit
  de même énergie spectrale. Le SNR chute, mais l'oreille, insensible à la phase fine
  au-delà de quelques kHz, ne perçoit pas de différence.

Exemple mesuré : le témoin MP3 128 kb/s CBR et l'Opus 128 kb/s ont presque le même SNR
(23,1 dB), mais des NMR différents. À l'inverse, Opus 160 kb/s a un SNR plus faible
(23,8 dB) que MP3 V0 (36,0 dB), alors que les deux sont transparents. **Seule une
mesure perceptuelle permet de conclure.**

---

### 5. Méthode

#### 5.1 Chaîne de traitement

1. **Décodage universel** : ffmpeg convertit l'entrée (tout format) en PCM flottant
   32 bits, sans changer la fréquence ni le nombre de canaux. Contrairement à l'ancien
   script, la **stéréo est conservée**.
2. **Pré-filtre passe-bas optionnel** (profils `equilibre` et `compact`) : filtre RIF
   à **phase linéaire**, conçu par fenêtre de Kaiser (`scipy.signal.kaiserord`) :
   * atténuation **≥ 100 dB** en bande coupée, ondulation négligeable en bande passante
     (vérifiée < 0,01 dB à 1 kHz par les tests) ;
   * bande de transition de 1 kHz, centrée sur la coupure + 500 Hz ;
   * retard de groupe compensé : aucun décalage temporel, aucune distorsion de phase ;
   * intérêt : le codec ne dépense plus de bits pour des fréquences inaudibles, et ces
     bits servent à mieux coder les bandes audibles.
3. **Encodage perceptuel** : Opus (RFC 6716, libopus), MP3 (LAME VBR), AAC (ffmpeg),
   Vorbis, ou FLAC sans perte. Débits choisis d'après les tests d'écoute publics
   (§8).

#### 5.2 Modèle de mesure

Le fichier compressé est décodé, puis **recalé** sur l'original par intercorrélation
pour compenser le retard propre à l'encodeur. Il est ensuite comparé à l'**original non
filtré** : l'effet du passe-bas fait donc partie de l'erreur mesurée.

| Paramètre | Valeur | Justification |
|---|---|---|
| Analyse | TFD, fenêtre de Hann 2048 points (42,7 ms), recouvrement 50 % | modèle FFT de BS.1387 |
| Normalisation | Parseval ; sinus pleine échelle = **96 dB SPL** | hypothèse d'écoute forte, donc **défavorable** |
| Bandes | 1 Bark (25 bandes à 48 kHz) | §3.2 |
| Bruit | `(∣X_ref∣ − ∣X_test∣)²` par raie, sommé par bande | insensible à la phase, comme BS.1387 |
| Étalement | Schroeder (§3.3) | |
| Offset | 3 dB jusqu'à 12 Bark, puis 0,25·z dB | valeurs de BS.1387 |
| Plancher | seuil de Terhardt, minimum sur la bande | |
| Exclusion | raies < 20 Hz et composante continue (retirée par fenêtre) | hors du domaine audible (§5.4) |
| Indicateurs | NMR total (moyenne énergétique) ; % de fenêtres dont une bande dépasse **+1,5 dB** | *Total NMR* et *RelDistFrames* de PEAQ |

Le programme calcule aussi un **NMR « strict »**, borne volontairement pessimiste :
bruit = différence de forme d'onde, offset de Johnston (1988) (14,5 + z dB pour les
sons tonaux). Cet offset sert à *dimensionner* un codeur avec une grande marge, pas à
évaluer l'audibilité. Il est donné à titre informatif.

**Règle de verdict** : « quasi indétectable » si NMR total < −10 dB **et** moins de
1 % de fenêtres perturbées ; « très probablement transparent » si NMR < −6 dB et
moins de 5 % ; au-delà, un test ABX est recommandé.

#### 5.3 Validation du modèle

Un indicateur n'a de valeur que s'il **discrimine**. Le modèle a donc été vérifié de
trois façons :

* **tests unitaires** : signal identique → 0 % de fenêtres perturbées, NMR < −100 dB ;
  bruit blanc à −26 dBFS ajouté → NMR > 0 dB et plus de 90 % de fenêtres perturbées ;
* **témoins positifs** : MP3 64 kb/s CBR et Opus 32 kb/s, connus pour être audibles
  sur de la musique. Le modèle les signale (26 à 47 % de fenêtres perturbées) ;
* **témoin négatif** : FLAC (sans perte), NMR −215 dB (erreur numérique nulle).

#### 5.4 Deux corrections apportées au modèle pendant l'étude

Elles sont décrites ici parce qu'elles éclairent le fonctionnement des codecs :

1. **Une première version, fondée sur la forme d'onde et l'offset de Johnston,
   classait tout comme audible**, y compris MP3 V0. L'analyse par bande montrait
   que l'erreur se concentrait au-dessus de 3 kHz (13 à 23 Bark), là où les codecs
   reconstruisent les aigus sans conserver la phase. Le passage au modèle de BS.1387
   (spectres d'amplitude, offset de 3 dB) a corrigé ce biais.
2. **Opus présentait encore environ 3 à 6 % de fenêtres « perturbées » à tous les débits,
   toutes dans la bande 0.** La cause : le fichier source contient une composante
   continue (DC, environ −57 dBFS) que l'encodeur Opus supprime volontairement par un filtre
   de réjection. Une composante à 0 Hz est physiquement inaudible. Elle est désormais
   exclue de l'analyse, et un test unitaire couvre ce cas.

---

### 6. Résultats

Fichier de test : `wave.wav`, PCM 16 bits, 48 kHz, stéréo, 179 s, 34,38 Mo.
Mesures brutes : [`resultats_wave.json`](resultats_wave.json).

| Encodage | Débit (kb/s) | Taille | Gain | SNR (dB) | LSD (dB) | NMR total (dB) | Fenêtres perturbées | Pire bande (dB) |
|---|---|---|---|---|---|---|---|---|
| **Opus 160k (`transparent`)** | 165,7 | 3,71 Mo | **−89,2 %** | 23,8 | 2,03 | **−17,7** | **0,00 %** | 0,6 |
| **Opus 128k + LP 18 kHz (`equilibre`)** | 132,9 | 2,97 Mo | **−91,3 %** | 23,1 | 3,97 | **−15,5** | **0,30 %** | 9,1 |
| **Opus 96k + LP 16 kHz (`compact`)** | 99,4 | 2,22 Mo | **−93,5 %** | 21,9 | 4,89 | **−12,7** | **0,58 %** | 12,5 |
| MP3 LAME V0 | 226,1 | 5,06 Mo | −85,3 % | 36,0 | 1,16 | −22,5 | 0,00 % | −0,1 |
| AAC 256k | 263,1 | 5,89 Mo | −82,9 % | 34,3 | 1,67 | −19,1 | 0,26 % | 14,9 |
| Vorbis q7 | 171,6 | 3,84 Mo | −88,8 % | 31,6 | 1,79 | −18,7 | 0,02 % | 12,0 |
| FLAC (sans perte) | 572,2 | 12,81 Mo | −62,7 % | ∞ | 0,00 | −215,6 | 0,00 % | — |
| *Témoin MP3 128k CBR* | 128,0 | 2,87 Mo | −91,7 % | 23,1 | 3,57 | −13,5 | 0,10 % | 10,3 |
| *Témoin MP3 64k CBR* | 64,0 | 1,43 Mo | −95,8 % | 19,8 | 12,29 | **−6,8** | **47,2 %** | 13,0 |
| *Témoin Opus 32k* | 34,1 | 0,76 Mo | −97,8 % | 16,6 | 7,38 | **−6,5** | **26,2 %** | 23,8 |
| *Ancien script (filtered.wav)* | 768,0 | 17,19 Mo | −50,0 % | 8,4 | 3,53 | **−7,1** | **9,9 %** | 18,3 |

![NMR total par encodage](figures/nmr_total.png)

![NMR moyen par bande critique](figures/nmr_bandes.png)

#### Lecture des résultats

* **Les trois profils Opus se placent tous dans la zone « quasi indétectable »**,
  avec une marge de 12,7 à 17,7 dB sous le masque en moyenne. Pour fixer les idées,
  10 dB correspondent à un facteur 10 en énergie.
* **Les fenêtres où une bande dépasse le masque sont rares (≤ 0,6 %) et isolées.**
  La « pire bande » ponctuelle (9 à 15 dB pour certains codecs) concerne une bande et une
  fenêtre précises : c'est là qu'un auditeur entraîné pourrait chercher un artefact
  dans un test ABX.
* **Le NMR par bande** (2e figure) montre que les codecs transparents gardent toutes les
  bandes sous −13 dB en moyenne. Le témoin 64 kb/s remonte jusqu'à −1 dB dans les aigus
  (17 à 23 Bark, au-dessus d'environ 4 kHz). C'est là que se situent les artefacts typiques d'un
  MP3 bas débit (« gargouillis », aigus métalliques).
* **Effet du passe-bas** : l'énergie retirée représente **−82 dB** (coupure 18 kHz)
  et **−46 dB** (coupure 16 kHz) par rapport à l'énergie totale. Le niveau moyen du
  morceau est d'environ 83 dB SPL dans l'hypothèse de calibrage retenue. Le contenu
  supprimé au-dessus de 16 kHz est donc d'environ 37 dB SPL, alors que le seuil d'audition
  à 16 kHz est de 65 dB SPL : **marge d'environ 28 dB**. Au-dessus de 18 kHz, le contenu
  est à environ 1 dB SPL pour un seuil supérieur à 100 dB SPL.
* **Hiérarchie conforme à la littérature** : MP3 V0 < AAC 256k ≈ Vorbis q7 ≈ Opus 160k
  < Opus 128k < MP3 128k CBR < Opus 96k ≪ MP3 64k ≈ Opus 32k. Le classement des
  témoins par le modèle concorde avec les résultats des tests d'écoute publics (§8).

#### Pourquoi la réduction est quasi indétectable : synthèse

| Information retirée | Pourquoi l'oreille ne la perçoit pas | Preuve dans ce rapport |
|---|---|---|
| Fréquences > 16/18 kHz | niveau 28 à 100 dB sous le seuil absolu d'audition | §3.1, calcul ci-dessus |
| Précision des échantillons (bruit de quantification) | bruit maintenu sous le seuil de masquage, bande par bande | NMR −12,7 à −22,5 dB |
| Phase fine des aigus | l'oreille n'exploite pas la phase fine au-delà d'environ 1,5 à 4 kHz | SNR faible mais NMR excellent (§4) |
| Redondance statistique | aucune perte : codage entropique | FLAC = identique au bit près |
| Composante continue (Opus) | 0 Hz n'est pas un son | §5.4 |

---

### 7. Validation subjective : protocole ABX

Le seul moyen d'établir l'indétectabilité *pour un auditeur et un matériel donnés*
est un test en double aveugle. Protocole recommandé, inspiré de l'ITU-R BS.1116-3 :

1. Convertir l'original et la version compressée dans le même format PCM, aux mêmes
   fréquence et niveau. Le programme conserve le niveau, aucun ajustement n'est
   nécessaire.
2. Utiliser un comparateur ABX : foobar2000 + composant *ABX Comparator*,
   ou `lacinato ABX`, multiplateforme. À chaque essai, X est tiré au hasard entre A et B.
3. Faire **au moins 16 essais**, sur des passages critiques : attaques nettes
   (castagnettes, clavecin), voix seule, applaudissements, silence avec réverbération.
4. Analyser par la loi binomiale. Avec 16 essais, **12 bonnes réponses ou plus** donnent
   p < 0,05 : la différence est détectée. Au-dessous, on ne peut pas rejeter
   l'hypothèse d'indétectabilité.
5. Pour une étude formelle à plusieurs niveaux de qualité, utiliser le protocole MUSHRA
   (ITU-R BS.1534) avec ancres basse qualité.

---

### 8. Limites et validité

* **Modèle simplifié.** Le modèle ne reprend pas tout PEAQ : pas de filtre oreille
  externe/moyenne, pas d'étalement temporel de l'excitation, pas de réseau de neurones
  final pour produire une note ODG. Ses verdicts sont des **indicateurs**, calibrés par
  les témoins, pas des notes normalisées. Pour une note normalisée, utiliser un
  outil PEAQ ou ViSQOL Audio v3.
* **Un seul extrait de test.** Les conclusions chiffrées concernent `wave.wav`.
  Certains contenus sont plus exigeants (« killer samples » : clavecin, castagnettes,
  sons très tonaux comme le diapason ou le glockenspiel). Il faut relancer la mesure sur
  ses propres fichiers. C'est précisément le rôle du rapport automatique.
* **Hypothèse de niveau.** Le calibrage « pleine échelle = 96 dB SPL » correspond à
  une écoute forte, ce qui est défavorable : à plus faible volume, le seuil absolu masque
  davantage.
* **Auditeurs.** Les seuils utilisés sont des moyennes. Les jeunes auditeurs peuvent
  percevoir jusqu'à environ 18 à 20 kHz, d'où le profil `transparent` sans passe-bas.
* **Débits.** Les débits retenus correspondent à ceux que les tests d'écoute publics
  (communauté Hydrogenaudio, tests multi-format, documentation Opus/Xiph et LAME)
  désignent comme transparents ou quasi transparents pour la grande majorité des
  auditeurs et des contenus. Il ne s'agit pas d'une garantie universelle.

---

### 9. Extension 1 : débit automatique par fichier

#### 9.1 Principe

Les encodeurs du marché appliquent un réglage choisi à l'avance (par exemple
« 160 kb/s » ou « V0 »), le même pour un quatuor à cordes et pour du rock saturé.
Ce réglage doit couvrir le pire cas, donc il est surdimensionné pour la plupart des
morceaux. Le principe est connu en vidéo (*per-title encoding*, guidé par VMAF), mais
les outils audio grand public le proposent rarement.

`audiocomp -p auto` encode le morceau à plusieurs réglages de l'échelle du format.
Il mesure chaque essai avec le modèle du §5.2, par rapport à l'**original** (avant tout
pré-traitement), et retient par dichotomie le plus économe qui satisfait :

$$
\text{NMR}_\text{total} \le -10\ \text{dB} \quad\text{et}\quad \text{trames perturbées} \le 1\ \%
$$

La qualité croît de façon monotone avec le débit, ce qui justifie la dichotomie :
environ 5 encodages suffisent pour 29 réglages Opus.

#### 9.2 Résultats (`wave.wav`, 179 s)

| Encodage | Réglage retenu | Taille | vs profil fixe | NMR total | Trames perturbées |
|---|---|---|---|---|---|
| Opus `transparent` (fixe) | 160k | 3,71 Mo | — | −17,7 dB | 0,00 % |
| **Opus `auto`** | **72k** | **1,66 Mo** | **−55 %** | −11,1 dB | 0,97 % |
| MP3 V0 (fixe) | V0 | 5,06 Mo | — | −22,5 dB | 0,00 % |
| **MP3 `auto`** | **V5** | **2,59 Mo** | **−49 %** | −12,4 dB | 0,32 % |
| AAC 256k (fixe) | 256k | 5,89 Mo | — | −19,1 dB | 0,26 % |
| AAC `auto` | 208k | 4,88 Mo | −17 % | −16,5 dB | 0,93 % |

L'encodeur AAC natif de ffmpeg demande un débit élevé. C'est une limite connue de cet
encodeur, pas du format.

#### 9.3 Précautions

* Le profil `auto` place **volontairement** le fichier près de la limite fixée.
  Les marges de 12 à 22 dB des profils fixes deviennent environ 11 dB : la conclusion
  dépend donc beaucoup plus de la justesse du modèle.
* **72 kb/s en Opus est inférieur aux débits généralement cités comme transparents
  pour la musique (96 à 128 kb/s).** Le modèle simplifié (§8) est peut-être optimiste
  pour ce contenu. Un test ABX sur le résultat `auto` est donc **indispensable** avant
  de conclure à l'indétectabilité. Pour plus de prudence, utiliser `--cible -15`, ou
  un profil fixe.
* Le temps de calcul est environ 5 fois celui d'un encodage simple.

---

### 10. Extension 2 : fusion et lissage des fréquences

#### 10.1 Principe

C'était l'intention de l'ancien script : moyenner, c'est-à-dire « lisser », les
fréquences pour réduire l'information. La version 3.1 l'applique **dans le domaine
fréquentiel** et **sous contrôle du masque**, sans couper aveuglément au-dessus de 900 Hz.

Le signal est découpé par TFCT (fenêtre racine de Hann de 2048 points, recouvrement
50 %, reconstruction parfaite vérifiée par test). Pour chaque trame *t* et chaque
bande *b*, un budget d'erreur inaudible est calculé :

$$
\text{budget}_{t,b} = \min(M_{t-1,b},\ M_{t,b},\ M_{t+1,b}) \cdot 10^{-\text{marge}/10}
$$

Ce budget est partagé entre les opérations activées :

| Opération | Ce qu'elle fait | Erreur introduite |
|---|---|---|
| **Lissage** (≥ 18 Bark, environ 4,4 kHz) | les amplitudes de la bande sont remplacées par leur moyenne quadratique, phases conservées : la bande devient une enveloppe lisse | `(∣X_k∣ − RMS_b)²`, appliquée seulement si la somme tient dans le budget |
| **Fusion** | les raies les plus faibles de la bande sont mises à zéro tant que leur énergie cumulée tient dans le budget | énergie des raies supprimées |
| **Réduction de bits** | par bloc de 4096 échantillons, k bits de poids faible sont mis à zéro, avec le plus grand k dont le bruit d'arrondi (Δ²/12, blanc) reste sous le masque **de toutes les bandes** (principe de lossyWAV, Robinson 2007) | bruit blanc de pas Δ = 2^k |

**Correction en cours d'étude.** La première version calculait le budget trame par
trame. Après resynthèse, l'erreur d'une trame **déborde sur ses voisines** : une raie
supprimée produit un signal d'erreur qui couvre toute la fenêtre de 43 ms. Le NMR mesuré
restait bloqué vers −7 dB, quelle que soit la marge, surtout entre 6 et 12 kHz
(bandes 20 à 22, riches en transitoires). Prendre le masque minimal des trames
voisines, une forme conservatrice de masquage temporel, a rétabli la cohérence :
NMR mesuré −12,9 dB pour une marge de 6 dB.

#### 10.2 Résultats

Fichier complet, marge 6 dB sauf mention contraire :

| Traitement | Sortie | Taille | vs sans traitement | NMR total | Trames perturbées |
|---|---|---|---|---|---|
| aucun | FLAC | 12,81 Mo | — | — (sans perte) | 0 % |
| **réduction de bits** (marge 3 dB) | FLAC | **8,63 Mo** | **−33 %** | −22,5 dB | 0,00 % |
| réduction de bits | FLAC | 9,24 Mo | −28 % | −25,3 dB | 0,00 % |
| fusion + réduction de bits | FLAC | 9,07 Mo | −29 % | −13,0 dB | 0,03 % |
| aucun, débit auto | Opus | 1,66 Mo (72k) | — | −11,1 dB | 0,97 % |
| lissage, débit auto | Opus | 1,67 Mo (72k) | ±0 % | −11,1 dB | 0,64 % |
| lissage (marge 10 dB), débit auto | Opus | 1,66 Mo (72k) | ±0 % | −11,2 dB | 0,66 % |
| fusion, débit auto | Opus | 2,04 Mo (80k) | **+23 %** | −10,5 dB | 0,72 % |
| fusion + lissage, débit auto | Opus | 2,00 Mo (80k) | +20 % | −11,3 dB | 0,91 % |

Sur l'extrait de 30 s (60 à 90 s), les opérations isolées en FLAC donnent : fusion −3 %,
**lissage +10 à +14 %**. Avec Opus, le lissage abaissait le débit retenu de 80 à 72k
(−9 %), mais **ce gain ne s'est pas confirmé sur le fichier complet**.

#### 10.3 Interprétation

* **La réduction de bits fonctionne** : FLAC détecte les bits de poids faible
  constamment nuls (*wasted bits*) et ne les code plus. C'est un gain direct, garanti
  par construction sous le masque. C'est la meilleure option quand on veut un fichier
  « presque sans perte », éditable et sans artefact de codec.
* **Le lissage ne réduit pas la taille.**
  * Pour FLAC, aplatir les amplitudes d'une bande rend le spectre plus proche d'un
    bruit. Or FLAC repose sur une **prédiction linéaire**, qui gagne d'autant plus que
    le spectre est contrasté. Un spectre lissé est moins prévisible, et le fichier grossit.
  * Pour Opus, le codec **fait déjà ce lissage** : CELT code l'énergie de chaque
    bande, puis une forme normalisée quantifiée par PVQ, et remplit les bandes
    sous-dotées par repliement spectral ou bruit. Lisser en amont ne lui retire pas
    d'information qu'il aurait codée. Seul effet observé : un peu moins de trames
    perturbées à débit égal.
* **La fusion dégrade le résultat avec Opus.** Les trous creusés dans le spectre
  sont des **discontinuités** que le codec doit reproduire ou combler : il lui faut
  plus de débit pour la même qualité. Pour FLAC, le gain est marginal.

**Conclusion de l'extension 2.** Fusionner et lisser les fréquences est exactement ce
que font les codecs perceptuels modernes. Réalisé en pré-traitement, sur un signal
PCM que le codec va de toute façon ré-analyser, cela n'apporte pas de gain
mesurable. Le traitement réellement utile est la réduction adaptative de la précision
avant un codage sans perte. Les options `--lissage` et `--fusion` restent
disponibles à titre expérimental, mesurées à chaque usage.

---

### 11. Conclusion générale

| Objectif | Meilleure méthode mesurée | Taille (sur 34,4 Mo) | Marge sous le masque |
|---|---|---|---|
| Qualité garantie avec grande marge | Opus 160k / MP3 V0 (profil fixe) | 3,7 / 5,1 Mo | 18 à 22 dB |
| Taille minimale, qualité prédite inaudible | Opus `auto` | 1,7 Mo | 11 dB (ABX requis) |
| Presque sans perte, éditable | FLAC + réduction de bits | 8,6 Mo | 22,5 dB |
| Sans perte | FLAC | 12,8 Mo | ∞ |

Ce qui rend l'outil plus intéressant qu'un convertisseur classique, ce n'est pas un
nouveau traitement du signal : Opus et AAC sont le fruit de décennies de recherche. C'est
la **mesure systématique** de la qualité perçue, et son usage pour **décider** du
réglage fichier par fichier.

---

### 12. Références

1. E. Zwicker, H. Fastl, *Psychoacoustics: Facts and Models*, Springer (3e éd., 2007).
2. E. Terhardt, « Calculating virtual pitch », *Hearing Research*, 1, 1979, p. 155-182.
3. E. Zwicker, E. Terhardt, « Analytical expressions for critical-band rate and critical bandwidth as a function of frequency », *J. Acoust. Soc. Am.*, 68(5), 1980.
4. M. R. Schroeder, B. S. Atal, J. L. Hall, « Optimizing digital speech coders by exploiting masking properties of the human ear », *J. Acoust. Soc. Am.*, 66(6), 1979.
5. J. D. Johnston, « Transform coding of audio signals using perceptual noise criteria », *IEEE J. Sel. Areas Commun.*, 6(2), 1988.
6. K. Brandenburg, « Evaluation of quality for audio encoding at low bit rates », 82e convention AES, 1987 (critère NMR).
7. T. Painter, A. Spanias, « Perceptual coding of digital audio », *Proc. IEEE*, 88(4), 2000.
8. ITU-R BS.1387-1, *Method for objective measurements of perceived audio quality (PEAQ)*.
9. ITU-R BS.1116-3, *Methods for the subjective assessment of small impairments in audio systems*.
10. ITU-R BS.1534-3, *Method for the subjective assessment of intermediate quality level of audio systems (MUSHRA)*.
11. ISO 7029, *Acoustics — Statistical distribution of hearing thresholds related to age*.
12. J.-M. Valin, K. Vos, T. Terriberry, *RFC 6716 — Definition of the Opus Audio Codec*, IETF, 2012.
13. J. F. Kaiser, « Nonrecursive digital filter design using the I0-sinh window function », *Proc. IEEE ISCAS*, 1974 ; A. V. Oppenheim, R. W. Schafer, *Discrete-Time Signal Processing*, Pearson.
14. D. Robinson, *lossyWAV* (2007) : réduction adaptative de la précision sous le
    seuil de bruit, pour codage sans perte en aval (Hydrogenaudio wiki).
15. J.-M. Valin, G. Maxwell, T. Terriberry, K. Vos, « High-quality, low-delay music coding in the Opus codec », 135e convention AES, 2013 (énergie par bande, PVQ, repliement spectral).
