"""Fabrique un catalogue de démonstration libre de droits.

Musiques et vidéos sont générées par calcul : aucun problème de droits
d'auteur, et tout le monde obtient exactement les mêmes fichiers.

    python scripts/make_demo_media.py --out data/demo
"""

import argparse
import json
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np

SR = 22_050
SCALES = {
    "majeur": [0, 2, 4, 5, 7, 9, 11],
    "mineur": [0, 2, 3, 5, 7, 8, 10],
    "pentatonique": [0, 3, 5, 7, 10],
}
NOTES = [
    "do",
    "ré bémol",
    "ré",
    "mi bémol",
    "mi",
    "fa",
    "sol bémol",
    "sol",
    "la bémol",
    "la",
    "si bémol",
    "si",
]


def tone(freq: float, seconds: float, harmonics: np.ndarray, decay: float) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    n = np.arange(1, len(harmonics) + 1)[:, None]
    wave_ = (harmonics[:, None] * np.sin(2 * np.pi * freq * n * t)).sum(0)
    return wave_ * np.exp(-decay * t) * np.minimum(1, t * 200)


def make_track(seed: int, seconds: float) -> tuple[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    scale_name = str(rng.choice(list(SCALES)))
    scale, root = SCALES[scale_name], int(rng.integers(0, 12))
    bpm = int(rng.integers(76, 168))
    beat = 60 / bpm
    out = np.zeros(int((seconds + 3) * SR))
    lead = rng.dirichlet(np.ones(6)) + 0.02
    bass = rng.dirichlet(np.ones(4)) + 0.05

    def put(sound: np.ndarray, at: float, gain: float) -> None:
        i = int(at * SR)
        if i < len(out):
            part = sound[: len(out) - i]
            out[i : i + len(part)] += gain * part

    at, step = 0.0, 0
    while at < seconds:
        degree = int(rng.integers(0, len(scale) * 2))
        midi = 60 + root + 12 * (degree // len(scale)) + scale[degree % len(scale)]
        length = float(rng.choice([0.5, 0.5, 1, 1, 2])) * beat
        if rng.random() > 0.12:
            put(tone(440 * 2 ** ((midi - 69) / 12), length * 1.4, lead, 3.0), at, 0.5)
        at += length
    for step in range(int(seconds / beat)):
        t = step * beat
        if step % 2 == 0:
            low = 36 + root + scale[int(rng.integers(0, len(scale)))]
            put(tone(440 * 2 ** ((low - 69) / 12), beat * 1.8, bass, 2.0), t, 0.6)
        noise = rng.normal(size=int(0.05 * SR)) * np.exp(-np.linspace(0, 8, int(0.05 * SR)))
        put(noise, t + beat / 2, 0.15)
    out = out[: int(seconds * SR)]
    return f"Étude n° {seed} en {NOTES[root]} {scale_name}", out / np.abs(out).max() * 0.8


def save_wav(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SR)
        file.writeframes((samples * 32767).astype("<i2").tobytes())


def make_video(path: Path, seed: int, seconds: float, sound: Path | None) -> None:
    """Suite de plans abstraits : un décor flou et des formes en mouvement."""
    rng = np.random.default_rng(10_000 + seed)
    w, h, fps = 640, 360, 24
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(fps),
        "-i",
        "-",
    ]
    if sound:
        cmd += ["-i", str(sound), "-shortest", "-c:a", "aac", "-b:a", "128k"]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "21",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    encoder = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert encoder.stdin
    left, background, shapes, start = 0, None, [], 0
    for i in range(int(seconds * fps)):
        if left == 0:
            left, start = int(rng.uniform(2, 4) * fps), i
            coarse = rng.integers(20, 236, size=(5, 8, 3), dtype=np.uint8)
            background = cv2.resize(coarse, (w, h), interpolation=cv2.INTER_CUBIC)
            shapes = [
                (
                    rng.uniform([0, 0], [w, h]),
                    rng.uniform(-70, 70, 2),
                    int(rng.integers(25, 90)),
                    rng.integers(0, 256, 3).tolist(),
                    bool(rng.random() < 0.5),
                )
                for _ in range(6)
            ]
        frame = background.copy()
        t = (i - start) / fps
        for pos, speed, size, color, is_circle in shapes:
            x, y = (pos + speed * t).astype(int).tolist()
            if is_circle:
                cv2.circle(frame, (x, y), size, color, -1, cv2.LINE_AA)
            else:
                half = size // 2
                cv2.rectangle(frame, (x - size, y - half), (x + size, y + half), color, -1)
        encoder.stdin.write(frame.tobytes())
        left -= 1
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError(f"FFmpeg a échoué pour {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/demo"))
    parser.add_argument("--music", type=int, default=40)
    parser.add_argument("--videos", type=int, default=16)
    parser.add_argument("--unknown", type=int, default=10, help="médias hors catalogue")
    parser.add_argument("--seconds", type=float, default=40)
    args = parser.parse_args()
    for name in ("catalog", "unknown"):
        (args.out / name).mkdir(parents=True, exist_ok=True)

    manifest = []
    for i in range(1, args.music + args.unknown + 1):
        known = i <= args.music
        title, samples = make_track(i, args.seconds)
        path = args.out / ("catalog" if known else "unknown") / f"musique-{i:03d}.wav"
        save_wav(path, samples)
        if known:
            manifest.append(
                {
                    "file": path.name,
                    "kind": "music",
                    "title": title,
                    "author": "Générateur EchoFrame",
                }
            )
    for i in range(1, args.videos + args.unknown + 1):
        known = i <= args.videos
        folder = args.out / ("catalog" if known else "unknown")
        # Une vidéo sur deux utilise une musique, comme un vrai reel.
        track = i if known else args.music + i - args.videos
        sound = folder / f"musique-{track:03d}.wav" if i % 2 else None
        path = folder / f"video-{i:03d}.mp4"
        make_video(path, i, args.seconds, sound)
        if known:
            manifest.append(
                {
                    "file": path.name,
                    "kind": "video",
                    "title": f"Séquence abstraite n° {i}",
                    "author": "Générateur EchoFrame",
                }
            )
    (args.out / "catalog" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{len(manifest)} médias créés dans {args.out / 'catalog'}")


if __name__ == "__main__":
    main()
