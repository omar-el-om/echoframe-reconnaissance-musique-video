# Résultats mesurés

Extraits de 6 s. Catalogue : 40 musiques et 16 vidéos, soit 158 798 empreintes audio et 15 360 empreintes vidéo.

| Situation | Trouvé | Bon instant (± 1 s) | Fausses reconnaissances | Temps médian |
|---|---:|---:|---:|---:|
| Musique, extrait propre | 40/40 (100%) | 40/40 | 1/80 | 93 ms |
| Musique, MP3 32 kbit/s | 40/40 (100%) | 40/40 | 0/80 | 90 ms |
| Musique, bruit modéré (10 dB) | 38/40 (95%) | 38/38 | 2/80 | 93 ms |
| Musique, bruit fort (0 dB) | 35/40 (88%) | 35/35 | 0/80 | 94 ms |
| Vidéo muette, extrait propre | 40/40 (100%) | 40/40 | 0/80 | 125 ms |
| Vidéo muette, très compressée (240p) | 40/40 (100%) | 40/40 | 0/80 | 105 ms |
| Vidéo muette, recadrée à 80 % | 40/40 (100%) | 40/40 | 0/80 | 109 ms |
| Vidéo muette, recadrée à 85 % | 40/40 (100%) | 40/40 | 0/80 | 111 ms |
| Vidéo muette, recadrée à 75 % hors du centre | 0/40 (0%) | 0/1 | 0/80 | 109 ms |
| Vidéo muette, format reel 9:16 | 40/40 (100%) | 40/40 | 0/80 | 97 ms |
| Vidéo muette, filtre de couleur | 40/40 (100%) | 40/40 | 0/80 | 120 ms |
| Vidéo muette, bandes noires | 40/40 (100%) | 40/40 | 0/80 | 143 ms |

Mesure faite par `scripts/evaluate.py` sur le catalogue indiqué. Un autre catalogue donnera
d'autres résultats.
