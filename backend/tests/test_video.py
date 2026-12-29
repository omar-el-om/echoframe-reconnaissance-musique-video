import cv2
import numpy as np
import pytest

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
    assert len(fingerprint_for_query(black)[0]) == 0


def test_luminosite_et_contraste_presque_sans_effet():
    img = scene(3)
    brighter = cv2.convertScaleAbs(img, alpha=0.7, beta=30)
    assert float(describe(img) @ describe(brighter)) > 0.98


def test_bandes_noires_retirees():
    framed = np.zeros((256, 256), np.uint8)
    framed[64:192] = cv2.resize(scene(4), (256, 128))
    height = remove_borders(framed).shape[0]
    assert 126 <= height <= 130


@pytest.mark.parametrize("media_id", [1, 2, 3])
def test_retrouve_la_video_et_l_instant(videos, media_id):
    index = build(videos)
    query = videos[media_id][12:32:2]  # commence à 3 s, 2 images par seconde
    hit = index.search(*fingerprint_for_query(query))[0]
    assert hit.media_id == media_id
    assert hit.offset_s == pytest.approx(3, abs=0.3)
    assert hit.coverage == 1


def test_extrait_en_miroir(videos):
    query = np.stack([cv2.flip(f, 1) for f in videos[2][0:20:2]])
    hit = build(videos).search(*fingerprint_for_query(query))[0]
    assert (hit.media_id, hit.variant) == (2, 4)


def test_video_inconnue(videos):
    unknown = np.stack([scene(9000 + t // 2) for t in range(20)])
    hits = build(videos).search(*fingerprint_for_query(unknown))
    assert all(h.coverage < 0.3 for h in hits)


def test_index_vide():
    empty = np.empty(0, np.int32)
    index = VideoIndex(empty, empty, empty, np.empty((0, DIM), np.float32))
    assert index.search(*fingerprint_for_query(scene(1)[None])) == []
