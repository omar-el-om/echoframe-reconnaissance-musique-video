# Architecture

## Vue d'ensemble

```mermaid
flowchart LR
    M[Application mobile<br>React Native] -->|extrait| A[API<br>FastAPI]
    W[Page web<br>HTML, JS] -->|extrait| A
    A -->|fichier| V[(Volume partagé)]
    A -->|tâche| R[(Redis)]
    R -->|BLMOVE| K[Worker<br>Python, C++]
    V --> K
    K -->|empreintes audio| P[(PostgreSQL)]
    K -->|images proches| F[Index FAISS<br>en mémoire]
    P -.->|chargement| F
    K -->|résultat| R
```

L'API ne calcule rien : elle enregistre l'extrait, crée une tâche et répond en
quelques millisecondes. Le worker décode et cherche. On peut donc ajouter des
workers sans toucher à l'API.

## Parcours d'une recherche

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant R as Redis
    participant K as Worker
    C->>A: POST /v1/identify (extrait)
    A->>R: tâche en file
    A-->>C: 202, job_id
    K->>R: BLMOVE vers sa liste « en cours »
    K->>K: FFmpeg, empreintes, recherche, fusion
    K->>R: résultat
    C->>A: GET /v1/jobs/{id}
    A-->>C: musique et vidéo trouvées
```

## Reconnaissance audio

1. FFmpeg convertit le son en mono, 11 025 Hz. Les fréquences utiles restent, le
   volume de calcul est divisé par huit par rapport à un fichier stéréo à 44 100 Hz.
2. Le spectrogramme donne l'énergie de chaque fréquence à chaque instant.
3. Seuls les pics locaux sont gardés, avec un quota par seconde.
4. Chaque pic est associé à six pics suivants. La paire est codée sur 24 bits :
   fréquence 1 (9 bits), fréquence 2 (9 bits), écart de temps (6 bits).
5. PostgreSQL renvoie tous les endroits du catalogue où ces codes existent.
6. **Vote** : pour chaque correspondance, on calcule `instant morceau - instant extrait`.
   Si le morceau est le bon, des dizaines de correspondances donnent la même valeur.

Le principe des paires de pics vient de l'article d'Avery Wang,
*An Industrial-Strength Audio Search Algorithm* (ISMIR, 2003).

## Reconnaissance vidéo

1. L'image passe en niveaux de gris, puis les bandes qui restent unies pendant
   tout l'extrait sont retirées.
2. Une DCT 2D garde les 80 plus basses fréquences : les grandes formes restent,
   la compression et les filtres disparaissent.
3. À l'ajout, six cadrages sont enregistrés : original, 90 %, 80 %, 70 %, vertical 9:16
   et miroir.
4. FAISS trouve les images les plus proches de l'extrait. Elles désignent 20 candidates.
5. L'extrait entier est glissé le long de chaque candidate. On garde l'instant où la
   ressemblance moyenne est la plus forte.

L'étape 5 est nécessaire avec une caméra fixe : des centaines d'images y sont presque
identiques, donc les plus proches ne donnent pas le bon instant.

## Fusion

Chaque moteur donne une confiance entre 0 et 1. Si les deux désignent le même
média, elles se combinent : `1 - (1 - audio) x (1 - vidéo)`. S'ils désignent deux
médias différents, les deux réponses sont gardées : un reel mélange souvent la
vidéo d'une personne et la musique d'une autre.

## Fiabilité

| Panne | Comportement |
|---|---|
| Un worker s'arrête brutalement | Son signal de vie expire après 30 s, un autre worker reprend ses tâches |
| Erreur inattendue | Trois essais, puis la tâche est marquée en échec |
| Fichier illisible | Échec immédiat avec un message clair, sans nouvel essai |
| Le catalogue change | Un numéro de version dans Redis indique aux workers de recharger leur index |
| Arrêt normal | Le worker termine sa tâche avant de s'arrêter |

## Limites connues

- L'index FAISS est entièrement en mémoire, chez chaque worker. Une minute de vidéo
  occupe environ 1 Mo (1 440 vecteurs de 80 nombres, gardés deux fois).
- Un morceau joué plus vite, plus aigu ou en concert n'est pas reconnu : les
  empreintes identifient un enregistrement, pas une composition.
- Un fort zoom hors du centre de l'image n'est pas couvert par les six cadrages.
- Deux tournages différents du même décor, avec la même caméra, sont confondus.
- La limite de requêtes se base sur l'adresse IP vue par l'API. Derrière un proxy,
  il faut lancer Uvicorn avec `--proxy-headers`.
