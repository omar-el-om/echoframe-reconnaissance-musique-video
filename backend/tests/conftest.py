import os
import subprocess
from pathlib import Path

import numpy as np
import pytest

from app.media import SAMPLE_RATE

TEST_DB = os.environ.get(
    "EF_TEST_DATABASE_URL", "postgresql://echoframe:echoframe@localhost:5432/echoframe_test"
)
TEST_REDIS = os.environ.get("EF_TEST_REDIS_URL", "redis://localhost:6379/15")


def melody(seed: int, seconds: float = 20) -> np.ndarray:
    """Suite de notes au hasard, propre à chaque graine."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * SAMPLE_RATE), np.float32)
    pos = 0
    while pos < len(out):
        n = int(rng.uniform(0.12, 0.35) * SAMPLE_RATE)
        t = np.arange(n) / SAMPLE_RATE
        for _ in range(3):
            note = np.sin(2 * np.pi * rng.uniform(150, 4500) * t) * np.exp(-4 * t)
            out[pos : pos + n] += note[: len(out) - pos]
        pos += n
    return out / 4


def to_file(samples: np.ndarray, path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "f32le",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "1",
            "-i",
            "-",
            str(path),
        ],
        input=samples.astype("<f4").tobytes(),
        check=True,
    )
    return path


def clip_video(source: Path, target: Path, start: float, seconds: float, *options: str) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            str(start),
            "-t",
            str(seconds),
            "-i",
            str(source),
            *options,
            "-pix_fmt",
            "yuv420p",
            str(target),
        ],
        check=True,
    )
    return target


@pytest.fixture(scope="session")
def video_file(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """16 s de décors différents toutes les deux secondes, avec une mélodie."""
    folder = tmp_path_factory.mktemp("video")
    sound = to_file(melody(77, 16), folder / "son.wav")
    rng = np.random.default_rng(5)
    import cv2

    frames = b"".join(
        cv2.resize(
            rng.integers(0, 255, (5, 8, 3), np.uint8), (320, 180), interpolation=cv2.INTER_CUBIC
        ).tobytes()
        * 24
        for _ in range(8)
    )
    target = folder / "video.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "320x180",
            "-r",
            "12",
            "-i",
            "-",
            "-i",
            str(sound),
            "-pix_fmt",
            "yuv420p",
            "-shortest",
            str(target),
        ],
        input=frames,
        check=True,
    )
    return target
