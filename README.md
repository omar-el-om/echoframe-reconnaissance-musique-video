# EchoFrame

[![CI](https://github.com/omar-el-om/echoframe-reconnaissance-musique-video/actions/workflows/ci.yml/badge.svg)](https://github.com/omar-el-om/echoframe-reconnaissance-musique-video/actions/workflows/ci.yml)

Reconnaît une musique **et** une vidéo à partir de quelques secondes d'extrait, même
bruité, compressé ou recadré en format reel. Projet personnel.

![Page web : la musique et la vidéo d'un reel sont reconnues](docs/images/web.png)

## Ce que fait le projet

- Identifie une musique au micro ou dans un fichier, et donne l'instant exact du passage.
- Identifie une vidéo recadrée, compressée, filtrée, en miroir ou entourée de bandes noires.
- Sépare la musique et la vidéo quand un reel mélange les deux.
- Fonctionne depuis une page web et une application mobile.

## Résultats

Extraits de 6 secondes de **vraies** musiques et vidéos sous licence libre : 47 médias au
catalogue. Chaque ligne compte 40 extraits du catalogue et 40 extraits de médias inconnus.

| Situation | Trouvé | Fausses reconnaissances | Temps médian |
|---|---:|---:|---:|
| Musique, extrait propre | 40/40 (100%) | 0/80 | 100 ms |
| Musique, MP3 32 kbit/s | 40/40 (100%) | 0/80 | 90 ms |
| Musique, bruit modéré (10 dB) | 39/40 (98%) | 0/80 | 92 ms |
| Musique, bruit fort (0 dB) | 32/40 (80%) | 0/80 | 93 ms |
| Vidéo muette, extrait propre | 40/40 (100%) | 0/80 | 141 ms |
| Vidéo muette, très compressée (240p) | 39/40 (98%) | 0/80 | 104 ms |
| Vidéo muette, recadrée à 80 % | 36/40 (90%) | 0/80 | 181 ms |
| Vidéo muette, recadrée à 85 % | 39/40 (98%) | 0/80 | 115 ms |
| Vidéo muette, recadrée à 75 % hors du centre | 0/40 (0%) | 0/80 | 175 ms |
| Vidéo muette, format reel 9:16 | 36/40 (90%) | 0/80 | 139 ms |
| Vidéo muette, filtre de couleur | 40/40 (100%) | 0/80 | 246 ms |
| Vidéo muette, bandes noires | 38/40 (95%) | 0/80 | 150 ms |

Deux limites mesurées : une vidéo recadrée hors du centre n'est pas reconnue, et deux tournages
différents du même décor, avec la même caméra, sont confondus.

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
  tests/          64 tests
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
