"""15 REAL riyio typography styles on pro-edit (BiBi Dec 4 t617u/t622u; riyio-edits 0d8ba75).
Not colour swaps: every rotating style has its own OFL font and its own letter treatment, never R00,
never on a face, strict no-repeat rotation unchanged."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import caption_patterns as CP  # noqa: E402
import typo_render as TR  # noqa: E402
import vicestyle as V  # noqa: E402

RIYIO = {  # riyio-edits pipeline_lib/captions.py TYPO (id: font, look, case)
    "P01": ("archivo", "outline", "upper"), "P02": ("bebas", "condensed", "upper"), "P03": ("fredoka", "rounded", "lower"),
    "P04": ("caveat", "hand", "title"), "P05": ("courier", "typewriter", "lower"), "P06": ("montserrat", "pill", "upper"),
    "P07": ("poppins", "karaoke", "upper"), "P08": ("barlow", "italic", "upper"), "P09": ("raleway", "thin", "lower"),
    "P10": ("oswald", "stack", "upper"), "P11": ("rubik", "marker", "title"), "P12": ("rubikdirt", "stamp", "upper"),
    "P13": ("bangers", "comic", "upper"), "P14": ("tiltneon", "neon", "lower"), "P15": ("inter", "bar", "sentence"),
}
WS = [{"raw": w, "s": i * .3, "e": i * .3 + .25} for i, w in enumerate(["whatever", "doesn't", "kill", "you"])]


def test_the_exact_riyio_15_and_never_r00():
    assert CP.ROTATION == [f"P{i:02d}" for i in range(1, 16)] and "R00" not in CP.ROTATION
    for p in CP.PATTERNS:
        assert (p["font"], p["look"], p["case"]) == RIYIO[p["id"]], p["id"]
        assert not p["classic"]                                   # nobody falls back to colour-only Anton
    assert CP.get("R00")["id"] == "P01"


def test_every_font_is_bundled_with_its_licence():
    for p in CP.PATTERNS:
        assert TR.font_file(p["font"]).exists(), p["font"]
    assert len(list((ROOT / "assets" / "fonts").glob("OFL-*.txt"))) >= 15


def test_every_style_really_draws_differently():
    imgs = {}
    for p in CP.PATTERNS:
        items, _ = V.style_items(WS, p, 1440, 0)
        img = V.render_block(items, "", "left", pat=p, H=1440)
        a = np.asarray(img.convert("RGBA"))
        assert a[..., 3].max() > 0, p["id"]
        imgs[p["id"]] = img.convert("L").resize((64, 64))
    ids = list(imgs)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            d = np.abs(np.asarray(imgs[ids[i]], float) - np.asarray(imgs[ids[j]], float)).mean()
            assert d > 2, (ids[i], ids[j])


def test_case_and_stack_punch():
    assert TR.apply_case("WHATEVER", "lower") == "whatever" and TR.apply_case("KILL", "title") == "Kill"
    assert TR.apply_case("YOU", "sentence", first=True) == "You" and TR.apply_case("YOU", "sentence") == "you"
    items, _ = V.style_items(WS, CP.get("P10"), 1440, 0)
    assert sum(1 for it in items if not it[3]) == 1                 # stacked punch: exactly ONE giant word
    items, _ = V.style_items(WS, CP.get("P15"), 600, 0)      # same check as riyio's test (size_h 600)
    assert len(TR.layout_lines(items, "inter", "bar", 0.0, 1.0)) <= 2           # subtitle bar flows the words


def test_reveal_steps_keep_size_and_spot():
    for pid in ("P05", "P07", "P01"):
        p = CP.get(pid)
        items, _ = V.style_items(WS, p, 1440, 0)
        img = V.render_block(items, "", "left", pat=p, H=1440)
        ev = {"f0": 0, "f1": 40, "img": img, "x": 100, "y": 200, "pop": True, "anim": "pop", "zone": "beside",
              "overlap_px": 0, "text": "x"}
        out = V.reveal_events(ev, WS, items, p, 1440, "", "left")
        assert len(out) >= 4 and out[0]["anim"] == "pop" and all(e.get("sub") for e in out[1:])
        assert all(e["img"].size == img.size and (e["x"], e["y"]) == (100, 200) for e in out)
        assert out[0]["f0"] == 0 and out[-1]["f1"] == 40
        assert all(a["f1"] == b["f0"] for a, b in zip(out, out[1:]))    # no gap, no overlap between steps
