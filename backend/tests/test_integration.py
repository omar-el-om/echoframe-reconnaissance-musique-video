"""Parcours complet avec de vrais PostgreSQL et Redis."""

import time

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from app import db, main
from app.config import get_settings
from app.engine import Engine
from app.jobs import JobQueue
from app.media import SAMPLE_RATE
from app.worker import Worker
from tests.conftest import TEST_DB, TEST_REDIS, clip_video, melody, to_file

pytestmark = pytest.mark.integration
KEY = {"X-API-Key": "cle-de-test"}


@pytest.fixture
def env(monkeypatch, tmp_path):
    for name, value in {
        "EF_DATABASE_URL": TEST_DB,
        "EF_REDIS_URL": TEST_REDIS,
        "EF_ADMIN_API_KEY": KEY["X-API-Key"],
        "EF_MAX_QUERY_MB": "5",
        "EF_UPLOAD_DIR": str(tmp_path / "uploads"),
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    Redis.from_url(TEST_REDIS).flushdb()
    pool = db.make_pool(TEST_DB, 2)
    with pool.connection() as conn:
        db.migrate(conn)
        conn.execute("TRUNCATE media RESTART IDENTITY CASCADE")
    yield pool
    pool.close()
    get_settings.cache_clear()


@pytest.fixture
def client(env):
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def queue():
    return JobQueue(Redis.from_url(TEST_REDIS, decode_responses=True))


@pytest.fixture
def worker(env, queue):
    return Worker(queue, Engine(env, 20, 900))


def run(client, worker, url, path, **options):
    with path.open("rb") as file:
        response = client.post(url, files={"file": file}, **options)
    assert response.status_code == 202, response.text
    assert worker.step(timeout_s=1)
    return client.get(f"/v1/jobs/{response.json()['job_id']}").json()


def add(client, worker, path, kind, title):
    job = run(
        client,
        worker,
        "/v1/catalog",
        path,
        headers=KEY,
        data={"kind": kind, "title": title, "source_url": "https://exemple.fr/a"},
    )
    assert job["status"] == "done", job
    return job["result"]["media_id"]


def test_musique_de_bout_en_bout(client, worker, tmp_path):
    for seed in range(1, 5):
        add(client, worker, to_file(melody(seed), tmp_path / f"{seed}.wav"), "music", f"Air {seed}")
    clip = melody(3)[9 * SAMPLE_RATE : 14 * SAMPLE_RATE]
    job = run(client, worker, "/v1/identify", to_file(clip, tmp_path / "clip.mp3"))
    music = job["result"]["music"]
    assert music["title"] == "Air 3"
    assert music["position_s"] == pytest.approx(9, abs=0.2)
    assert music["confidence"] > 0.9
    assert job["result"]["video"] is None


def test_reel_recadre_video_et_musique_d_auteurs_differents(client, worker, video_file, tmp_path):
    music = to_file(melody(77, 16), tmp_path / "titre.wav")
    add(client, worker, music, "music", "Le titre")
    add(client, worker, video_file, "video", "La vidéo")
    reel = clip_video(video_file, tmp_path / "reel.mp4", 4, 6, "-vf", "crop=100:180,scale=360:640")
    result = run(client, worker, "/v1/identify", reel)["result"]
    assert result["music"]["title"] == "Le titre"
    assert result["video"]["title"] == "La vidéo"
    assert result["video"]["framing"] == "vertical 9:16"
    assert result["video"]["position_s"] == pytest.approx(4, abs=0.6)


def test_video_muette(client, worker, video_file, tmp_path):
    add(client, worker, video_file, "video", "La vidéo")
    clip = clip_video(video_file, tmp_path / "muet.mp4", 5, 5, "-an")
    match = run(client, worker, "/v1/identify", clip)["result"]["video"]
    assert match["audio_confidence"] == 0
    assert match["video_confidence"] > 0.9


def test_extrait_inconnu(client, worker, tmp_path):
    add(client, worker, to_file(melody(1), tmp_path / "a.wav"), "music", "Air")
    job = run(client, worker, "/v1/identify", to_file(melody(50, 5), tmp_path / "b.wav"))
    assert job["status"] == "done"
    assert job["result"]["matched"] is False


def test_fichier_illisible_puis_nettoyage(client, worker, tmp_path):
    fake = tmp_path / "faux.mp4"
    fake.write_bytes(b"ceci n'est pas une video")
    job = run(client, worker, "/v1/identify", fake)
    assert job["status"] == "failed"
    assert "lisible" in job["error"]
    assert list((tmp_path / "uploads").iterdir()) == []


def test_doublon_refuse(client, worker, tmp_path):
    path = to_file(melody(1), tmp_path / "a.wav")
    add(client, worker, path, "music", "Air")
    job = run(
        client, worker, "/v1/catalog", path, headers=KEY, data={"kind": "music", "title": "Copie"}
    )
    assert job["status"] == "failed"
    assert "existe déjà" in job["error"]


def test_suppression_retire_aussi_les_empreintes(client, worker, tmp_path):
    path = to_file(melody(1), tmp_path / "a.wav")
    media_id = add(client, worker, path, "music", "Air")
    assert client.get("/v1/stats").json()["audio_fingerprints"] > 0
    assert client.delete(f"/v1/catalog/{media_id}", headers=KEY).status_code == 204
    assert client.get("/v1/stats").json()["audio_fingerprints"] == 0
    assert client.delete(f"/v1/catalog/{media_id}", headers=KEY).status_code == 404


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "mauvaise"}])
def test_catalogue_protege(client, headers):
    response = client.post(
        "/v1/catalog", headers=headers, files={"file": b"x"}, data={"kind": "music", "title": "x"}
    )
    assert response.status_code == 401


def test_adresse_source_dangereuse_refusee(client):
    response = client.post(
        "/v1/catalog",
        headers=KEY,
        files={"file": b"x"},
        data={"kind": "music", "title": "x", "source_url": "javascript:a()"},
    )
    assert response.status_code == 422


def test_fichier_trop_lourd_ou_vide(client):
    assert client.post("/v1/identify", files={"file": b"0" * (6 * 2**20)}).status_code == 413
    assert client.post("/v1/identify", files={"file": b""}).status_code == 422


def test_limite_de_requetes(client, monkeypatch):
    monkeypatch.setattr(main.app.state.queue, "allow", lambda *_: False)
    response = client.post("/v1/identify", files={"file": b"x"})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


def test_recherche_dans_le_catalogue(client, worker, tmp_path):
    add(client, worker, to_file(melody(1), tmp_path / "a.wav"), "music", "Danse 100%")
    add(client, worker, to_file(melody(2), tmp_path / "b.wav"), "music", "Danse 1000")
    titles = [m["title"] for m in client.get("/v1/catalog", params={"q": "100%"}).json()]
    assert titles == ["Danse 100%"]


def test_page_web_et_etat(client):
    assert "EchoFrame" in client.get("/").text
    assert client.get("/ready").json()["postgres"] is True
    assert client.get("/v1/jobs/inconnu").status_code == 404


def test_tache_d_un_worker_arrete_recuperee(env, queue):
    job_id = queue.submit("identify", {"path": "/x"})
    assert queue.take("worker-mort", 1).id == job_id  # puis il disparaît sans signal de vie
    queue.heartbeat("worker-vivant")
    assert queue.recover_lost() == 1
    again = queue.take("worker-vivant", 1)
    assert (again.id, again.attempts) == (job_id, 2)
    assert queue.recover_lost() == 0  # celui-ci est vivant : on ne lui prend rien


def test_erreur_interne_trois_essais_puis_echec(env, queue, worker, monkeypatch, tmp_path):
    file = tmp_path / "extrait"
    file.write_bytes(b"x")
    job_id = queue.submit("identify", {"path": str(file)})

    def broken(_):
        raise RuntimeError("panne")

    monkeypatch.setattr(worker.engine, "identify", broken)
    for expected in ("queued", "queued", "failed"):
        assert file.exists()
        assert worker.step(1)
        assert queue.get(job_id)["status"] == expected
    assert not file.exists()
    assert "panne" not in queue.get(job_id)["error"]  # pas de détail interne exposé


def test_attente_sans_tache(worker):
    started = time.monotonic()
    assert worker.step(timeout_s=0.2) is False
    assert time.monotonic() - started < 2
