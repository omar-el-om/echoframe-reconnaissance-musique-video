"""Compare le vote en C++ et en NumPy : python scripts/benchmark_voting.py"""

import sys
import timeit
from functools import partial
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.audio.voting import vote_native, vote_numpy

rng = np.random.default_rng(1)
print("| Correspondances | NumPy | C++ | Gain |\n|---:|---:|---:|---:|")
for n in (1_000, 10_000, 100_000, 1_000_000):
    media = rng.integers(1, 5_000, n, dtype=np.int32)
    offset = rng.integers(-1_600, 60_000, n, dtype=np.int32)
    runs = max(3, 200_000 // n)
    slow, fast = (
        min(timeit.repeat(partial(f, media, offset), number=runs, repeat=3)) / runs * 1000
        for f in (vote_numpy, vote_native)
    )
    label = f"{n:,}".replace(",", " ")
    print(f"| {label} | {slow:.2f} ms | {fast:.2f} ms | x{slow / fast:.1f} |")
