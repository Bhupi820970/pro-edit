"""The 15 riyio typography styles drawn with PIL (pro-edit has no Remotion).

Exact port of riyio-edits 0d8ba75 (remotion/src/JuraijEdit.tsx lookStyle/blockStyle/blockTilt and
pipeline_lib/captions.py apply_case/layout_block/style_items): same OFL fonts, same weights, same case,
letter spacing, colours, outlines, shadows, glows, pills, highlighter band, stamp frame, comic bubble,
subtitle bar, karaoke highlight, typewriter typing, one giant stacked punch word.
Pixel constants from riyio are for its 1350-px-high picture and are scaled by S = H/1350 here (H = the height
of the picture the captions are drawn on), so every style keeps riyio's proportions.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
FONTS = {"archivo": "ArchivoBlack-Regular.ttf", "bebas": "BebasNeue-Regular.ttf", "fredoka": "Fredoka-VF.ttf",
         "caveat": "CaveatBrush-Regular.ttf", "courier": "CourierPrime-Bold.ttf", "montserrat": "Montserrat-VF.ttf",
         "poppins": "Poppins-Black.ttf", "barlow": "BarlowCondensed-BlackItalic.ttf", "raleway": "Raleway-VF.ttf",
         "oswald": "Oswald-VF.ttf", "rubik": "Rubik-VF.ttf", "rubikdirt": "RubikDirt-Regular.ttf",
         "bangers": "Bangers-Regular.ttf", "tiltneon": "TiltNeon-VF.ttf", "inter": "Inter-VF.ttf"}
# variable-font axes (same weights riyio's Remotion CSS uses)
FONT_AXES = {"fredoka": [700, 100], "montserrat": [800], "raleway": [300], "oswald": [700],
             "rubik": [800], "inter": [32, 600], "tiltneon": [0, 0]}
FLOW_WORDS = {"bar": 3, "pill": 2, "karaoke": 2, "typewriter": 2, "thin": 2, "comic": 2}
FLOW_MAX_W = 400              # px on a 1080 frame
WORD_EXTRA = {"pill": 0.56, "marker": 0.2, "outline": 0.18, "comic": 0.12, "italic": 0.2, "karaoke": 0.16}
BLOCK_PAD = {"pill": 24, "bar": 30, "stamp": 30, "neon": 44, "hand": 30, "comic": 40, "italic": 30}

# riyio SIZE_LIMITS (px on its 1350-px picture), scaled by H/1350: keeps riyio's text size on pro-edit frames
SIZE_LIMITS = {"filler": (34, 60), "key": (52, 96), "punch": (64, 112)}

_CACHE: dict = {}


def clamp_size(px: float, kind: str, H: int) -> int:
    lo, hi = SIZE_LIMITS[kind]
    k = H / 1350.0
    return int(min(max(px, lo * k), hi * k))


def font_file(name: str) -> Path:
    return FONT_DIR / FONTS[name]


def _font(name: str, size: int, axes: list | None = None):
    key = (name, size, tuple(axes or ()))
    if key not in _CACHE:
        f = ImageFont.truetype(str(font_file(name)), max(8, int(size)))
        ax = axes if axes is not None else FONT_AXES.get(name)
        if ax:
            try:
                f.set_variation_by_axes(list(ax))
            except Exception:
                pass
        _CACHE[key] = f
    return _CACHE[key]


def apply_case(t: str, case: str, first: bool = False) -> str:
    """clean_word gives CAPS; each typography style writes the words its own way (riyio apply_case)."""
    if case == "lower":
        return t.lower()
    if case == "title":
        return t[:1] + t[1:].lower()
    if case == "sentence":
        return (t[:1] + t[1:].lower()) if first else (t if t == "I" or t.startswith("I'") else t.lower())
    return t


def _hex(c) -> tuple:
    return tuple(c[:3]) if not isinstance(c, str) else tuple(int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ word sprites
def _text_sprite(text: str, f, fill, ls_px: float, stroke: int = 0, stroke_fill=(0, 0, 0, 255), m: int = 0):
    """Draw one word (letter-spaced) on its own transparent canvas. Returns (img, baseline_y, advance_w)."""
    asc, desc = f.getmetrics()
    chars = list(text)
    adv = [f.getlength(ch) for ch in chars]
    width = sum(adv) + ls_px * max(0, len(chars) - 1)
    W = int(math.ceil(width)) + 2 * (m + stroke) + 4
    H = asc + desc + 2 * (m + stroke) + 4
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, y = m + stroke + 2, m + stroke + 2
    fill = tuple(fill) if len(fill) == 4 else tuple(fill) + (255,)
    for ch, a in zip(chars, adv):
        d.text((x, y), ch, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        x += a + ls_px
    return img, y + asc, width


def _shadow(src: Image.Image, dx: int, dy: int, blur: float, rgba) -> Image.Image:
    a = src.getchannel("A")
    if blur > 0:
        a = a.filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", src.size, tuple(rgba[:3]) + (0,))
    out.putalpha(a.point(lambda v: int(v * rgba[3] / 255)))
    canvas = Image.new("RGBA", src.size, (0, 0, 0, 0))
    canvas.alpha_composite(out, (max(0, dx), max(0, dy)), (max(0, -dx), max(0, -dy)))
    return canvas


def _stack(*layers):
    base = layers[0]
    for l in layers[1:]:
        base = Image.alpha_composite(base, l)
    return base


def word_image(look: str, t: str, size: int, color, small: bool, font: str, ls: float, wi: int, S: float,
               active: bool = False, spoken: bool = True):
    """One word with its look's treatment (JuraijEdit.tsx lookStyle). Returns (img, baseline_y, footprint_w)."""
    z = size
    c = (255, 255, 255) if small else _hex(color)
    axes = [400] if (look == "stack" and small) else None
    f = _font(font, z, axes)
    lsp = ls * z
    m = int(z * 0.6) + 6            # room for shadows / glows / pills
    if look == "outline":
        img, base, w = _text_sprite(t, f, c, lsp, stroke=round(z / 8), m=m)
    elif look == "condensed":
        spr, base, w = _text_sprite(t, f, (237, 237, 237) if small else c, lsp, m=m)
        img = _stack(_shadow(spr, 0, int(4 * S), 14 * S / 2, (0, 0, 0, 230)), _shadow(spr, 0, 0, 1, (0, 0, 0, 230)), spr)
    elif look == "rounded":
        sc = (236, 72, 153) if small else _hex(color)
        spr, base, w = _text_sprite(t, f, (255, 255, 255), lsp, stroke=round(z / 6), stroke_fill=sc + (255,), m=m)
        img = _stack(_shadow(spr, 0, int(5 * S), 0, (0, 0, 0, 140)), spr)
    elif look == "hand":
        spr, base, w = _text_sprite(t, f, c, lsp, m=m)
        img = _stack(_shadow(spr, int(2 * S), int(3 * S), 0, (0, 0, 0, 217)), spr)
        img = img.rotate(-(3 if wi % 2 else -4), resample=Image.BICUBIC, center=(img.width / 2, base))
    elif look == "typewriter":
        spr, base, w = _text_sprite(t, f, (245, 236, 215), lsp, m=m)
        img = _stack(_shadow(spr, 0, int(2 * S), 6 * S / 2, (0, 0, 0, 242)), _shadow(spr, 0, 0, 1, (0, 0, 0, 255)), spr)
    elif look == "pill":
        txt = (17, 17, 17) if small else (255, 255, 255)
        bg = (255, 255, 255) if small else _hex(color)
        spr, base, w = _text_sprite(t, f, txt, lsp, m=m)
        px, py = round(z * 0.28), round(z * 0.12)
        asc, desc = f.getmetrics()
        x0, y0 = m + 2 - px, base - asc - py
        pill = Image.new("RGBA", spr.size, (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle((x0, y0, x0 + w + 2 * px, base + desc + py), radius=z, fill=bg + (255,))
        img = _stack(_shadow(pill, 0, int(4 * S), 12 * S / 2, (0, 0, 0, 128)), pill, spr)
        w = w + 2 * px
    elif look == "karaoke":
        col = c if active else (255, 255, 255, 255) if spoken else (255, 255, 255, 97)
        spr, base, w = _text_sprite(t, f, col if len(col) == 4 else col + (255,), lsp, stroke=round(z / 14), m=m,
                                    stroke_fill=(0, 0, 0, 255 if (active or spoken) else 97))
        img = spr
        if active:
            nw, nh = int(img.width * 1.12), int(img.height * 1.12)
            big = img.resize((nw, nh), Image.LANCZOS)
            img = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
            img.alpha_composite(big)
            # keep the baseline: scale around the centre, then crop back to the original box
            cx, cy = (nw - spr.width) // 2, (nh - spr.height) // 2
            img = img.crop((cx, cy, cx + spr.width, cy + spr.height))
    elif look == "italic":
        spr, base, w = _text_sprite(t, f, c, lsp, m=m)
        img = _stack(_shadow(spr, int(10 * S), int(10 * S), 0, (220, 38, 38, 230)), _shadow(spr, int(4 * S), int(4 * S), 0, (0, 0, 0, 255)), spr)
    elif look == "thin":
        spr, base, w = _text_sprite(t, f, c, lsp, m=m)
        img = _stack(_shadow(spr, 0, int(2 * S), 10 * S / 2, (0, 0, 0, 242)), spr)
    elif look == "stack":
        if small:
            spr, base, w = _text_sprite(t, f, (255, 255, 255), lsp, m=m)
            img = _stack(_shadow(spr, 0, int(2 * S), 6 * S / 2, (0, 0, 0, 242)), spr)
        else:
            spr, base, w = _text_sprite(t, f, c, -0.01 * z, m=m)
            img = _stack(_shadow(spr, 0, int(6 * S), 0, (0, 0, 0, 217)), spr)
    elif look == "marker":
        if small:
            spr, base, w = _text_sprite(t, f, (255, 255, 255), lsp, m=m)
            img = _stack(_shadow(spr, 0, int(3 * S), 8 * S / 2, (0, 0, 0, 242)), spr)
        else:
            spr, base, w = _text_sprite(t, f, (17, 17, 17), lsp, m=m)
            asc, desc = f.getmetrics()
            top, h = base - asc, asc + desc
            px = round(z * 0.1)
            band = Image.new("RGBA", spr.size, (0, 0, 0, 0))
            ImageDraw.Draw(band).rectangle((m + 2 - px, top + 0.32 * h, m + 2 + w + px, top + 0.92 * h), fill=_hex(color) + (255,))
            img = _stack(band, spr)
            w = w + 2 * px
    elif look == "stamp":
        spr, base, w = _text_sprite(t, f, (239, 68, 68), lsp, m=m)
        img = _stack(_shadow(spr, 0, 0, 1, (0, 0, 0, 153)), spr)
    elif look == "comic":
        spr, base, w = _text_sprite(t, f, (17, 17, 17) if small else c, lsp, m=m)
        img = spr.rotate(-(4 if wi % 2 else -4), resample=Image.BICUBIC, center=(spr.width / 2, base))
    elif look == "neon":
        g = (236, 72, 153) if small else _hex(color)
        spr, base, w = _text_sprite(t, f, (255, 255, 255), lsp, m=m)
        img = _stack(_shadow(spr, 0, 0, 44 * S / 2, g + (255,)), _shadow(spr, 0, 0, 22 * S / 2, g + (255,)),
                     _shadow(spr, 0, 0, 10 * S / 2, g + (255,)), _shadow(spr, 0, 0, 4 * S / 2, (255, 255, 255, 255)), spr)
    elif look == "bar":
        img, base, w = _text_sprite(t, f, c, lsp, m=m)
    else:
        raise ValueError(f"unknown look {look}")
    return img, base, w, m + 2


# ------------------------------------------------------------------ block
def layout_lines(items: list[tuple], font: str, look: str, ls: float, S: float) -> list[list[int]]:
    """riyio layout_block line breaking: flowed looks put up to N words per narrow line, the others put
    consecutive small words on one line and every big word on its own line."""
    per = FLOW_WORDS.get(look, 0)
    lines, cur, cur_small, flow_w = [], [], None, 0.0
    for i, (t, c, s, small) in enumerate(items):
        if per:
            f = _font(font, s)
            ww = f.getlength(t) + ls * s * len(t) + (WORD_EXTRA.get(look, 0) + 0.25) * s
            if cur and (len(cur) >= per or flow_w + ww > FLOW_MAX_W * S):
                lines.append(cur)
                cur, flow_w = [], 0.0
            cur.append(i)
            flow_w += ww
            continue
        if cur and (not small or not cur_small):
            lines.append(cur)
            cur = []
        cur.append(i)
        cur_small = small
    if cur:
        lines.append(cur)
    return lines


def render_typo_block(items: list[tuple], pat: dict, align: str, S: float = 1.0, visible: int | None = None,
                      active: int | None = None, partial: tuple | None = None) -> Image.Image:
    """items: (text, rgb, size, small) already cased/sized by style_items. visible: only the first N words drawn
    (word-by-word reveal = lip sync; karaoke always shows the whole line dim). active: index of the word being
    said now. partial: (word_index, n_letters) for the typewriter typing. The block size never depends on
    visible/active, so every reveal step sits in exactly the same place."""
    look, font, ls = pat["look"], pat["font"], pat.get("ls", 0.0)
    lines = layout_lines(items, font, look, ls, S)
    sprites = {}
    for li, ln in enumerate(lines):
        for wi, i in enumerate(ln):
            t, c, s, small = items[i]
            shown = visible is None or i < visible or look == "karaoke"
            if not shown:
                sprites[i] = None
                continue
            tt = t
            if look == "typewriter" and partial and partial[0] == i:
                tt = t[:max(1, partial[1])]
            sp = word_image(look, tt, s, c, small, font, ls, wi + li * 3, S,
                            active=(active == i), spoken=(visible is None or i < visible))
            if look == "typewriter" and active == i:         # blinking block cursor while the word is typed
                img, base, w, ox = sp
                f = _font(font, s)
                asc, _ = f.getmetrics()
                cw = f.getlength(t[:len(tt)])
                d = ImageDraw.Draw(img)
                d.rectangle((ox + cw + 0.06 * s, base - asc * 0.78, ox + cw + 0.06 * s + 0.32 * s, base + 0.08 * s),
                            fill=(245, 236, 215, 255))
            sprites[i] = sp
    # geometry from the full (all-visible) words so size never changes between steps
    geo = []
    for ln in lines:
        ws, asc_max, desc_max = [], 0, 0
        for i in ln:
            t, c, s, small = items[i]
            f = _font(font, s, [400] if (look == "stack" and small) else None)
            a, dsc = f.getmetrics()
            asc_max, desc_max = max(asc_max, a), max(desc_max, dsc)
            w = f.getlength(t) + ls * s * max(0, len(t) - 1) + WORD_EXTRA.get(look, 0) * s
            ws.append(w)
        sp = int(max(items[i][2] for i in ln) * 0.25)
        geo.append((ws, sum(ws) + sp * (len(ln) - 1), asc_max, desc_max, sp))
    pad = int(round(BLOCK_PAD.get(look, 24) * S))
    gap = int(round(6 * S))
    bw = int(max(g[1] for g in geo)) + 2 * pad
    bh = int(sum(g[2] + g[3] for g in geo) + gap * (len(geo) - 1)) + 2 * pad
    M = int(max(it[2] for it in items) * 0.7) + 10       # outer room for glows / rotated words / shadows
    out = Image.new("RGBA", (bw + 2 * M, bh + 2 * M), (0, 0, 0, 0))
    bx0, by0 = M, M
    d = ImageDraw.Draw(out)
    if look == "bar":
        d.rounded_rectangle((bx0, by0, bx0 + bw, by0 + bh), radius=int(10 * S), fill=(0, 0, 0, 184))
    elif look == "comic":
        r = int(min(bw, bh) * 0.46)
        sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((bx0 + 8 * S, by0 + 8 * S, bx0 + bw + 8 * S, by0 + bh + 8 * S), radius=r, fill=(17, 17, 17, 255))
        out.alpha_composite(sh)
        d = ImageDraw.Draw(out)
        d.rounded_rectangle((bx0, by0, bx0 + bw, by0 + bh), radius=r, fill=(255, 255, 255, 255),
                            outline=(17, 17, 17, 255), width=max(2, int(6 * S)))
    elif look == "stamp":
        d.rounded_rectangle((bx0, by0, bx0 + bw, by0 + bh), radius=int(6 * S), outline=(239, 68, 68, 230), width=max(2, int(6 * S)))
        o = int(4 * S) + max(2, int(6 * S))
        d.rectangle((bx0 - o, by0 - o, bx0 + bw + o, by0 + bh + o), outline=(239, 68, 68, 128), width=max(1, int(2 * S)))
    y = by0 + pad
    for ln, (ws, lw, asc_max, desc_max, sp) in zip(lines, geo):
        if align == "left":
            x = bx0 + pad
        elif align == "right":
            x = bx0 + bw - pad - lw
        else:
            x = bx0 + (bw - lw) / 2
        base_y = y + asc_max
        for i, w in zip(ln, ws):
            spr = sprites.get(i)
            if spr is not None:
                img, base, _, ox = spr
                extra = WORD_EXTRA.get(look, 0) * items[i][2] / 2
                out.alpha_composite(img, (int(x + extra - ox), int(base_y - base)))
            x += w + sp
        y += asc_max + desc_max + gap
    tilt = -5 if look == "stamp" else -2 if look == "hand" else 0
    if tilt:
        out = out.rotate(-tilt, resample=Image.BICUBIC, expand=False)
    return out


def style_items(ch: list[dict], pat: dict, H: int, color_i: int, clean_word, filler: set):
    """riyio style_items for pro-edit: case per style, filler small + white, key words in the style's colour,
    sizes x kmul/fmul; stack keeps exactly ONE giant word (the last key word)."""
    items = []
    for w in ch:
        t = clean_word(w["raw"])
        base = re.sub(r"[^a-z']", "", t.lower())
        if not t:
            continue
        t = apply_case(t, pat.get("case", "upper"), first=not items)
        if base in filler or len(base) <= 2:
            items.append([t, (255, 255, 255), clamp_size(H * pat["filler"] * pat.get("fmul", 1.0), "filler", H), True])
        else:
            col = tuple(pat["keys"][color_i % len(pat["keys"])])
            color_i += 1
            items.append([t, col, clamp_size(H * (pat["key"] if len(base) <= 8 else pat["key_long"]) * pat.get("kmul", 1.0),
                                             "punch" if pat.get("look") == "stack" else "key", H), False])
    if pat.get("look") == "stack":
        keys = [it for it in items if not it[3]]
        big = keys[-1] if keys else None
        for it in keys:
            if it is not big:
                it[1], it[2], it[3] = (255, 255, 255), clamp_size(H * pat["filler"] * pat.get("fmul", 1.0), "filler", H), True
    return [tuple(it) for it in items], color_i
