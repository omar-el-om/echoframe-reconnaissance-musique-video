"""Transforme les indices bruts en scores de confiance, puis les combine.

Un extrait de reel contient souvent la vidéo d'un auteur et la musique d'un
autre. On ne force donc pas une seule réponse : on renvoie la meilleure
musique ET la meilleure vidéo.
"""

import math
from dataclasses import dataclass

from app.video.index import VideoHit

MIN_CONFIDENCE = 0.5


@dataclass(frozen=True)
class AudioHit:
    media_id: int
    offset_s: float
    votes: int
    runner_up: int  # votes du deuxième meilleur média


@dataclass(frozen=True)
class Candidate:
    media_id: int
    offset_s: float
    confidence: float
    audio: float
    video: float


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def audio_confidence(hit: AudioHit, query_hashes: int) -> float:
    """Compare les votes au niveau de bruit attendu.

    Deux morceaux sans rapport s'accordent par hasard sur quelques votes, et ce
    nombre augmente avec la longueur de l'extrait : le seuil est donc variable.
    Un vrai résultat se détache aussi nettement du deuxième. Quand l'écart est
    faible, les votes comptent moins.
    """
    if query_hashes == 0:
        return 0.0
    threshold = 10 + 0.02 * query_hashes
    margin = hit.votes / max(1, hit.runner_up)
    evidence = hit.votes * min(1.0, margin / 2.5)
    return _sigmoid((evidence - threshold) / 3)


def video_confidence(hit: VideoHit) -> float:
    if hit.frames < 3:  # une ou deux images ressemblantes ne prouvent rien
        return 0.0
    # Seuil mesuré sur de vraies vidéos : au même instant, deux vidéos différentes
    # dépassent rarement 0,78 de ressemblance moyenne (voir docs/resultats.md).
    return _sigmoid((hit.similarity - 0.82) * 60)


def fuse(
    audio: dict[int, tuple[float, float]], video: dict[int, tuple[float, float]]
) -> list[Candidate]:
    """Combine {media_id: (confiance, instant)} des deux moteurs.

    Les deux indices sont traités comme indépendants : la probabilité de se
    tromper sur les deux est le produit des probabilités d'erreur.
    """
    out = []
    for media_id in audio.keys() | video.keys():
        a, a_offset = audio.get(media_id, (0.0, 0.0))
        v, v_offset = video.get(media_id, (0.0, 0.0))
        out.append(
            Candidate(
                media_id=media_id,
                offset_s=a_offset if a >= v else v_offset,
                confidence=1 - (1 - a) * (1 - v),
                audio=a,
                video=v,
            )
        )
    return sorted(out, key=lambda c: (-c.confidence, c.media_id))
