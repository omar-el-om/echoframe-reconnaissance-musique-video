"""API HTTP. Elle reçoit les fichiers et répond vite ; le worker fait les calculs."""

import secrets
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, HttpUrl
from redis import Redis

from app import db
from app.audio.voting import native_available
from app.config import Settings, get_settings
from app.jobs import JobQueue
from app.schemas import JobCreated, JobStatus, Kind, Media, Stats


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    app.state.pool = db.make_pool(settings.database_url)
    with app.state.pool.connection() as conn:
        db.migrate(conn)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    app.state.queue = JobQueue(redis, settings.job_ttl_s, settings.job_max_attempts)
    yield
    app.state.pool.close()
    redis.close()


app = FastAPI(
    title="EchoFrame",
    version="1.0.0",
    lifespan=lifespan,
    description="Reconnaît une musique ou une vidéo à partir d'un court extrait.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'"
        )
    return response


SettingsDep = Annotated[Settings, Depends(get_settings)]


def require_admin(settings: SettingsDep, x_api_key: Annotated[str, Header()] = "") -> None:
    expected = settings.admin_api_key
    # compare_digest : la durée de la comparaison ne révèle rien sur la clé.
    if not expected or not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "Clé d'administration absente ou incorrecte.")


def save_upload(file: UploadFile, folder: Path, max_mb: int) -> Path:
    """Écrit le fichier sous un nom aléatoire, jamais sous celui fourni par l'utilisateur."""
    target = folder / uuid.uuid4().hex
    size, limit = 0, max_mb * 1024 * 1024
    try:
        with target.open("wb") as out:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"Fichier trop lourd ({max_mb} Mo maximum).")
                out.write(chunk)
        if size == 0:
            raise HTTPException(422, "Le fichier est vide.")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target


@app.post("/v1/identify", status_code=202, tags=["recherche"])
def identify(
    request: Request,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description="Extrait audio ou vidéo")],
) -> JobCreated:
    queue: JobQueue = request.app.state.queue
    client = request.client.host if request.client else "inconnu"
    if not queue.allow(client, settings.rate_limit_per_minute):
        raise HTTPException(
            429, "Trop de recherches. Réessayez dans une minute.", headers={"Retry-After": "60"}
        )
    path = save_upload(file, settings.upload_dir, settings.max_query_mb)
    return JobCreated(job_id=queue.submit("identify", {"path": str(path)}))


@app.get("/v1/jobs/{job_id}", tags=["recherche"])
def job_status(request: Request, job_id: str) -> JobStatus:
    job = request.app.state.queue.get(job_id)
    if job is None:
        raise HTTPException(404, "Tâche inconnue ou expirée.")
    return JobStatus(**job)


WebUrl = Annotated[HttpUrl, AfterValidator(str)]


@app.post("/v1/catalog", status_code=202, tags=["catalogue"], dependencies=[Depends(require_admin)])
def add_to_catalog(
    request: Request,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    kind: Annotated[Kind, Form()],
    title: Annotated[str, Form(min_length=1, max_length=300)],
    author: Annotated[str, Form(max_length=300)] = "",
    source_url: Annotated[WebUrl | None, Form()] = None,
) -> JobCreated:
    path = save_upload(file, settings.upload_dir, settings.max_catalog_mb)
    payload = {
        "path": str(path),
        "kind": kind,
        "title": title,
        "author": author,
        "source_url": source_url,
    }
    return JobCreated(job_id=request.app.state.queue.submit("ingest", payload))


@app.get("/v1/catalog", tags=["catalogue"])
def catalog(
    request: Request,
    kind: Kind | None = None,
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[Media]:
    with request.app.state.pool.connection() as conn:
        return [Media(**m) for m in db.list_media(conn, kind, q, limit, offset)]


@app.delete(
    "/v1/catalog/{media_id}",
    status_code=204,
    tags=["catalogue"],
    dependencies=[Depends(require_admin)],
)
def remove_from_catalog(request: Request, media_id: int) -> None:
    with request.app.state.pool.connection() as conn:
        if not db.delete_media(conn, media_id):
            raise HTTPException(404, "Média inconnu.")
    request.app.state.queue.bump_catalog()


@app.get("/v1/stats", tags=["catalogue"])
def catalog_stats(request: Request) -> Stats:
    with request.app.state.pool.connection() as conn:
        return Stats(**db.stats(conn))


@app.get("/health", tags=["exploitation"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready", tags=["exploitation"])
def ready(request: Request) -> JSONResponse:
    """Prêt seulement si PostgreSQL et Redis répondent."""
    checks = {"native": native_available()}
    try:
        with request.app.state.pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
        checks["postgres"] = True
    except Exception:
        checks["postgres"] = False
    try:
        checks["redis"] = bool(request.app.state.queue.redis.ping())
    except Exception:
        checks["redis"] = False
    ok = checks["postgres"] and checks["redis"]
    return JSONResponse(checks, status_code=200 if ok else 503)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="web")
