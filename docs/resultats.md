# Résultats mesurés

Extraits de 6 secondes, pris au hasard puis abîmés. Chaque ligne compte 40 extraits de médias
du catalogue et 40 extraits de médias absents du catalogue.

## Vrais médias

Catalogue de 35 musiques et 12 vidéos. 12 autres musiques et 4 autres vidéos servent de médias
inconnus.

| Situation | Trouvé | Bon instant (± 1 s) | Fausses reconnaissances | Temps médian |
|---|---:|---:|---:|---:|
| Musique, extrait propre | 40/40 (100%) | 40/40 | 0/80 | 100 ms |
| Musique, MP3 32 kbit/s | 40/40 (100%) | 38/40 | 0/80 | 90 ms |
| Musique, bruit modéré (10 dB) | 39/40 (98%) | 39/39 | 0/80 | 92 ms |
| Musique, bruit fort (0 dB) | 32/40 (80%) | 32/32 | 0/80 | 93 ms |
| Vidéo muette, extrait propre | 40/40 (100%) | 40/40 | 0/80 | 141 ms |
| Vidéo muette, très compressée (240p) | 39/40 (98%) | 38/39 | 0/80 | 104 ms |
| Vidéo muette, recadrée à 80 % | 36/40 (90%) | 35/36 | 0/80 | 181 ms |
| Vidéo muette, recadrée à 85 % | 39/40 (98%) | 36/39 | 0/80 | 115 ms |
| Vidéo muette, recadrée à 75 % hors du centre | 0/40 (0%) | 0/1 | 0/80 | 175 ms |
| Vidéo muette, format reel 9:16 | 36/40 (90%) | 36/36 | 0/80 | 139 ms |
| Vidéo muette, filtre de couleur | 40/40 (100%) | 40/40 | 0/80 | 246 ms |
| Vidéo muette, bandes noires | 38/40 (95%) | 36/38 | 0/80 | 150 ms |

Sources, toutes sous licence libre et non incluses dans le dépôt :

- musiques des jeux *Battle for Wesnoth* et *Advanced Strategic Command* (GPL) ;
- extraits de [librosa/data](https://github.com/librosa/data) (Creative Commons) ;
- vidéos de [intel-iot-devkit/sample-videos](https://github.com/intel-iot-devkit/sample-videos)
  (CC-BY 4.0).

### Le cas des tournages jumeaux

Une cinquième vidéo inconnue montre le même couloir, la même caméra et les mêmes personnes
qu'une vidéo du catalogue. Le moteur les confond. Avec elle, les fausses reconnaissances
passent de 0 à :

| Situation | Avec la vidéo jumelle | Sans |
|---|---:|---:|
| Vidéo muette, extrait propre | 11/80 | 0/80 |
| Vidéo muette, très compressée (240p) | 12/80 | 0/80 |
| Vidéo muette, recadrée à 80 % | 6/80 | 0/80 |
| Vidéo muette, recadrée à 85 % | 4/80 | 0/80 |
| Vidéo muette, recadrée à 75 % hors du centre | 0/80 | 0/80 |
| Vidéo muette, format reel 9:16 | 5/80 | 0/80 |
| Vidéo muette, filtre de couleur | 7/80 | 0/80 |
| Vidéo muette, bandes noires | 9/80 | 0/80 |

C'est une vraie limite : l'empreinte décrit les grandes formes de l'image, pas les détails.

### Ce qu'il faut retenir

- Une vidéo recadrée **hors du centre** n'est presque jamais reconnue : aucun cadrage indexé
  ne lui ressemble.
- Avec autant de bruit que de musique (0 dB), un extrait sur cinq n'est pas reconnu.
- Le seuil de décision vidéo a été réglé sur ces mêmes vidéos, avec d'autres extraits. Sur un
  autre catalogue, les résultats seront sans doute un peu moins bons.

## Catalogue de démonstration

Les médias générés par calcul sont plus faciles à distinguer : voir
[resultats-demo.md](resultats-demo.md). `make evaluate` refait cette mesure.
