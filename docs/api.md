# API

La documentation interactive est disponible sur `http://localhost:8000/docs`.

| Méthode | Adresse | Rôle | Clé |
|---|---|---|---|
| POST | `/v1/identify` | Envoie un extrait, renvoie un `job_id` | non |
| GET | `/v1/jobs/{id}` | État et résultat d'une tâche | non |
| GET | `/v1/catalog` | Liste (`kind`, `q`, `limit`, `offset`) | non |
| POST | `/v1/catalog` | Ajoute un média | oui |
| DELETE | `/v1/catalog/{id}` | Supprime un média et ses empreintes | oui |
| GET | `/v1/stats` | Taille du catalogue | non |
| GET | `/health` | Le processus tourne | non |
| GET | `/ready` | PostgreSQL et Redis répondent | non |

La clé se passe dans l'en-tête `X-API-Key`.

## Exemple

```bash
curl -F file=@extrait.mp4 http://localhost:8000/v1/identify
# {"job_id":"3f226d40..."}

curl http://localhost:8000/v1/jobs/3f226d40...
```

```json
{
  "id": "3f226d40...",
  "type": "identify",
  "status": "done",
  "result": {
    "matched": true,
    "music": { "title": "Étude n° 7 en sol pentatonique", "position_s": 13.0, "confidence": 1.0 },
    "video": { "title": "Séquence abstraite n° 7", "position_s": 13.0, "framing": "vertical 9:16" },
    "timings": { "audio_ms": 109.3, "video_ms": 81.0, "total_ms": 194.5 }
  },
  "error": null
}
```

Certains champs sont retirés de cet exemple pour le raccourcir.

## Erreurs

| Code | Cause |
|---|---|
| 401 | Clé absente ou incorrecte |
| 404 | Tâche expirée (une heure) ou média inconnu |
| 413 | Fichier trop lourd |
| 422 | Champ invalide ou fichier vide |
| 429 | Plus de 30 recherches par minute |

## Ajouter un média

```bash
curl -H "X-API-Key: $EF_ADMIN_API_KEY" -F file=@titre.mp3 -F kind=music \
     -F title="Mon titre" -F author="Mon nom" http://localhost:8000/v1/catalog
```
