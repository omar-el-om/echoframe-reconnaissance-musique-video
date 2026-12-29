"""Recherche d'une vidéo en deux étapes.

1. FAISS trouve les images les plus proches : elles désignent quelques vidéos candidates.
2. L'extrait entier est glissé le long de chaque candidate, et on garde l'instant où la
   ressemblance moyenne est la plus forte.

La deuxième étape est indispensable avec une caméra fixe : des centaines d'images y sont
presque identiques, donc les plus proches voisines ne donnent pas le bon instant.
"""

from collections import defaultdict
from dataclasses import dataclass

import faiss
import numpy as np

from app.video.fingerprint import DIM, INDEX_FPS, QUERY_FPS

_NEIGHBOURS = 50
_CANDIDATES = 20
_STEP = int(INDEX_FPS / QUERY_FPS)
# Au-delà, une recherche exacte devient trop lente : on passe à HNSW.
_EXACT_LIMIT = 200_000


@dataclass(frozen=True)
class VideoHit:
    media_id: int
    offset_s: float
    similarity: float  # ressemblance moyenne de toutes les images de l'extrait
    variant: int
    frames: int  # nombre d'images comparées


class VideoIndex:
    def __init__(
        self, media: np.ndarray, times: np.ndarray, variants: np.ndarray, vectors: np.ndarray
    ) -> None:
        # Les images d'une même vidéo et d'un même cadrage sont rangées à la suite.
        order = np.lexsort((times, variants, media))
        self._times = times[order]
        self._vectors = np.ascontiguousarray(vectors[order], np.float32)
        keys = np.stack([media[order], variants[order]], axis=1)
        self._tracks, starts = np.unique(keys, axis=0, return_index=True)
        self._bounds = np.append(starts, len(keys))

        if len(vectors) > _EXACT_LIMIT:
            self._index = faiss.IndexHNSWFlat(DIM, 32, faiss.METRIC_INNER_PRODUCT)
            self._index.hnsw.efSearch = 128
        else:
            self._index = faiss.IndexFlatIP(DIM)
        if len(vectors):
            self._index.add(self._vectors)

    def __len__(self) -> int:
        return self._index.ntotal

    def search(self, clips: list[tuple[np.ndarray, np.ndarray]], limit: int = 3) -> list[VideoHit]:
        """Cherche l'extrait. `clips` contient ses empreintes, une entrée par cadrage essayé."""
        best: dict[int, VideoHit] = {}
        if len(self) == 0:
            return []
        for times, vectors in clips:
            for track in self._candidates(vectors):
                hit = self._align(track, times, vectors)
                if hit.media_id not in best or hit.similarity > best[hit.media_id].similarity:
                    best[hit.media_id] = hit
        return sorted(best.values(), key=lambda h: -h.similarity)[:limit]

    def _candidates(self, vectors: np.ndarray) -> list[int]:
        """Les suites d'images (vidéo + cadrage) qui ressemblent le plus à l'extrait."""
        sims, ids = self._index.search(vectors, min(_NEIGHBOURS, len(self)))
        scores: dict[int, float] = defaultdict(float)
        for row_sims, row_ids in zip(sims, ids, strict=True):
            valid = row_ids >= 0
            tracks = np.searchsorted(self._bounds, row_ids[valid], side="right") - 1
            # Une seule voix par image de l'extrait : la meilleure de chaque suite.
            seen = set()
            for sim, track in zip(row_sims[valid].tolist(), tracks.tolist(), strict=True):
                if track not in seen:
                    seen.add(track)
                    scores[track] += sim
        return sorted(scores, key=lambda t: -scores[t])[:_CANDIDATES]

    def _align(self, track: int, times: np.ndarray, vectors: np.ndarray) -> VideoHit:
        rows = slice(self._bounds[track], self._bounds[track + 1])
        # Les images unies n'ont pas d'empreinte : leur colonne reste à zéro.
        length = int(self._times[rows][-1]) + 1
        sims = np.zeros((len(times), length), np.float32)
        sims[:, self._times[rows]] = vectors @ self._vectors[rows].T

        shifts = np.arange(-_STEP, length)
        columns = times[:, None] * _STEP + shifts[None, :]
        inside = (columns >= 0) & (columns < length)
        aligned = np.take_along_axis(sims, np.clip(columns, 0, length - 1), axis=1)
        means = np.where(inside, aligned, 0).mean(axis=0)
        top = int(means.argmax())
        media_id, variant = self._tracks[track]
        return VideoHit(
            media_id=int(media_id),
            offset_s=max(0.0, float(shifts[top]) / INDEX_FPS),
            similarity=float(means[top]),
            variant=int(variant),
            frames=len(times),
        )
