"""Vote par décalage : version C++ si elle est compilée, sinon version NumPy."""

import ctypes
import logging
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)
_LIB_PATH = Path(__file__).resolve().parents[2] / "native" / "libvoting.so"
_I32 = np.ctypeslib.ndpointer(np.int32, flags="C_CONTIGUOUS")

Votes = dict[int, tuple[int, int]]  # media_id -> (votes, décalage)


def _load() -> ctypes.CDLL | None:
    try:
        lib = ctypes.CDLL(str(_LIB_PATH))
    except OSError:
        log.warning("Bibliothèque C++ absente, utilisation de la version NumPy.")
        return None
    lib.ef_vote.argtypes = [_I32, _I32, ctypes.c_size_t, _I32, _I32, _I32, ctypes.c_size_t]
    lib.ef_vote.restype = ctypes.c_int32
    return lib


_lib = _load()


def native_available() -> bool:
    return _lib is not None


def vote_numpy(media: np.ndarray, offset: np.ndarray) -> Votes:
    if len(media) == 0:
        return {}
    key = (media.astype(np.int64) << 32) + (offset.astype(np.int64) + 2**31)
    unique, counts = np.unique(key, return_counts=True)
    ids, offsets = unique >> 32, (unique & 0xFFFFFFFF) - 2**31
    best: Votes = {}
    for i in np.lexsort((offsets, -counts)):
        best.setdefault(int(ids[i]), (int(counts[i]), int(offsets[i])))
    return best


def vote_native(media: np.ndarray, offset: np.ndarray) -> Votes:
    if _lib is None:
        raise RuntimeError("Bibliothèque C++ non compilée (make native).")
    media = np.ascontiguousarray(media, np.int32)
    offset = np.ascontiguousarray(offset, np.int32)
    capacity = len(np.unique(media))
    out = [np.empty(capacity, np.int32) for _ in range(3)]
    n = _lib.ef_vote(media, offset, len(media), *out, capacity)
    if n < 0:
        raise RuntimeError("Tampon de sortie trop petit.")
    ids, offsets, votes = (a[:n].tolist() for a in out)
    return {m: (v, o) for m, o, v in zip(ids, offsets, votes, strict=True)}


def vote(media: np.ndarray, offset: np.ndarray) -> Votes:
    return (vote_native if _lib is not None else vote_numpy)(media, offset)
