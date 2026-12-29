"""Assemble les briques : fichier -> empreintes -> recherche -> réponse."""

import hashlib
import time
from pathlib import Path
from typing import Any

from psycopg_pool import ConnectionPool

from app import db
from app.audio.fingerprint import SECONDS_PER_FRAME, fingerprint
from app.audio.voting import vote
from app.fusion import MIN_CONFIDENCE, AudioHit, audio_confidence, fuse, video_confidence
from app.media import decode_audio, decode_frames, probe
from app.video.fingerprint import (
    INDEX_FPS,
    QUERY_FPS,
    VARIANT_NAMES,
    fingerprint_for_index,
    fingerprint_for_query,
)
from app.video.index import VideoIndex


class Engine:
    def __init__(self, pool: ConnectionPool, max_query_s: float, max_catalog_s: float) -> None:
        self.pool, self.max_query_s, self.max_catalog_s = pool, max_query_s, max_catalog_s
        self.reload()

    def reload(self) -> None:
        with self.pool.connection() as conn:
            self.video_index = VideoIndex(*db.load_video_vectors(conn))

    def add(
        self, path: Path, *, kind: str, title: str, author: str = "", source_url: str | None = None
    ) -> int:
        info = probe(path)
        if info.duration_s > self.max_catalog_s:
            raise ValueError(f"Durée maximale : {self.max_catalog_s:.0f} secondes.")
        audio = fingerprint(decode_audio(path, self.max_catalog_s)) if info.has_audio else None
        video = []
        if kind == "video":
            if not info.has_video:
                raise ValueError("Ce fichier ne contient pas d'image.")
            video = fingerprint_for_index(decode_frames(path, INDEX_FPS, self.max_catalog_s))
        if not video and not (audio and len(audio)):
            raise ValueError("Impossible de calculer une empreinte : fichier silencieux ou vide.")
        with path.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        with self.pool.connection() as conn:
            return db.insert_media(
                conn,
                kind=kind,
                title=title,
                author=author,
                source_url=source_url,
                duration_s=info.duration_s,
                sha256=digest,
                audio=audio,
                video=video,
            )

    def identify(self, path: Path) -> dict[str, Any]:
        started = time.perf_counter()
        info = probe(path)
        timings: dict[str, float] = {}

        audio: dict[int, tuple[float, float]] = {}
        with self.pool.connection() as conn:
            if info.has_audio:
                audio = self._search_audio(conn, path)
            timings["audio_ms"] = _ms(started)

            step = time.perf_counter()
            video: dict[int, tuple[float, float]] = {}
            variants: dict[int, int] = {}
            if info.has_video and len(self.video_index):
                times, vectors = fingerprint_for_query(
                    decode_frames(path, QUERY_FPS, self.max_query_s)
                )
                for hit in self.video_index.search(times, vectors):
                    video[hit.media_id] = (video_confidence(hit), hit.offset_s)
                    variants[hit.media_id] = hit.variant
            timings["video_ms"] = _ms(step)

            candidates = fuse(audio, video)
            media = db.get_media(conn, [c.media_id for c in candidates])

        result: dict[str, Any] = {"music": None, "video": None}
        for c in candidates:
            m = media.get(c.media_id)
            if m is None or c.confidence < MIN_CONFIDENCE or result[m["kind"]] is not None:
                continue
            result[m["kind"]] = {
                "media_id": m["id"],
                "title": m["title"],
                "author": m["author"],
                "source_url": m["source_url"],
                "duration_s": round(m["duration_s"], 1),
                "position_s": round(c.offset_s, 1),
                "confidence": round(c.confidence, 3),
                "audio_confidence": round(c.audio, 3),
                "video_confidence": round(c.video, 3),
                "framing": VARIANT_NAMES[variants[c.media_id]]
                if c.media_id in variants and c.video >= MIN_CONFIDENCE
                else None,
            }
        timings["total_ms"] = _ms(started)
        result["matched"] = bool(result["music"] or result["video"])
        result["timings"] = timings
        return result

    def _search_audio(self, conn: Any, path: Path) -> dict[int, tuple[float, float]]:
        query = fingerprint(decode_audio(path, self.max_query_s))
        votes = vote(*db.find_matches(conn, query))
        if not votes:
            return {}
        top = sorted(votes.items(), key=lambda kv: -kv[1][0])[:20]
        kinds = {i: m["kind"] for i, m in db.get_media(conn, [i for i, _ in top]).items()}
        out = {}
        for media_id, (count, offset) in top:
            # La marge se mesure entre médias de même type : une vidéo qui utilise
            # une musique du catalogue n'est pas une concurrente de cette musique.
            runner_up = max(
                (v for i, (v, _) in top if i != media_id and kinds.get(i) == kinds.get(media_id)),
                default=0,
            )
            hit = AudioHit(media_id, max(0.0, offset * SECONDS_PER_FRAME), count, runner_up)
            out[media_id] = (audio_confidence(hit, len(query)), hit.offset_s)
        return out


def _ms(since: float) -> float:
    return round((time.perf_counter() - since) * 1000, 1)
