# Choix techniques

Chaque choix est présenté avec l'alternative écartée.

## Une file sur Redis écrite à la main plutôt que Celery

Le besoin tient en une centaine de lignes : une file, des essais et la reprise après
panne. Le code reste lisible en entier. Avec des tâches planifiées, des priorités ou
plusieurs files, Celery deviendrait le meilleur choix.

## Les empreintes audio dans PostgreSQL

Une table et un index couvrant suffisent : la recherche ne lit que l'index. Une base
clé-valeur serait plus rapide sur un très gros catalogue, mais il faudrait gérer
soi-même les transactions et la suppression des empreintes d'un média.

## FAISS pour la vidéo, pas pour l'audio

Une empreinte audio est un code exact : une égalité suffit. Une image compressée n'est
jamais identique à l'originale : il faut chercher la plus proche.

Jusqu'à 200 000 images, la recherche est exacte. Au-delà, l'index passe à HNSW, qui
accepte une petite perte de précision pour rester rapide.

## Une DCT plutôt qu'un réseau de neurones

Un modèle comme CLIP reconnaît le sujet d'une image, alors qu'il faut reconnaître
l'image elle-même. La DCT est explicable, rapide sans carte graphique et ne demande
aucun entraînement. Elle est plus faible face aux recadrages, ce que compensent les
cinq cadrages indexés.

## C++ pour le vote uniquement

Le vote est une boucle sur toutes les correspondances, difficile à vectoriser. C'est la
seule partie où le C++ apporte un gain mesuré :

| Correspondances | NumPy | C++ | Gain |
|---:|---:|---:|---:|
| 1 000 | 0.28 ms | 0.13 ms | x2.3 |
| 10 000 | 3.17 ms | 0.73 ms | x4.3 |
| 100 000 | 33.26 ms | 2.48 ms | x13.4 |
| 1 000 000 | 377.82 ms | 30.63 ms | x12.3 |

La version NumPy reste présente. Elle sert si la bibliothèque n'est pas compilée, et les
tests vérifient que les deux donnent exactement le même résultat.

Limite honnête : sur le petit catalogue de démonstration, l'essentiel du temps est pris
par le démarrage de FFmpeg. Le gain du C++ devient visible sur un gros catalogue.

## Interroger le résultat plutôt qu'un WebSocket

Une recherche dure bien moins d'une seconde. Quelques requêtes suffisent et passent
partout, sans gérer de reconnexion.
