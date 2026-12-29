"""Ajoute un dossier de médias au catalogue.

    python scripts/ingest.py data/demo/catalog

Si le dossier contient un manifest.json, il fournit les titres. Sinon, le nom
du fichier sert de titre. N'ajoute que des médias que tu as le droit d'utiliser.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from redis import Redis

from app import db
from app.config import get_settings
from app.engine import Engine
from app.jobs import JobQueue

AUDIO = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus"}
VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


def entries(folder: Path) -> list[dict]:
    manifest = folder / "manifest.json"
    if manifest.exists():
        return json.loads(manifest.read_text(encoding="utf-8"))
    return [
        {
            "file": p.name,
            "title": p.stem,
            "author": "",
            "kind": "music" if p.suffix.lower() in AUDIO else "video",
        }
        for p in sorted(folder.iterdir())
        if p.suffix.lower() in AUDIO | VIDEO
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    settings = get_settings()
    pool = db.make_pool(settings.database_url, max_size=1)
    with pool.connection() as conn:
        db.migrate(conn)
    engine = Engine(pool, settings.max_query_seconds, settings.max_catalog_seconds)
    added = skipped = 0
    started = time.perf_counter()
    for item in entries(folder):
        try:
            engine.add(
                folder / item["file"],
                kind=item["kind"],
                title=item["title"],
                author=item.get("author", ""),
                source_url=item.get("source_url"),
            )
            added += 1
        except (ValueError, db.DuplicateMedia) as exc:
            skipped += 1
            print(f"Ignoré : {item['file']} ({exc})")
    if added:
        with pool.connection() as conn:
            conn.autocommit = True
            conn.execute("VACUUM ANALYZE audio_fingerprint")  # active la lecture par index seul
            conn.autocommit = False
        JobQueue(Redis.from_url(settings.redis_url, decode_responses=True)).bump_catalog()
    pool.close()
    print(f"{added} ajoutés, {skipped} ignorés en {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
