"""Empreintes audio, d'après le principe publié par A. Wang (ISMIR 2003).

1. Spectrogramme : quelles fréquences sont présentes à chaque instant.
2. Pics : on ne garde que les points les plus forts. Le bruit ajoute des pics
   mais efface rarement ceux de la musique.
3. Paires : chaque pic est associé à quelques pics suivants. Une paire
   (f1, f2, dt) est bien plus rare, donc plus discriminante, qu'un pic seul.
"""

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import maximum_filter
from scipy.signal import get_window

from app.media import SAMPLE_RATE

WINDOW = 1024
HOP = 256
SECONDS_PER_FRAME = HOP / SAMPLE_RATE

_MIN_BIN, _MAX_BIN = 10, 512  # environ 110 Hz à 5 500 Hz
_PEAK_AREA = (25, 15)  # voisinage (fréquence, temps) où un pic doit dominer
_SILENCE_DB = -60  # en dessous, il n'y a que du bruit numérique
_PEAKS_PER_SECOND = 14
_FAN_OUT = 6
_MIN_DT, _MAX_DT = 2, 63


@dataclass(frozen=True)
class AudioFingerprint:
    hashes: np.ndarray  # int32
    times: np.ndarray  # int32, en trames

    def __len__(self) -> int:
        return len(self.hashes)


def spectrogram(samples: np.ndarray) -> np.ndarray:
    """Amplitudes en décibels, forme (fréquences, trames)."""
    if len(samples) < WINDOW:
        return np.empty((WINDOW // 2, 0), dtype=np.float32)
    window = get_window("hann", WINDOW).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(samples, WINDOW)[::HOP]
    # Par blocs : un film entier ne doit pas remplir la mémoire.
    parts = [
        np.abs(np.fft.rfft(frames[i : i + 4096] * window, axis=1)[:, : WINDOW // 2]).astype(
            np.float32
        )
        for i in range(0, len(frames), 4096)
    ]
    return 20 * np.log10(np.concatenate(parts).T + 1e-6)


def find_peaks(spec: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Renvoie (temps, fréquence) des pics, triés par temps."""
    if spec.shape[1] == 0:
        return np.empty(0, np.int32), np.empty(0, np.int32)
    band = spec[_MIN_BIN:_MAX_BIN]
    is_peak = (maximum_filter(band, size=_PEAK_AREA) == band) & (
        band > max(band.max() - 70, _SILENCE_DB)
    )
    freq, time = np.nonzero(is_peak)
    strength = band[freq, time]

    # Quota par seconde : un passage fort ne doit pas étouffer un passage calme.
    second = (time * SECONDS_PER_FRAME).astype(np.int32)
    order = np.lexsort((-strength, second))
    sorted_second = second[order]
    first = np.searchsorted(sorted_second, sorted_second)
    rank = np.arange(len(order)) - first
    keep = order[rank < _PEAKS_PER_SECOND]
    keep = keep[np.lexsort((freq[keep], time[keep]))]
    return time[keep].astype(np.int32), (freq[keep] + _MIN_BIN).astype(np.int32)


def fingerprint(samples: np.ndarray) -> AudioFingerprint:
    time, freq = find_peaks(spectrogram(samples))
    n = len(time)
    if n < 2:
        empty = np.empty(0, np.int32)
        return AudioFingerprint(empty, empty)

    # Pour chaque pic, les _FAN_OUT premiers pics situés dans [_MIN_DT, _MAX_DT].
    start = np.searchsorted(time, time + _MIN_DT)
    stop = np.searchsorted(time, time + _MAX_DT, side="right")
    anchors, targets = [], []
    for k in range(_FAN_OUT):
        target = start + k
        ok = np.nonzero(target < stop)[0]
        anchors.append(ok)
        targets.append(target[ok])
    a, b = np.concatenate(anchors), np.concatenate(targets)

    dt = time[b] - time[a]
    hashes = (freq[a] << 15) | (freq[b] << 6) | dt  # 9 + 9 + 6 bits
    return AudioFingerprint(hashes.astype(np.int32), time[a])
