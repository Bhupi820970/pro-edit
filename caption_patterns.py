"""15 caption patterns — all variations of the approved GTA code edit (`vice_style_code.mp4`).

Every pattern keeps the approved caption look: words BESIDE the speaker on the side away from
their face, alternating left/right when there is no face, never covering a face (mirrored /
nudged if they would), the same 80%->100% pop-in,
key words big + filler words small and white, every key word a different colour.

Only the placement rhythm, offsets, word grouping and size mix change between patterns:
  y      : vertical anchor per caption chunk, in face-heights from the face centre, cycled
           through the list (e.g. [0] = beside-mid, [-0.6] = beside-upper, [-0.6, 0, 0.6] = step down)
  gap    : horizontal distance from the face centre, in face-widths (approved = 0.9)
  nudge  : extra shift toward the frame centre (fraction of width)
  words  : max words per caption chunk (approved = 3)
  key/key_long/filler : text heights as a fraction of frame height (approved .098/.082/.052)
  no_face_y : vertical position (fraction of height) when nobody's face is visible
Dec 4: each pattern also carries its own riyio typography style (TYPO below: own font + letter treatment);
the key-word colours come from that style. R00 (riyio serif glow) is never defined or picked here.
"""
from __future__ import annotations

PINK = (255, 46, 196)          # exact pink from vice_style_code (vicestyle.NEON["pink"])
CYAN, YELLOW, PURPLE = (0, 238, 255), (255, 228, 40), (178, 92, 255)
ORANGE, LIME, GOLD = (255, 140, 0), (170, 255, 0), (255, 200, 40)
SKY, TEAL, CORAL = (100, 200, 255), (0, 222, 200), (255, 110, 90)

_P = [
    # id, name, y-rhythm, gap, nudge, words, (key, key_long, filler), palette, no_face_y
    ("P01", "Original beside-mid (approved)", [0.0], 0.9, 0.0, 3, (.098, .082, .052), [CYAN, PINK, YELLOW, PURPLE], .30),
    ("P02", "Beside-upper", [-0.65], 0.9, 0.0, 3, (.098, .082, .052), [PINK, CYAN, YELLOW, ORANGE], .22),
    ("P03", "Beside-lower", [0.75], 0.9, 0.0, 3, (.096, .080, .050), [YELLOW, PINK, CYAN, LIME], .45),
    ("P04", "Stepping down beside", [-0.6, 0.0, 0.6], 0.9, 0.0, 3, (.098, .082, .052), [CYAN, PINK, PURPLE, GOLD], .30),
    ("P05", "Stepping up beside", [0.6, 0.0, -0.6], 0.9, 0.0, 3, (.098, .082, .052), [PINK, TEAL, YELLOW, PURPLE], .30),
    ("P06", "Close + nudge to centre", [0.0], 0.75, 0.035, 3, (.094, .080, .050), [PINK, ORANGE, CYAN, YELLOW], .30),
    ("P07", "Far beside", [-0.2], 1.25, 0.0, 3, (.098, .082, .052), [PURPLE, PINK, CYAN, LIME], .28),
    ("P08", "2-word punch, mid", [0.0], 0.9, 0.0, 2, (.108, .090, .052), [PINK, YELLOW, SKY, ORANGE], .30),
    ("P09", "2-word upper", [-0.55], 0.95, 0.0, 2, (.104, .088, .050), [CYAN, PINK, GOLD, PURPLE], .24),
    ("P10", "Big keys, tiny fillers", [0.0], 0.9, 0.0, 3, (.116, .096, .042), [PINK, CYAN, YELLOW, PURPLE, ORANGE], .30),
    ("P11", "Even mix", [-0.1], 0.9, 0.0, 3, (.088, .078, .064), [PINK, LIME, CYAN, YELLOW], .30),
    ("P12", "Upper/lower tick-tock beside", [-0.55, 0.55], 0.9, 0.0, 3, (.098, .082, .052), [PINK, SKY, YELLOW, PURPLE], .30),
    ("P13", "Wave beside (up-mid-down-mid), 2 words", [-0.55, 0.0, 0.55, 0.0], 0.9, 0.0, 2, (.102, .086, .050), [ORANGE, PINK, CYAN, LIME], .30),
    ("P14", "Upper + nudge, bold keys", [-0.5], 0.8, 0.03, 3, (.106, .088, .050), [PINK, PURPLE, GOLD, CYAN, CORAL], .24),
    ("P15", "Lower far, 2 words", [0.6], 1.15, 0.0, 2, (.100, .084, .050), [TEAL, PINK, YELLOW, ORANGE], .42),
]
# 15 REAL typography styles, copied exactly from riyio-edits 0d8ba75 (BiBi Dec 4 t612u/t614u/t617u: "colour badl rha
# hai style nhi"). Every id has its own OFL font (assets/fonts) AND its own letter treatment, drawn by
# vicestyle.render_typo_block. Placement rhythm / offsets / word count still come from _P above (beside the speaker,
# never on a face). case: how the words are written; ls: letter spacing (em); kmul/fmul: key/filler size multipliers.
TYPO = {
    "P01": {"keys": [(250, 204, 21)], "name": "Heavy outline", "font": "archivo", "look": "outline", "case": "upper", "ls": 0.0},
    "P02": {"keys": [(255, 255, 255), (232, 196, 104)], "name": "Tall condensed", "font": "bebas", "look": "condensed", "case": "upper", "ls": 0.06, "kmul": 1.2, "fmul": 1.15},
    "P03": {"keys": [(236, 72, 153)], "name": "Rounded bubble", "font": "fredoka", "look": "rounded", "case": "lower", "ls": 0.0},
    "P04": {"keys": [(250, 204, 21)], "name": "Handwritten brush", "font": "caveat", "look": "hand", "case": "title", "ls": 0.0, "kmul": 1.15, "fmul": 1.15},
    "P05": {"keys": [(245, 236, 215)], "name": "Typewriter", "font": "courier", "look": "typewriter", "case": "lower", "ls": 0.0, "kmul": 0.8, "fmul": 0.95},
    "P06": {"keys": [(239, 68, 68)], "name": "Word pills", "font": "montserrat", "look": "pill", "case": "upper", "ls": 0.0, "kmul": 0.78, "fmul": 0.95},
    "P07": {"keys": [(52, 211, 153)], "name": "Karaoke", "font": "poppins", "look": "karaoke", "case": "upper", "ls": 0.0, "kmul": 0.85},
    "P08": {"keys": [(255, 255, 255)], "name": "Italic dramatic", "font": "barlow", "look": "italic", "case": "upper", "ls": 0.02, "kmul": 1.1},
    "P09": {"keys": [(147, 197, 253)], "name": "Thin modern", "font": "raleway", "look": "thin", "case": "lower", "ls": 0.16, "kmul": 0.8, "fmul": 0.95},
    "P10": {"keys": [(244, 63, 94)], "name": "Stacked punch", "font": "oswald", "look": "stack", "case": "upper", "ls": 0.0, "kmul": 1.35, "fmul": 0.75},
    "P11": {"keys": [(250, 204, 21)], "name": "Highlighter", "font": "rubik", "look": "marker", "case": "title", "ls": 0.0, "kmul": 0.85},
    "P12": {"keys": [(239, 68, 68)], "name": "Rough stamp", "font": "rubikdirt", "look": "stamp", "case": "upper", "ls": 0.04, "kmul": 0.85},
    "P13": {"keys": [(220, 38, 38)], "name": "Comic", "font": "bangers", "look": "comic", "case": "upper", "ls": 0.04, "kmul": 1.1},
    "P14": {"keys": [(34, 211, 238)], "name": "Neon tube", "font": "tiltneon", "look": "neon", "case": "lower", "ls": 0.02, "kmul": 0.95},
    "P15": {"keys": [(250, 204, 21)], "name": "Subtitle bar", "font": "inter", "look": "bar", "case": "sentence", "ls": 0.0, "kmul": 0.62, "fmul": 0.85},
}
LOOKS = sorted({t["look"] for t in TYPO.values()})
# classic = the old Anton+shadow renderer; no rotating style uses it any more (fanedit_stark keeps its own pattern)
PATTERNS = [{"id": i, "name": n, "y": y, "gap": g, "nudge": nu, "words": w, "key": k[0], "key_long": k[1],
             "filler": k[2], "keys": pal, "no_face_y": nf, "classic": False, **TYPO[i]}
            for i, n, y, g, nu, w, k, pal, nf in _P]
ROTATION = [p["id"] for p in PATTERNS]
BY_ID = {p["id"]: p for p in PATTERNS}
BY_ID["P00"] = BY_ID["original_gta"] = BY_ID["P01"]
assert len({p["font"] for p in PATTERNS}) == 15 and len({p["look"] for p in PATTERNS}) == 15   # 15 real styles
assert "R00" not in ROTATION


# BiBi Dec 8 2026 (t633u, John Wick / Vinland Saga reference): MANY styles in ONE video - the style changes every
# line (ref_caption_styles G01-G15: gold digital, cyan glow italic, yellow two-tone, red / cyan key word, scanline,
# glitch, glow rounded ...), centred, never on a face, words appear as they are spoken. This is the default
# (state.pick_pattern); P01-P15 (one style per video, beside the speaker) stay for PRO_REF_CAPTIONS=0.
REF = {"id": "REF", "name": "Reference mix: 15 styles, changing every line", "ref": True, "words": 4,
       "font": "montserrat", "look": "ref"}
BY_ID["REF"] = REF
ALLOWED = ROTATION + ["REF"]


def get(pid: str | None) -> dict:
    return BY_ID.get(pid or "P01", PATTERNS[0])

