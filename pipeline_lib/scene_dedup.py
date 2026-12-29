"""Scene-level de-dup for the box fetcher (owner rule 2 Dec 2026).

The used-clips ledger only blocks the same *upload id*. A different channel re-uploading the same movie
scene got through as "new". Here every downloaded clip gets 64-bit dHash fingerprints of its sampled frames
(the frames overlay_check already reads, no extra decoding). A new clip is a duplicate when at least half of
its frames (and >= MIN_MATCH frames) are within MAX_BITS of frames of ONE earlier clip, pool or used.
Other scenes of the same movie/series look different, so they still pass.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

MAX_BITS = 6
MIN_MATCH = 4
SHARE = 0.5


def dhash(frame: np.ndarray) -> int:
    """frame: 2-D gray float/uint8 array."""
    h, w = frame.shape[:2]
    ys = np.linspace(0, h, 9, dtype=int)
    xs = np.linspace(0, w, 10, dtype=int)
    small = np.array([[frame[ys[i]:ys[i + 1], xs[j]:xs[j + 1]].mean() for j in range(9)] for i in range(8)])
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int(sum(1 << i for i, b in enumerate(bits) if b))


def hashes(frames: list | None) -> list[int]:
    out = []
    for f in frames or []:
        if f is None or float(np.std(f)) < 6:   # flat / near-black frames match everything
            continue
        out.append(dhash(f))
    return out


def _close(a: int, b: int) -> bool:
    return bin(a ^ b).count("1") <= MAX_BITS


def find_duplicate(new: list[int], db: dict, exclude: str = "") -> tuple[str, float] | None:
    if len(new) < MIN_MATCH:
        return None
    best = None
    for cid, rec in db.items():
        if cid == exclude:
            continue
        old = [int(x) for x in (rec.get("h") if isinstance(rec, dict) else rec) or []]
        if not old:
            continue
        hit = sum(1 for a in new if any(_close(a, b) for b in old))
        share = hit / len(new)
        if hit >= MIN_MATCH and share >= SHARE and (best is None or share > best[1]):
            best = (cid, share)
    return best


def load(path: Path) -> dict:
    try:
        d = json.loads(Path(path).read_text())
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save(path: Path, db: dict) -> None:
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps(db, separators=(",", ":")))
    tmp.replace(path)
