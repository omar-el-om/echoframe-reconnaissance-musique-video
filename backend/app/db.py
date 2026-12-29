"""Accès à PostgreSQL. SQL écrit à la main : les requêtes critiques restent lisibles."""

import logging
from pathlib import Path
from typing import Any

import numpy as np
from psycopg import Connection
from psycopg.rows import dict_row, tuple_row
from psycopg_pool import ConnectionPool

from app.audio.fingerprint import AudioFingerprint
from app.video.fingerprint import DIM

log = logging.getLogger(__name__)
MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
_MIGRATION_LOCK = 728_401


class DuplicateMedia(Exception):
    def __init__(self, media_id: int) -> None:
        super().__init__(f"Ce fichier existe déjà dans le catalogue (n° {media_id}).")
        self.media_id = media_id


def make_pool(url: str, max_size: int = 8) -> ConnectionPool:
    return ConnectionPool(
        url, min_size=1, max_size=max_size, open=True, kwargs={"row_factory": dict_row}
    )


def migrate(conn: Connection) -> None:
    """Applique les fichiers SQL manquants. Le verrou évite que deux services migrent ensemble."""
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_MIGRATION_LOCK,))
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migration (name TEXT PRIMARY KEY)")
        done = {r["name"] for r in conn.execute("SELECT name FROM schema_migration")}
        for file in sorted(MIGRATIONS.glob("*.sql")):
            if file.name not in done:
                conn.execute(file.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migration VALUES (%s)", (file.name,))
                log.info("Migration appliquée : %s", file.name)


def insert_media(
    conn: Connection,
    *,
    kind: str,
    title: str,
    author: str,
    source_url: str | None,
    duration_s: float,
    sha256: str,
    audio: AudioFingerprint | None,
    video: list[tuple[int, int, np.ndarray]],
) -> int:
    """Enregistre le média et ses empreintes dans une seule transaction."""
    with conn.transaction():
        row = conn.execute(
            """INSERT INTO media (kind, title, author, source_url, duration_s, sha256)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (sha256) DO NOTHING RETURNING id""",
            (kind, title, author, source_url, duration_s, sha256),
        ).fetchone()
        if row is None:
            existing = conn.execute("SELECT id FROM media WHERE sha256 = %s", (sha256,)).fetchone()
            raise DuplicateMedia(existing["id"] if existing else 0)
        media_id = row["id"]
        with conn.cursor() as cur:
            if audio is not None and len(audio):
                # COPY : beaucoup plus rapide qu'un INSERT par empreinte.
                with cur.copy("COPY audio_fingerprint (hash, media_id, t) FROM STDIN") as copy:
                    for h, t in zip(audio.hashes.tolist(), audio.times.tolist(), strict=True):
                        copy.write_row((h, media_id, t))
            if video:
                with cur.copy(
                    "COPY video_fingerprint (media_id, t, variant, vector) "
                    "FROM STDIN (FORMAT BINARY)"
                ) as copy:
                    copy.set_types(["int4", "int4", "int2", "bytea"])
                    for t, variant, vec in video:
                        copy.write_row((media_id, t, variant, vec.astype("<f4").tobytes()))
    return media_id


def find_matches(conn: Connection, fp: AudioFingerprint) -> tuple[np.ndarray, np.ndarray]:
    """Renvoie (media_id, décalage) pour chaque empreinte commune avec le catalogue."""
    empty = np.empty(0, np.int32)
    if len(fp) == 0:
        return empty, empty
    order = np.argsort(fp.hashes, kind="stable")
    hashes, times = fp.hashes[order], fp.times[order]
    with conn.cursor(binary=True, row_factory=tuple_row) as cur:
        rows = cur.execute(
            "SELECT hash, media_id, t FROM audio_fingerprint WHERE hash = ANY(%s)",
            (np.unique(hashes).tolist(),),
        ).fetchall()
    if not rows:
        return empty, empty
    found = np.array(rows, dtype=np.int32)

    # Une même empreinte peut apparaître plusieurs fois dans l'extrait :
    # on croise chaque ligne trouvée avec tous les instants correspondants.
    left = np.searchsorted(hashes, found[:, 0], side="left")
    count = np.searchsorted(hashes, found[:, 0], side="right") - left
    row = np.repeat(np.arange(len(found)), count)
    within = np.arange(len(row)) - np.repeat(np.cumsum(count) - count, count)
    query_t = times[left[row] + within]
    return found[row, 1], found[row, 2] - query_t


def load_video_vectors(conn: Connection) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    with conn.cursor(binary=True, row_factory=tuple_row) as cur:
        rows = cur.execute(
            "SELECT media_id, t, variant, vector FROM video_fingerprint "
            "ORDER BY media_id, t, variant"
        ).fetchall()
    if not rows:
        empty = np.empty(0, np.int32)
        return empty, empty, empty, np.empty((0, DIM), np.float32)
    ids, times, variants, blobs = zip(*rows, strict=True)
    vectors = np.frombuffer(b"".join(blobs), dtype="<f4").reshape(-1, DIM)
    return (
        np.array(ids, np.int32),
        np.array(times, np.int32),
        np.array(variants, np.int32),
        vectors,
    )


def get_media(conn: Connection, ids: list[int]) -> dict[int, dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, kind, title, author, source_url, duration_s FROM media WHERE id = ANY(%s)",
        (ids,),
    )
    return {r["id"]: r for r in rows}


def list_media(
    conn: Connection, kind: str | None, search: str, limit: int, offset: int
) -> list[dict[str, Any]]:
    # Les caractères spéciaux de LIKE sont neutralisés : « 100% » cherche bien « 100% ».
    pattern = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return conn.execute(
        """SELECT id, kind, title, author, source_url, duration_s FROM media
           WHERE (%(kind)s::text IS NULL OR kind = %(kind)s)
             AND (title ILIKE %(q)s OR author ILIKE %(q)s)
           ORDER BY id DESC LIMIT %(limit)s OFFSET %(offset)s""",
        {"kind": kind, "q": f"%{pattern}%", "limit": limit, "offset": offset},
    ).fetchall()


def delete_media(conn: Connection, media_id: int) -> bool:
    return conn.execute("DELETE FROM media WHERE id = %s", (media_id,)).rowcount == 1


def stats(conn: Connection) -> dict[str, int]:
    row = conn.execute(
        """SELECT count(*) FILTER (WHERE kind = 'music') AS musics,
                  count(*) FILTER (WHERE kind = 'video') AS videos,
                  coalesce(sum(duration_s), 0)::int AS total_seconds,
                  (SELECT count(*) FROM audio_fingerprint) AS audio_fingerprints,
                  (SELECT count(*) FROM video_fingerprint) AS video_fingerprints
           FROM media"""
    ).fetchone()
    return dict(row or {})
