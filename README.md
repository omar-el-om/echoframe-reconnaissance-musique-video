# EchoFrame

[![CI](https://github.com/omar-el-om/echoframe-reconnaissance-musique-video/actions/workflows/ci.yml/badge.svg)](https://github.com/omar-el-om/echoframe-reconnaissance-musique-video/actions/workflows/ci.yml)

Reconnaît une musique **et** une vidéo à partir de quelques secondes d'extrait, même
bruité, compressé ou recadré en format reel.

![Page web : la musique et la vidéo d'un reel sont reconnues](docs/images/web.png)

## Ce que fait le projet

- Identifie une musique au micro ou dans un fichier, et donne l'instant exact du passage.
- Identifie une vidéo recadrée, compressée, filtrée, en miroir ou entourée de bandes noires.
- Sépare la musique et la vidéo quand un reel mélange les deux.
- Fonctionne depuis une page web et une application mobile.

## Résultats

Extraits de 6 secondes, catalogue de démonstration de 56 médias. Les fausses
reconnaissances incluent 40 extraits de médias absents du catalogue par ligne.

| Situation | Trouvé | Fausses reconnaissances | Temps médian |
|---|---:|---:|---:|
| Musique, extrait propre | 40/40 (100%) | 1/80 | 94 ms |
| Musique, MP3 32 kbit/s | 40/40 (100%) | 0/80 | 96 ms |
| Musique, bruit modéré (10 dB) | 38/40 (95%) | 2/80 | 98 ms |
| Musique, bruit fort (0 dB) | 35/40 (88%) | 0/80 | 97 ms |
| Vidéo muette, extrait propre | 40/40 (100%) | 0/80 | 129 ms |
| Vidéo muette, très compressée (240p) | 40/40 (100%) | 0/80 | 106 ms |
| Vidéo muette, recadrée à 80 % | 40/40 (100%) | 0/80 | 111 ms |
| Vidéo muette, format reel 9:16 | 40/40 (100%) | 0/80 | 102 ms |
| Vidéo muette, filtre de couleur | 40/40 (100%) | 0/80 | 125 ms |
| Vidéo muette, bandes noires | 40/40 (100%) | 0/80 | 148 ms |

Contrôle supplémentaire : 3 fausses reconnaissances sur 150 musiques inconnues (2 %).
Ces chiffres valent pour des médias générés par calcul, pas pour de vraies chansons.

Le détail et la méthode sont dans [docs/resultats.md](docs/resultats.md).

## Démarrage

Il faut [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
cp .env.example .env            # puis change les deux valeurs
docker compose up --build -d    # lance l'application
docker compose run --rm demo    # crée le catalogue de démonstration
```

Ouvre <http://localhost:8000>. Pour essayer, choisis un fichier de `data/demo/catalog`,
ou mets-en un en lecture sur ton téléphone et clique sur **Écouter**.

### Application mobile

Il faut [Node.js 22](https://nodejs.org) et l'application Expo Go sur le téléphone. Le
téléphone et l'ordinateur doivent être sur le même Wi-Fi.

```bash
cd mobile
cp .env.example .env    # mets l'adresse IP de ton ordinateur
npm install
npm start               # scanne le QR code avec le téléphone
```

<img src="docs/images/mobile.png" width="260" alt="Application mobile avec un résultat">

## Technologies

| Partie | Outils |
|---|---|
| Moteur | Python, NumPy, SciPy, C++17, FAISS, OpenCV, FFmpeg |
| Serveur | FastAPI, PostgreSQL 16, Redis 7 |
| Mobile | React Native (Expo), TypeScript |
| Web | HTML, CSS, JavaScript sans framework |
| Exploitation | Docker, GitHub Actions |

## Organisation

```text
backend/
  app/audio/      empreintes audio et vote
  app/video/      empreintes visuelles et index FAISS
  app/fusion.py   score de confiance commun
  app/engine.py   assemblage : fichier -> réponse
  app/jobs.py     file de tâches fiable sur Redis
  app/main.py     API HTTP
  app/worker.py   exécution des tâches
  app/static/     page web
  native/         vote par décalage en C++
  migrations/     schéma PostgreSQL
  tests/          62 tests
mobile/           application React Native
scripts/          catalogue de démo, ajout de médias, mesures
docs/             architecture, API, choix techniques, résultats
```

## Développement

Il faut Python 3.11 ou plus, FFmpeg, g++, PostgreSQL et Redis.

```bash
pip install -e "backend[dev]"
make native     # compile la partie C++
make test       # tests unitaires et tests avec les vraies bases
make lint
make evaluate   # mesure la précision
```

Les tests utilisent la base `echoframe_test` et la base Redis n° 15. L'adresse se change
avec `EF_TEST_DATABASE_URL` et `EF_TEST_REDIS_URL`.

## Documentation

- [Architecture](docs/architecture.md)
- [Choix techniques](docs/choix-techniques.md)
- [API](docs/api.md)
- [Résultats mesurés](docs/resultats.md)

## Droits d'auteur

Le catalogue de démonstration est généré par calcul. N'ajoute que des musiques et des
vidéos que tu as le droit d'utiliser. Le projet ne télécharge rien depuis les réseaux
sociaux : l'utilisateur fournit lui-même son extrait.

## Licence

[MIT](LICENSE)
