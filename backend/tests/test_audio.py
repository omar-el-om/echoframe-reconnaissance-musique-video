import numpy as np
import pytest

from app.audio.fingerprint import SECONDS_PER_FRAME, fingerprint
from app.audio.voting import native_available, vote_native, vote_numpy
from app.media import SAMPLE_RATE
from tests.conftest import melody


def matches(query, track):
    """Croise deux empreintes sans base de données."""
    pairs = [
        (t - q)
        for h, q in zip(query.hashes, query.times, strict=True)
        for t in track.times[track.hashes == h]
    ]
    offsets = np.array(pairs, np.int32)
    return vote_numpy(np.ones_like(offsets), offsets).get(1, (0, 0))


def test_extrait_retrouve_au_bon_instant():
    track = melody(1)
    start = 7.3
    clip = track[int(start * SAMPLE_RATE) : int((start + 5) * SAMPLE_RATE)]
    votes, offset = matches(fingerprint(clip), fingerprint(track))
    assert votes > 50
    assert offset * SECONDS_PER_FRAME == pytest.approx(start, abs=0.1)


def test_autre_morceau_presque_aucun_vote():
    votes, _ = matches(fingerprint(melody(2, 5)), fingerprint(melody(3)))
    assert votes < 10


def test_resiste_au_bruit_blanc():
    track = melody(4)
    clip = track[3 * SAMPLE_RATE : 8 * SAMPLE_RATE]
    noise = np.random.default_rng(0).normal(0, clip.std(), len(clip)).astype(np.float32)
    votes, _ = matches(fingerprint(clip + noise), fingerprint(track))
    assert votes > 20


def test_volume_sans_effet():
    track = melody(5, 5)
    loud, quiet = fingerprint(track), fingerprint(track * 0.1)
    common = len(np.intersect1d(loud.hashes, quiet.hashes))
    assert common > 0.95 * len(np.unique(loud.hashes))


@pytest.mark.parametrize("samples", [np.empty(0), np.zeros(100), np.zeros(SAMPLE_RATE)])
def test_son_vide_ou_silencieux(samples):
    assert len(fingerprint(samples.astype(np.float32))) < 5


def test_hash_tient_sur_24_bits():
    hashes = fingerprint(melody(6, 5)).hashes
    assert hashes.min() >= 0
    assert hashes.max() < 2**24


@pytest.mark.skipif(not native_available(), reason="bibliothèque C++ non compilée")
@pytest.mark.parametrize("seed", range(20))
def test_cpp_et_numpy_donnent_le_meme_resultat(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(1, 5000))
    media = rng.integers(1, 30, n, dtype=np.int32)
    offset = rng.integers(-200, 200, n, dtype=np.int32)
    assert vote_native(media, offset) == vote_numpy(media, offset)


@pytest.mark.skipif(not native_available(), reason="bibliothèque C++ non compilée")
def test_cpp_entree_vide():
    empty = np.empty(0, np.int32)
    assert vote_native(empty, empty) == {} == vote_numpy(empty, empty)
