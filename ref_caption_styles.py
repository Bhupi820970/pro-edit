"""Reference caption styles (BiBi Dec 8 2026, t633u: "alg alg type k style ... kase words aa rhe kase bolne pr").

Studied from his reference Short (youtube.com/shorts/gXzy2YIxSFc, John Wick) and his 13 screenshots (Vinland Saga,
John Wick edits). What the reference does, and what this module reproduces:
  - ONE short phrase at a time (1-5 words, at most 2 lines), centred around the middle of the picture, never on a face.
  - The words appear AS THEY ARE SPOKEN (word-by-word fade-in on the word's start time); digital / scanline looks
    type the letters in. The phrase fades out at its end. No box, no pill, no hard drop shadow behind the words.
  - The STYLE CHANGES FROM LINE TO LINE inside one video: gold digital glow, cyan glow italic, yellow two-tone with a
    different second-line font, white + red key word, white + cyan key word, yellow italic key word + white caps,
    cyan/green scanline caps, green glow rounded, yellow glow rounded, red glitch key word, white glowing caps,
    gold key word over faded white words, purple-glow lowercase, soft cyan subtitle, warm beige glow.
  - The key word (the punch of the line) gets an accent colour and its own glow.
Fonts are OFL files in assets/fonts (Orbitron, Audiowide, Exo 2 italic, Rajdhani, Russo One are new).
No channel watermark, no end card, R00 (Playfair serif glow) is never used.
"""
from __future__ import annotations

import re
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "assets" / "fonts"
FONT_FILES = {
    "orbitron": "Orbitron-VF.ttf", "audiowide": "Audiowide-Regular.ttf", "exo2i": "Exo2-Italic-VF.ttf",
    "rajdhani": "Rajdhani-Bold.ttf", "russo": "RussoOne-Regular.ttf", "montserrat": "Montserrat-VF.ttf",
    "inter": "Inter-VF.ttf", "poppins": "Poppins-Black.ttf", "barlow": "BarlowCondensed-BlackItalic.ttf",
    "fredoka": "Fredoka-VF.ttf",
    "kanit_b": "Kanit-Bold.ttf", "kanit_bi": "Kanit-BlackItalic.ttf", "kanit_ebi": "Kanit-ExtraBoldItalic.ttf",
    "teko": "Teko-VariableFont_wght.ttf", "unbounded": "Unbounded-VariableFont_wght.ttf",
}
# variable-font weight used for measuring; SkyCaptions.tsx draws with the same CSS weight (event word "wt")
VAR_FONTS = {"orbitron", "exo2i", "montserrat", "inter", "fredoka", "teko", "unbounded"}

WHITE, GOLD, YELLOW, CYAN = (255, 255, 255), (250, 204, 21), (255, 226, 64), (34, 230, 255)
RED, GREEN, MINT, PURPLE = (239, 35, 60), (110, 255, 120), (110, 255, 210), (178, 92, 255)
ICE, BEIGE, AMBER = (175, 235, 255), (245, 225, 190), (255, 214, 90)
SILVER, VIOLET, PINK, SHADE = (235, 236, 242), (150, 60, 255), (255, 62, 165), (30, 0, 18)
ICE2, INK, AMBER2, LIME, LIMEG = (91, 216, 255), (15, 15, 15), (255, 176, 32), (182, 255, 59), (120, 200, 30)
SUN1, SUN2, DUSK = (255, 190, 70), (255, 60, 140), (90, 0, 40)

# BiBi Dec 9 2026 (t686u/t687u): pro-edit gets its OWN caption family, different from Skywalker - the 6 styles he
# approved from the sample sheet (pe_sheet2), changing line to line. Medium size, lower third, never on a face.
# id: name, font, weight, case, base colour, key colour, glow colour, italic, fx, reveal, size mul, key size mul,
#     glow strength, fill gradient (top, bottom) for "all"/"key" words, key box colour
#   fx: "" | "glitch" (RGB split on every word)
_S = [
    ("P01", "Chrome violet", "russo", 400, "upper", SILVER, WHITE, VIOLET, False, "", "word", 1.0, 1.15, 0.75,
     ("all", (255, 255, 255), (165, 170, 188)), None),
    ("P02", "Hot pink key", "kanit_bi", 900, "sentence", WHITE, PINK, SHADE, False, "", "word", 1.0, 1.1, 0.55,
     None, None),
    ("P03", "Ice outline", "unbounded", 700, "upper", WHITE, ICE2, ICE2, False, "", "word", 0.86, 1.0, 0.7,
     None, None),
    ("P04", "Amber box", "kanit_b", 700, "sentence", WHITE, INK, SHADE, False, "", "word", 1.0, 1.0, 0.5,
     None, AMBER2),
    ("P05", "Lime glitch", "teko", 700, "upper", LIME, WHITE, LIMEG, False, "glitch", "word", 1.45, 1.1, 0.6,
     None, None),
    ("P06", "Sunset gradient", "kanit_ebi", 800, "sentence", WHITE, SUN1, DUSK, False, "", "word", 0.95, 1.3, 0.55,
     ("key", SUN1, SUN2), None),
]
STYLES = {s[0]: {"id": s[0], "name": s[1], "font": s[2], "wt": s[3], "case": s[4], "color": s[5], "key": s[6],
                 "glow": s[7], "italic": s[8], "fx": s[9], "reveal": s[10], "mul": s[11], "kmul": s[12],
                 "gs": s[13], "grad": s[14], "box": s[15], "font2": None}
          for s in _S}
IDS = [s[0] for s in _S]
assert len(IDS) == 6 and len({(s["font"], s["color"], s["key"]) for s in STYLES.values()}) == 6

FILLER = set("""a an the to of and or but so is are am was were be been i you he she it we they me him her us them my
your his its our their this that these those in on at for with as by from up out do does did not no yes yeah oh uh um
huh hey just got get gonna gotta will would can could should there here what who how why when where if then than all
some kind i'm it's that's don't you're i'll we're""".split())
WORDS_PER_PHRASE = 4          # one short phrase at a time (reference: 1-5 words)
BASE_PX = 68                  # medium size on the 1080-wide frame (BiBi t686u: not too big)
MAX_LINE_FRAC = 0.66          # a line never wider than 66 % of the picture (two short lines, like the samples)
FADE_IN_S, FADE_OUT_S = 0.12, 0.16


def hexcol(c) -> str:
    return "#%02X%02X%02X" % tuple(c[:3])


def sequence(n: int, seed: str = "") -> list[str]:
    """Per-line style ids: all styles used before any repeats, never the same style on two lines in a row."""
    order = sorted(IDS, key=lambda s: zlib.crc32(f"{seed}:{s}".encode()))
    out: list[str] = []
    rnd = 0
    while len(out) < n:
        cyc = order if rnd == 0 else sorted(IDS, key=lambda s: zlib.crc32(f"{seed}:{rnd}:{s}".encode()))
        if out and cyc[0] == out[-1]:
            cyc = cyc[1:] + cyc[:1]
        out += cyc
        rnd += 1
    return out[:n]


def _base(t: str) -> str:
    return re.sub(r"[^a-z']", "", t.lower())


def key_index(words: list[str], style: dict) -> int | None:
    """The punch word of the phrase: last non-filler word ."""
    keys = [i for i, w in enumerate(words) if _base(w) and _base(w) not in FILLER and len(_base(w)) > 2]
    if not keys:
        keys = [i for i, w in enumerate(words) if _base(w)]
    if not keys:
        return None
    return keys[-1]


def apply_case(t: str, case: str, first: bool) -> str:
    if case == "upper":
        return t.upper()
    if case == "lower":
        return t.lower()
    low = t.lower()
    if low == "i" or low.startswith("i'"):
        return "I" + low[1:]
    return (low[:1].upper() + low[1:]) if first else low


_FC: dict = {}


def font(key: str, size: int, wt: int | None = None):
    from PIL import ImageFont
    k = (key, int(size), wt if key in VAR_FONTS else None)
    if k not in _FC:
        f = ImageFont.truetype(str(FONT_DIR / FONT_FILES[key]), max(8, int(size)))
        if key in VAR_FONTS and wt:
            try:
                axes = f.get_variation_axes()
                f.set_variation_by_axes([wt if i == 0 else a.get("default", 0) for i, a in enumerate(axes)])
            except Exception:
                pass
        _FC[k] = f
    return _FC[k]


def items_for(words: list[dict], style: dict, scale: float = 1.0) -> list[dict]:
    """words: [{word, s, e}] -> styled word items {t, c, g, f, wt, size, s, e, key, dim, italic}."""
    raw = [str(w.get("word") or "").strip() for w in words]
    ki = key_index(raw, style)
    n = len([r for r in raw if r])
    size = int(BASE_PX * style["mul"] * scale * ({1: 1.3, 2: 1.15, 3: 1.05}.get(n, 1.0)))
    out = []
    for i, (w, r) in enumerate(zip(words, raw)):
        if not r:
            continue
        is_key = i == ki
        gr = style.get("grad")
        out.append({"t": apply_case(r, style["case"], first=not out), "s": float(w["s"]), "e": float(w["e"]),
                    "c": hexcol(style["key"] if is_key else style["color"]),
                    "g": hexcol(style["glow"]),
                    "f": style["font"], "wt": style["wt"], "italic": bool(style["italic"]), "key": is_key,
                    "dim": False, "gs": float(style.get("gs") or 1.0),
                    "grad": [hexcol(gr[1]), hexcol(gr[2])] if gr and (gr[0] == "all" or is_key) else None,
                    "box": hexcol(style["box"]) if style.get("box") and is_key else None,
                    "size": int(size * (float(style.get("kmul") or 1.0) if is_key else 1.0))})
    return out


def _wwidth(it: dict) -> float:
    f = font(it["f"], it["size"], it["wt"])
    return float(f.getlength(it["t"])) + (0.12 * it["size"] if it.get("italic") else 0.0)


def _gap(it: dict) -> float:
    """Space after/before a word: condensed Teko and boxed key words need a little more air."""
    return it["size"] * (0.28 + (0.12 if it["f"] == "teko" else 0.0) + (0.22 if it.get("box") else 0.0))


def layout(items: list[dict], style: dict, max_w: float):
    """Lines of the phrase. Any line wider than max_w wraps. Returns (lines, w, h, pad)."""
    its = [dict(x) for x in items]
    lines, cur, cw = [], [], 0.0
    for it in its:
        ww = _wwidth(it)
        sp = max(_gap(it), _gap(cur[-1])) if cur else 0.0
        if cur and (cw + sp + ww > max_w or (it.get("line2") and not cur[-1].get("line2"))):
            lines.append(cur)
            cur, cw = [], 0.0
        cur.append(it)
        cw += (sp if len(cur) > 1 else 0.0) + ww
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        ws = [_wwidth(it) for it in ln]
        sp = int(max(_gap(it) for it in ln))
        h = max(int(it["size"] * 1.18) for it in ln)
        out.append({"words": ln, "w": int(sum(ws) + sp * (len(ln) - 1)), "h": h, "sp": sp})
    pad = 30
    bw = max(l["w"] for l in out) + 2 * pad
    bh = sum(l["h"] for l in out) + 8 * (len(out) - 1) + 2 * pad
    return out, int(bw), int(bh), pad


def side_spots(lay: dict, bw: int, bh: int) -> list[tuple[int, int]]:
    """BiBi Dec 9 (Stranger Things two-shot lost 8 of 10 lines): when every centred spot touches a face,
    put the line beside the speakers (left/right of the picture), same heights, never on a face."""
    px, py, pw, ph = int(lay["plate_x"]), int(lay["plate_y"]), int(lay["plate_w"]), int(lay["plate_h"])
    m = int(0.03 * pw)
    xs = [px + m, px + pw - m - bw, int(px + pw * 0.25 - bw / 2), int(px + pw * 0.75 - bw / 2)]
    xs = [min(max(x, px + m), px + pw - m - bw) for x in xs]
    out = []
    for fy in (0.76, 0.70, 0.82, 0.64, 0.58, 0.52, 0.44, 0.36, 0.28, 0.20, 0.12):
        y = int(py + ph * fy - bh / 2)
        y = min(max(y, py + int(0.03 * ph)), py + int(ph * 0.81) - bh)
        for x in xs:
            if (x, y) not in out:
                out.append((x, y))
    return out


def centre_spots(lay: dict, bw: int, bh: int) -> list[tuple[int, int]]:
    """Centred x; y around the middle of the picture first (reference), then a little higher / lower."""
    px, py, pw, ph = int(lay["plate_x"]), int(lay["plate_y"]), int(lay["plate_w"]), int(lay["plate_h"])
    x = int(px + (pw - bw) / 2)
    m = int(0.03 * ph)
    out = []
    # BiBi t686u: lower third first (like the approved sample sheet), then up/down, never on a face
    for fy in (0.76, 0.70, 0.82, 0.64, 0.58, 0.52, 0.44, 0.36, 0.28, 0.20):
        y = int(py + ph * fy - bh / 2)
        y = min(max(y, py + m), py + int(ph * 0.81) - bh)   # stays above the Vice Cartel glass logo
        if (x, y) not in out:
            out.append((x, y))
    return out
