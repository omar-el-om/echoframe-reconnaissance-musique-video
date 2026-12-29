"""Processus qui exécute les tâches : python -m app.worker"""

import logging
import os
import signal
import socket
import threading
import time
from pathlib import Path

from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from app import db
from app.config import get_settings
from app.engine import Engine
from app.jobs import Job, JobQueue
from app.media import MediaError

log = logging.getLogger("worker")


class Worker:
    def __init__(self, queue: JobQueue, engine: Engine) -> None:
        self.queue, self.engine = queue, engine
        self.name = f"{socket.gethostname()}-{os.getpid()}"
        self.version = queue.catalog_version()
        self._stop = threading.Event()

    def run(self) -> None:
        self.queue.heartbeat(self.name)
        threading.Thread(target=self._keep_alive, daemon=True).start()
        log.info("Worker %s prêt, %d images indexées", self.name, len(self.engine.video_index))
        while not self._stop.is_set():
            try:
                self.step(timeout_s=2)
            except RedisConnectionError:
                log.warning("Redis injoignable, nouvel essai dans 2 s")
                self._stop.wait(2)

    def stop(self, *_: object) -> None:
        """La tâche en cours se termine avant l'arrêt."""
        self._stop.set()

    def step(self, timeout_s: float) -> bool:
        job = self.queue.take(self.name, timeout_s)
        if job is None:
            return False
        path = Path(job.payload["path"])
        keep_file = False
        try:
            self._refresh_index()
            self.queue.finish(self.name, job, self._execute(job, path))
        except (MediaError, ValueError, db.DuplicateMedia) as exc:
            # Erreur due au fichier : réessayer donnerait le même résultat.
            self.queue.fail(self.name, job, str(exc))
        except Exception:
            log.exception("Tâche %s en erreur (essai %d)", job.id, job.attempts)
            keep_file = self.queue.retry(self.name, job)
            if not keep_file:
                self.queue.fail(self.name, job, "Erreur interne, réessayez plus tard.")
        finally:
            if not keep_file:
                path.unlink(missing_ok=True)
        return True

    def _execute(self, job: Job, path: Path) -> dict:
        if job.type == "identify":
            return self.engine.identify(path)
        if job.type == "ingest":
            fields = {k: job.payload[k] for k in ("kind", "title", "author", "source_url")}
            media_id = self.engine.add(path, **fields)
            self.queue.bump_catalog()
            return {"media_id": media_id}
        raise ValueError(f"Type de tâche inconnu : {job.type}")

    def _refresh_index(self) -> None:
        version = self.queue.catalog_version()
        if version != self.version:
            self.engine.reload()
            self.version = version

    def _keep_alive(self) -> None:
        while not self._stop.is_set():
            try:
                self.queue.heartbeat(self.name)
                if lost := self.queue.recover_lost():
                    log.warning("%d tâche(s) récupérée(s) d'un worker arrêté", lost)
            except RedisConnectionError:
                pass
            self._stop.wait(10)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    pool = db.make_pool(settings.database_url, max_size=2)
    with pool.connection() as conn:
        db.migrate(conn)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    queue = JobQueue(redis, settings.job_ttl_s, settings.job_max_attempts)
    worker = Worker(queue, Engine(pool, settings.max_query_seconds, settings.max_catalog_seconds))
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    started = time.monotonic()
    worker.run()
    pool.close()
    log.info("Arrêt propre après %.0f s", time.monotonic() - started)


if __name__ == "__main__":
    main()
