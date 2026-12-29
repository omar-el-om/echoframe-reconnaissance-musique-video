"""Empreintes visuelles.

Chaque image est réduite à ses basses fréquences (DCT 2D) : les grandes formes
restent, tandis que la compression, le bruit et les filtres de couleur
disparaissent. On obtient un vecteur de 80 nombres, de norme 1.

Un recadrage change en revanche les grandes formes. On indexe donc plusieurs
cadrages de chaque image : au moment de la recherche, l'extrait recadré
ressemble à l'un d'eux.
"""

import cv2
import numpy as np

INDEX_FPS = 4.0
QUERY_FPS = 2.0
DIM = 80
_LOW = 9  # coefficients 9 x 9, sans la composante continue


def _center(img: np.ndarray, width: float, height: float) -> np.ndarray:
    h, w = img.shape
    dw, dh = round(w * (1 - width) / 2), round(h * (1 - height) / 2)
    return img[dh : h - dh, dw : w - dw]


def variants(img: np.ndarray) -> list[np.ndarray]:
    return [
        img,
        _center(img, 0.85, 0.85),
        _center(img, 0.70, 0.70),
        # Vidéo 16:9 convertie en reel 9:16 : seule la bande centrale reste.
        _center(img, 81 / 256, 1.0),
        cv2.flip(img, 1),
    ]


VARIANT_NAMES = ("original", "recadrage 85 %", "recadrage 70 %", "vertical 9:16", "miroir")


def remove_borders(img: np.ndarray) -> np.ndarray:
    """Retire les bandes unies (noires, blanches ou colorées) autour de l'image."""
    rows = np.nonzero(img.std(axis=1) > 6)[0]
    cols = np.nonzero(img.std(axis=0) > 6)[0]
    if len(rows) == 0 or len(cols) == 0:
        return img
    cut = img[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]
    # Une image presque unie donnerait un cadrage absurde : on garde l'original.
    return cut if min(cut.shape) >= img.shape[0] * 0.25 else img


def describe(img: np.ndarray) -> np.ndarray | None:
    """Vecteur de norme 1, ou None si l'image est unie (écran noir)."""
    small = cv2.resize(img, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    if small.std() < 4:
        return None
    vec = cv2.dct(small)[:_LOW, :_LOW].ravel()[1:]
    # La racine signée évite que deux ou trois coefficients écrasent les autres.
    vec = np.sign(vec) * np.sqrt(np.abs(vec))
    return (vec / np.linalg.norm(vec)).astype(np.float32)


def fingerprint_for_index(frames: np.ndarray) -> list[tuple[int, int, np.ndarray]]:
    """Liste de (instant, variante, vecteur) à enregistrer."""
    out = []
    for t, frame in enumerate(frames):
        for v, img in enumerate(variants(remove_borders(frame))):
            vec = describe(img)
            if vec is not None:
                out.append((t, v, vec))
    return out


def fingerprint_for_query(frames: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Renvoie (instants, vecteurs) de l'extrait."""
    times, vectors = [], []
    for t, frame in enumerate(frames):
        vec = describe(remove_borders(frame))
        if vec is not None:
            times.append(t)
            vectors.append(vec)
    if not vectors:
        return np.empty(0, np.int32), np.empty((0, DIM), np.float32)
    return np.array(times, np.int32), np.stack(vectors)
