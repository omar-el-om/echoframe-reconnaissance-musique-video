"""Recherche des images les plus proches avec FAISS, puis alignement temporel."""

from collections import Counter
from dataclasses import dataclass

import faiss
import numpy as np

from app.video.fingerprint import DIM, INDEX_FPS, QUERY_FPS

_NEIGHBOURS = 20
_MIN_SIMILARITY = 0.86
_STEP = int(INDEX_FPS / QUERY_FPS)
# Au-delà, une recherche exacte devient trop lente : on passe à HNSW.
_EXACT_LIMIT = 200_000


@dataclass(frozen=True)
class VideoHit:
    media_id: int
    offset_s: float
    coverage: float  # part des images de l'extrait retrouvées au bon endroit
    similarity: float  # ressemblance moyenne de ces images
    variant: int
    frames: int


class VideoIndex:
    def __init__(
        self, media: np.ndarray, times: np.ndarray, variants: np.ndarray, vectors: np.ndarray
    ) -> None:
        self._media, self._times, self._variants = media, times, variants
        if len(vectors) > _EXACT_LIMIT:
            self._index = faiss.IndexHNSWFlat(DIM, 32, faiss.METRIC_INNER_PRODUCT)
            self._index.hnsw.efSearch = 128
        else:
            self._index = faiss.IndexFlatIP(DIM)
        if len(vectors):
            self._index.add(np.ascontiguousarray(vectors, np.float32))

    def __len__(self) -> int:
        return self._index.ntotal

    def search(self, times: np.ndarray, vectors: np.ndarray, limit: int = 3) -> list[VideoHit]:
        if len(self) == 0 or len(vectors) == 0:
            return []
        sims, ids = self._index.search(vectors, min(_NEIGHBOURS, len(self)))

        # Pour chaque (média, variante, décalage) : la meilleure ressemblance par image.
        groups: dict[tuple[int, int, int], dict[int, float]] = {}
        exact: Counter[tuple[int, int, int]] = Counter()
        for q, (row_sims, row_ids) in enumerate(zip(sims, ids, strict=True)):
            for sim, i in zip(row_sims, row_ids, strict=True):
                if i < 0 or sim < _MIN_SIMILARITY:
                    continue
                shift = int(self._times[i]) - int(times[q]) * _STEP
                # Tolérance d'un pas : l'extrait commence rarement pile sur une image indexée.
                media_id, variant = int(self._media[i]), int(self._variants[i])
                exact[media_id, variant, shift] += 1
                for s in (shift - 1, shift, shift + 1):
                    group = groups.setdefault((media_id, variant, s), {})
                    group[q] = max(group.get(q, 0.0), float(sim))

        # À couverture égale, l'alignement exact l'emporte sur l'alignement toléré.
        best: dict[int, tuple[tuple[float, int, float], VideoHit]] = {}
        for (media_id, variant, shift), frames in groups.items():
            hit = VideoHit(
                media_id=media_id,
                offset_s=max(0.0, shift / INDEX_FPS),
                coverage=len(frames) / len(times),
                similarity=sum(frames.values()) / len(frames),
                variant=variant,
                frames=len(frames),
            )
            rank = (hit.coverage, exact[media_id, variant, shift], hit.similarity)
            if media_id not in best or rank > best[media_id][0]:
                best[media_id] = (rank, hit)
        return [hit for _, hit in sorted(best.values(), key=lambda b: b[0], reverse=True)][:limit]
