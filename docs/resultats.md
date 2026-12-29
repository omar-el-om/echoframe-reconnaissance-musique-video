# Résultats mesurés

Extraits de 6 s. Catalogue : 40 musiques et 16 vidéos, soit 158 798 empreintes audio et 12 800 empreintes vidéo.

| Situation | Trouvé | Bon instant (± 1 s) | Fausses reconnaissances | Temps médian |
|---|---:|---:|---:|---:|
| Musique, extrait propre | 40/40 (100%) | 40/40 | 1/80 | 94 ms |
| Musique, MP3 32 kbit/s | 40/40 (100%) | 40/40 | 0/80 | 96 ms |
| Musique, bruit modéré (10 dB) | 38/40 (95%) | 38/38 | 2/80 | 98 ms |
| Musique, bruit fort (0 dB) | 35/40 (88%) | 35/35 | 0/80 | 97 ms |
| Vidéo muette, extrait propre | 40/40 (100%) | 40/40 | 0/80 | 129 ms |
| Vidéo muette, très compressée (240p) | 40/40 (100%) | 40/40 | 0/80 | 106 ms |
| Vidéo muette, recadrée à 80 % | 40/40 (100%) | 40/40 | 0/80 | 111 ms |
| Vidéo muette, format reel 9:16 | 40/40 (100%) | 40/40 | 0/80 | 102 ms |
| Vidéo muette, filtre de couleur | 40/40 (100%) | 40/40 | 0/80 | 125 ms |
| Vidéo muette, bandes noires | 40/40 (100%) | 40/40 | 0/80 | 148 ms |

Ces chiffres portent sur le catalogue de démonstration, généré par calcul. De vraies musiques et de vraies vidéos donneront d'autres résultats : relance `scripts/evaluate.py` avec les tiennes avant de citer un chiffre.
