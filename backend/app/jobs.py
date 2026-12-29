"""File de tâches fiable sur Redis.

Chaque worker déplace la tâche dans sa propre liste « en cours » avec BLMOVE,
en une seule opération atomique. S'il s'arrête brutalement, son signal de vie
expire et un autre worker récupère ses tâches : aucune n'est perdue.
"""

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

from redis import Redis

QUEUE = "ef:queue"
_PROCESSING = "ef:processing:"
_ALIVE = "ef:alive:"
_JOB = "ef:job:"
_CATALOG_VERSION = "ef:catalog_version"
_ALIVE_TTL_S = 30


@dataclass(frozen=True)
class Job:
    id: str
    type: str
    payload: dict[str, Any]
    attempts: int


class JobQueue:
    def __init__(self, redis: Redis, ttl_s: int = 3600, max_attempts: int = 3) -> None:
        self.redis, self.ttl_s, self.max_attempts = redis, ttl_s, max_attempts

    # Côté API

    def submit(self, type_: str, payload: dict[str, Any]) -> str:
        job_id = uuid.uuid4().hex
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.hset(
                _JOB + job_id,
                mapping={
                    "type": type_,
                    "payload": json.dumps(payload),
                    "status": "queued",
                    "attempts": 0,
                    "created_at": time.time(),
                },
            )
            pipe.expire(_JOB + job_id, self.ttl_s)
            pipe.lpush(QUEUE, job_id)
            pipe.execute()
        return job_id

    def get(self, job_id: str) -> dict[str, Any] | None:
        data = self.redis.hgetall(_JOB + job_id)
        if not data:
            return None
        return {
            "id": job_id,
            "type": data["type"],
            "status": data["status"],
            "result": json.loads(data["result"]) if "result" in data else None,
            "error": data.get("error"),
        }

    def allow(self, client: str, per_minute: int) -> bool:
        """Limite le nombre de recherches par client et par minute."""
        key = f"ef:rate:{client}:{int(time.time() // 60)}"
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, 90)
            count, _ = pipe.execute()
        return count <= per_minute

    # Côté worker

    def heartbeat(self, worker: str) -> None:
        self.redis.set(_ALIVE + worker, 1, ex=_ALIVE_TTL_S)

    def take(self, worker: str, timeout_s: float) -> Job | None:
        job_id = self.redis.blmove(QUEUE, _PROCESSING + worker, timeout_s, "RIGHT", "LEFT")
        if job_id is None:
            return None
        if not self.redis.exists(_JOB + job_id):  # tâche expirée avant d'être traitée
            self.redis.lrem(_PROCESSING + worker, 1, job_id)
            return None
        attempts = self.redis.hincrby(_JOB + job_id, "attempts", 1)
        self.redis.hset(_JOB + job_id, "status", "running")
        type_, payload = self.redis.hmget(_JOB + job_id, "type", "payload")
        return Job(job_id, type_, json.loads(payload), attempts)

    def finish(self, worker: str, job: Job, result: dict[str, Any]) -> None:
        self._close(worker, job, {"status": "done", "result": json.dumps(result)})

    def fail(self, worker: str, job: Job, error: str) -> None:
        self._close(worker, job, {"status": "failed", "error": error})

    def retry(self, worker: str, job: Job) -> bool:
        """Remet la tâche en file. Renvoie False si elle a épuisé ses essais."""
        if job.attempts >= self.max_attempts:
            return False
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.hset(_JOB + job.id, "status", "queued")
            pipe.lrem(_PROCESSING + worker, 1, job.id)
            pipe.lpush(QUEUE, job.id)
            pipe.execute()
        return True

    def recover_lost(self) -> int:
        """Remet en file les tâches des workers disparus."""
        recovered = 0
        for key in self.redis.scan_iter(_PROCESSING + "*"):
            if self.redis.exists(_ALIVE + key.removeprefix(_PROCESSING)):
                continue
            while self.redis.lmove(key, QUEUE, "RIGHT", "RIGHT"):
                recovered += 1
        return recovered

    def _close(self, worker: str, job: Job, fields: dict[str, Any]) -> None:
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.hset(_JOB + job.id, mapping=fields)
            pipe.expire(_JOB + job.id, self.ttl_s)
            pipe.lrem(_PROCESSING + worker, 1, job.id)
            pipe.execute()

    # Version du catalogue : les workers rechargent leur index quand elle change.

    def bump_catalog(self) -> None:
        self.redis.incr(_CATALOG_VERSION)

    def catalog_version(self) -> int:
        return int(self.redis.get(_CATALOG_VERSION) or 0)
