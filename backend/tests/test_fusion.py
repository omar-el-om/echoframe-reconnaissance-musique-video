import pytest

from app.fusion import MIN_CONFIDENCE, AudioHit, audio_confidence, fuse, video_confidence
from app.video.index import VideoHit


def audio(votes: int, runner_up: int = 5) -> float:
    return audio_confidence(AudioHit(1, 0.0, votes, runner_up), query_hashes=450)


def video(coverage: float, similarity: float = 0.95, frames: int = 10) -> float:
    return video_confidence(VideoHit(1, 0.0, coverage, similarity, 0, frames))


def test_confiance_audio_augmente_avec_les_votes():
    scores = [audio(v) for v in (5, 15, 30, 100)]
    assert scores == sorted(scores)
    assert scores[0] < 0.05
    assert scores[-1] > 0.95


def test_votes_disputes_moins_fiables():
    assert audio(26, runner_up=20) < MIN_CONFIDENCE < audio(26, runner_up=5)


def test_extrait_sans_empreinte():
    assert audio_confidence(AudioHit(1, 0, 0, 0), 0) == 0


def test_confiance_video():
    assert video(1.0) > 0.9
    assert video(0.1) < 0.1
    assert video(1.0, frames=2) == 0


def test_deux_indices_moyens_donnent_un_resultat_fiable():
    [best] = fuse({7: (0.7, 3.0)}, {7: (0.8, 3.1)})
    assert best.confidence == pytest.approx(0.94)
    assert best.offset_s == 3.1  # instant fourni par l'indice le plus sûr


def test_medias_differents_gardes_separement():
    result = fuse({1: (0.9, 0)}, {2: (0.95, 0)})
    assert [c.media_id for c in result] == [2, 1]
