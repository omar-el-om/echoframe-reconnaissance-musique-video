"""Vérifie une installation en marche : envoie deux extraits abîmés et contrôle les réponses.

    python scripts/check_api.py data/demo/catalog

N'utilise que la bibliothèque standard, FFmpeg et curl.
"""

import argparse
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

START_S = 8
EXTRACTS = {
    "music": ("extrait.mp3", ["-c:a", "libmp3lame", "-b:a", "48k"]),
    "video": ("extrait.mp4", ["-an", "-vf", "crop=trunc(ih*9/32)*2:ih", "-crf", "30"]),
}


def identify(api: str, clip: Path) -> dict:
    command = ["curl", "-fsS", "-F", f"file=@{clip}", f"{api}/v1/identify"]
    job = json.loads(subprocess.run(command, check=True, capture_output=True).stdout)["job_id"]
    for _ in range(60):
        with urllib.request.urlopen(f"{api}/v1/jobs/{job}", timeout=10) as response:
            state = json.load(response)
        if state["status"] == "failed":
            raise SystemExit(f"Échec de la recherche : {state['error']}")
        if state["status"] == "done":
            return state["result"]
        time.sleep(0.5)
    raise SystemExit("La recherche ne se termine pas.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--api", default="http://localhost:8000")
    args = parser.parse_args()
    manifest = json.loads((args.folder / "manifest.json").read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        for kind, (name, options) in EXTRACTS.items():
            item = next(m for m in manifest if m["kind"] == kind)
            clip = Path(tmp) / name
            source = ["-ss", str(START_S), "-t", "6", "-i", str(args.folder / item["file"])]
            subprocess.run(["ffmpeg", "-y", "-v", "error", *source, *options, clip], check=True)
            match = identify(args.api, clip)[kind]
            if match is None or match["title"] != item["title"]:
                raise SystemExit(f"{item['title']} non reconnu : {match}")
            if abs(match["position_s"] - START_S) > 1:
                raise SystemExit(f"Mauvais instant : {match['position_s']} s")
            print(f"Reconnu : {match['title']}, à {match['position_s']} s")


if __name__ == "__main__":
    main()
