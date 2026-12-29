import cv2
import numpy as np
import pytest

from app.fusion import video_confidence
from app.video.fingerprint import (
    DIM,
    describe,
    fingerprint_for_index,
    fingerprint_for_query,
    remove_borders,
)
from app.video.index import VideoIndex


def scene(seed: int) -> np.ndarray:
    coarse = np.random.default_rng(seed).integers(0, 255, (5, 8), np.uint8)
    return cv2.resize(coarse, (256, 256), interpolation=cv2.INTER_CUBIC)


def build(videos: dict[int, np.ndarray]) -> VideoIndex:
    rows = [(m, *r) for m, frames in videos.items() for r in fingerprint_for_index(frames)]
    media, times, variants, vectors = zip(*rows, strict=True)
    return VideoIndex(np.array(media), np.array(times), np.array(variants), np.stack(vectors))


@pytest.fixture(scope="module")
def videos() -> dict[int, np.ndarray]:
    # 10 s à 4 images par seconde, un nouveau plan chaque seconde.
    return {m: np.stack([scene(100 * m + t // 4) for t in range(40)]) for m in (1, 2, 3)}


def test_vecteur_de_norme_1():
    vec = describe(scene(1))
    assert vec is not None
    assert vec.shape == (DIM,)
    assert np.linalg.norm(vec) == pytest.approx(1, abs=1e-5)


def test_ecran_noir_ignore():
    black = np.zeros((4, 256, 256), np.uint8)
    assert fingerprint_for_index(black) == []
    assert fingerprint_for_query(black) == []
    assert fingerprint_for_query(black[:0]) == []


def test_luminosite_et_contraste_presque_sans_effet():
    img = scene(3)
    brighter = cv2.convertScaleAbs(img, alpha=0.7, beta=30)
    assert float(describe(img) @ describe(brighter)) > 0.98


def test_bandes_noires_retirees():
    framed = np.zeros((256, 256), np.uint8)
    framed[64:192] = cv2.resize(scene(4), (256, 128))
    assert 126 <= remove_borders(framed[None]).shape[1] <= 130


def test_fond_uni_conserve_quand_quelqu_un_passe():
    wall = np.full((4, 256, 256), 200, np.uint8)
    wall[:, 100:180, 100:180] = cv2.resize(scene(5), (80, 80))
    wall[2, 5:250, 5:250] = cv2.resize(scene(6), (245, 245))
    assert remove_borders(wall).shape[1] > 240


@pytest.mark.parametrize("media_id", [1, 2, 3])
def test_retrouve_la_video_et_l_instant(videos, media_id):
    index = build(videos)
    query = videos[media_id][12:32:2]  # commence à 3 s, 2 images par seconde
    hit = index.search(fingerprint_for_query(query))[0]
    assert hit.media_id == media_id
    assert hit.offset_s == pytest.approx(3, abs=0.3)
    assert hit.similarity > 0.99


def test_extrait_en_miroir(videos):
    query = np.stack([cv2.flip(f, 1) for f in videos[2][0:20:2]])
    hit = build(videos).search(fingerprint_for_query(query))[0]
    assert (hit.media_id, hit.variant) == (2, 5)


def test_video_inconnue(videos):
    unknown = np.stack([scene(9000 + t // 2) for t in range(20)])
    hits = build(videos).search(fingerprint_for_query(unknown))
    assert all(video_confidence(h) < 0.1 for h in hits)


def test_camera_fixe():
    """Décor immobile et petit objet mobile : presque toutes les images se ressemblent."""
    background = scene(50)

    def film(seed: int, seconds: int) -> np.ndarray:
        path = np.random.default_rng(seed).uniform(0, 200, (seconds + 1, 2))
        frames = []
        for t in range(seconds * 4):
            a, part = path[t // 4], (t % 4) / 4
            x, y = (a + (path[t // 4 + 1] - a) * part).astype(int)
            frame = background.copy()
            frame[y : y + 50, x : x + 50] = 255 - frame[y : y + 50, x : x + 50]
            frames.append(frame)
        return np.stack(frames)

    video = film(1, 60)
    hit = build({1: video}).search(fingerprint_for_query(video[100:124:2]))[0]
    assert hit.offset_s == 25
    assert video_confidence(hit) > 0.9


def test_index_vide():
    empty = np.empty(0, np.int32)
    index = VideoIndex(empty, empty, empty, np.empty((0, DIM), np.float32))
    assert index.search(fingerprint_for_query(scene(1)[None])) == []
