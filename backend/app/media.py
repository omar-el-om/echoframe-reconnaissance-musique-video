"""Décodage des fichiers audio et vidéo avec FFmpeg.

Les fichiers viennent d'utilisateurs inconnus : chaque appel a un délai maximal
et FFmpeg ne peut lire que des fichiers locaux (pas de requête réseau cachée
dans une playlist piégée).
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 11_025
FRAME_SIZE = 256
_SAFE_INPUT = ["-protocol_whitelist", "file,pipe"]


class MediaError(ValueError):
    """Fichier illisible, vide ou d'un format inattendu."""


@dataclass(frozen=True)
class MediaInfo:
    duration_s: float
    has_audio: bool
    has_video: bool


def _run(cmd: list[str], timeout: float) -> bytes:
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Le fichier est trop long à décoder.") from exc
    if done.returncode != 0:
        raise MediaError("Le fichier n'est pas un média lisible.")
    return done.stdout


def probe(path: Path) -> MediaInfo:
    raw = _run(
        [
            "ffprobe",
            "-v",
            "error",
            *_SAFE_INPUT,
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(path),
        ],
        timeout=20,
    )
    data = json.loads(raw)
    streams = data.get("streams", [])
    # Une pochette d'album est déclarée comme flux vidéo : on l'ignore.
    has_video = any(
        s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
        for s in streams
    )
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    if not (has_audio or has_video):
        raise MediaError("Aucune piste audio ou vidéo dans ce fichier.")
    durations = [data.get("format", {}).get("duration"), *(s.get("duration") for s in streams)]
    duration = max((float(d) for d in durations if d not in (None, "N/A")), default=0.0)
    return MediaInfo(duration, has_audio, has_video)


def decode_audio(path: Path, max_seconds: float) -> np.ndarray:
    """Renvoie le son en mono, 11 025 Hz, valeurs entre -1 et 1."""
    raw = _run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            *_SAFE_INPUT,
            "-i",
            str(path),
            "-vn",
            "-t",
            str(max_seconds),
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-f",
            "f32le",
            "-",
        ],
        timeout=30 + max_seconds,
    )
    return np.frombuffer(raw, dtype=np.float32)


def decode_frames(path: Path, fps: float, max_seconds: float) -> np.ndarray:
    """Renvoie des images en niveaux de gris, forme (n, 256, 256)."""
    raw = _run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            *_SAFE_INPUT,
            "-i",
            str(path),
            "-an",
            "-t",
            str(max_seconds),
            "-vf",
            f"fps={fps},scale={FRAME_SIZE}:{FRAME_SIZE}:flags=area,format=gray",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=60 + 2 * max_seconds,
    )
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, FRAME_SIZE, FRAME_SIZE)
