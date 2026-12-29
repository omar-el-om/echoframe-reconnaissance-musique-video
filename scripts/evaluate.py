"""Mesure la précision et la vitesse du moteur sur des extraits abîmés.

    python scripts/evaluate.py data/demo --report docs/resultats-demo.md

Chaque extrait est pris au hasard puis dégradé (bruit, compression, recadrage).
Des médias absents du catalogue mesurent les fausses reconnaissances.
"""

import argparse
import json
import logging
import random
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import db
from app.config import get_settings
from app.engine import Engine
from app.media import probe

NOISE = "anoisesrc=color=pink:amplitude=1:sample_rate=22050:seed=7"


def audio_case(
    volume: float | None = None, codec: tuple[str, ...] = ("-c:a", "pcm_s16le"), ext: str = "wav"
) -> dict:
    return {"kind": "music", "ext": ext, "noise": volume, "codec": codec}


CASES = {
    "Musique, extrait propre": audio_case(),
    "Musique, MP3 32 kbit/s": audio_case(codec=("-c:a", "libmp3lame", "-b:a", "32k"), ext="mp3"),
    "Musique, bruit modéré (10 dB)": audio_case(10),
    "Musique, bruit fort (0 dB)": audio_case(0),
    "Vidéo muette, extrait propre": {"kind": "video", "vf": "null", "crf": 23},
    "Vidéo muette, très compressée (240p)": {"kind": "video", "vf": "scale=426:240", "crf": 38},
    "Vidéo muette, recadrée à 80 %": {"kind": "video", "vf": "crop=iw*0.8:ih*0.8", "crf": 28},
    "Vidéo muette, recadrée à 85 %": {"kind": "video", "vf": "crop=iw*0.85:ih*0.85", "crf": 28},
    "Vidéo muette, recadrée à 75 % hors du centre": {
        "kind": "video",
        "vf": "crop=iw*0.75:ih*0.75:iw*0.17:ih*0.08",
        "crf": 28,
    },
    "Vidéo muette, format reel 9:16": {
        "kind": "video",
        "vf": "crop=trunc(ih*9/32)*2:ih",
        "crf": 28,
    },
    "Vidéo muette, filtre de couleur": {
        "kind": "video",
        "vf": "eq=contrast=1.25:brightness=0.06:saturation=1.7",
        "crf": 28,
    },
    "Vidéo muette, bandes noires": {
        "kind": "video",
        "vf": "scale=540:304,pad=540:960:0:328:black",
        "crf": 28,
    },
}


def rms(path: Path, start: float, seconds: float) -> float:
    out = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-ss",
            str(start),
            "-t",
            str(seconds),
            "-i",
            str(path),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    line = next(x for x in out.stderr.splitlines() if "mean_volume" in x)
    return float(line.split("mean_volume:")[1].split("dB")[0])


NOISE_RMS: list[float] = []


def noise_rms() -> float:
    if not NOISE_RMS:
        out = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "info",
                "-f",
                "lavfi",
                "-t",
                "5",
                "-i",
                NOISE,
                "-af",
                "volumedetect",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        line = next(x for x in out.stderr.splitlines() if "mean_volume" in x)
        NOISE_RMS.append(float(line.split("mean_volume:")[1].split("dB")[0]))
    return NOISE_RMS[0]


def cut(source: Path, start: float, seconds: float, case: dict, folder: Path) -> Path:
    base = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{start:.3f}",
        "-t",
        str(seconds),
        "-i",
        str(source),
    ]
    if case["kind"] == "music":
        target = folder / f"extrait.{case['ext']}"
        if case["noise"] is not None:
            # Le bruit est réglé par rapport au niveau réel de l'extrait.
            gain = rms(source, start, seconds) - case["noise"] - noise_rms()
            base += [
                "-f",
                "lavfi",
                "-t",
                str(seconds),
                "-i",
                NOISE,
                "-filter_complex",
                f"[1:a]volume={gain:.2f}dB[n];[0:a][n]amix=inputs=2:normalize=0",
            ]
        base += list(case["codec"])
    else:
        target = folder / "extrait.mp4"
        base += [
            "-an",
            "-vf",
            case["vf"],
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            str(case["crf"]),
            "-pix_fmt",
            "yuv420p",
        ]
    subprocess.run([*base, str(target)], check=True)
    return target


def spaced(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seconds", type=float, default=6)
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    rng = random.Random(2027)
    settings = get_settings()
    pool = db.make_pool(settings.database_url, max_size=1)
    engine = Engine(pool, settings.max_query_seconds, settings.max_catalog_seconds)
    with pool.connection() as conn:
        by_title = {r["title"]: r["id"] for r in conn.execute("SELECT id, title FROM media")}
        stats = db.stats(conn)

    manifest = json.loads((args.folder / "catalog/manifest.json").read_text(encoding="utf-8"))
    known = defaultdict(list)
    for item in manifest:
        known[item["kind"]].append(
            (args.folder / "catalog" / item["file"], by_title[item["title"]])
        )
    unknown = {
        "music": sorted((args.folder / "unknown").glob("*.wav")),
        "video": sorted((args.folder / "unknown").glob("*.mp4")),
    }

    lines = [
        "| Situation | Trouvé | Bon instant (± 1 s) | Fausses reconnaissances | Temps médian |",
        "|---|---:|---:|---:|---:|",
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for name, case in CASES.items():
            kind = case["kind"]
            right = placed = wrong = 0
            times = []
            trials = [(rng.choice(known[kind]), True) for _ in range(args.trials)]
            trials += [((rng.choice(unknown[kind]), None), False) for _ in range(args.trials)]
            for (source, media_id), expected in trials:
                start = rng.uniform(0, probe(source).duration_s - args.seconds - 0.5)
                clip = cut(source, start, args.seconds, case, Path(tmp))
                result = engine.identify(clip)
                times.append(result["timings"]["total_ms"])
                match = result[kind]
                if match is None:
                    continue
                if expected and match["media_id"] == media_id:
                    right += 1
                    placed += abs(match["position_s"] - start) <= 1
                else:
                    wrong += 1
            n = args.trials
            line = (
                f"| {name} | {right}/{n} ({right / n:.0%}) | {placed}/{max(right, 1)} "
                f"| {wrong}/{2 * n} | {statistics.median(times):.0f} ms |"
            )
            print(line, flush=True)
            lines.append(line)
    pool.close()

    if args.report:
        args.report.write_text(
            "# Résultats mesurés\n\n"
            f"Extraits de {args.seconds:g} s. Catalogue : {stats['musics']} musiques et "
            f"{stats['videos']} vidéos, soit {spaced(stats['audio_fingerprints'])} empreintes "
            f"audio et {spaced(stats['video_fingerprints'])} empreintes vidéo.\n\n"
            + "\n".join(lines)
            + "\n\nMesure faite par `scripts/evaluate.py` sur le catalogue indiqué. "
            "Un autre catalogue donnera\nd'autres résultats.\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
