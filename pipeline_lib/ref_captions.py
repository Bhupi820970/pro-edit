"""Reference captions for pro-edit (BiBi Dec 8 2026, t633u; Dec 9: its own 6 styles, not the Skywalker ones, ref_caption_styles.py).

One short phrase at a time, centred around the middle of the picture and never on a face; the STYLE CHANGES EVERY
LINE (all 6 before a repeat, never twice in a row); words appear as they are spoken (a quick fade-in, letters typed
for the digital looks); the key word gets its accent colour + glow; the phrase fades out. Drawn with PIL into the
same caption events vicestyle composites (f0, f1, img, x, y)."""
from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import ref_caption_styles as RS

FADE_IN_FR = 3            # a new word fades in over ~0.1 s
FADE_OUT_FR = 5           # the phrase fades out over ~0.16 s
FACE_GROW = 0.12


def _rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _word_sprite(it: dict, scale_px: float, n_letters: int | None = None, alpha: float = 1.0,
                 glitch: bool = False, scan: bool = False) -> Image.Image:
    """One styled word: glow (two blurred layers in the glow colour), soft shadow, text, italic shear, fx."""
    f = RS.font(it["f"], int(it["size"] * scale_px), it["wt"])
    t = it["t"] if n_letters is None else it["t"][:max(0, n_letters)]
    size = int(it["size"] * scale_px)
    m = int(size * 0.55)
    w = int(f.getlength(it["t"])) + 2 * m + int(size * 0.3)
    h = int(size * 1.35) + 2 * m
    col, glow = _rgb(it["c"]), _rgb(it["g"])
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((m, m), t, font=f, fill=255)
    if scan:                                            # scanline letters (reference "KILLED THAT FROM ME!")
        lines = Image.new("L", (w, h), 255)
        d = ImageDraw.Draw(lines)
        step = max(3, size // 14)
        for y in range(0, h, step):
            d.line([(0, y), (w, y)], fill=95)
        mask = ImageChops.multiply(mask, lines)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if it.get("box"):                                   # keyword in a rounded colour box (P04 amber box)
        bb = mask.getbbox()
        if bb:
            pd = max(4, int(size * 0.2))
            bx = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(bx).rounded_rectangle((bb[0] - pd, bb[1] - pd, bb[2] + pd, bb[3] + pd),
                                                 radius=max(4, int(size * 0.22)), fill=_rgb(it["box"]) + (255,))
            out.alpha_composite(bx)
    gs = float(it.get("gs", 1.0))
    cap = 200 if "gs" in it else 255                    # new styles: glow never washes the word out
    for rad, a in ((size * 0.30, 0.85), (size * 0.12, 0.9)):
        if it.get("box"):
            break
        g = mask.filter(ImageFilter.GaussianBlur(rad)).point(lambda v, a=a: min(cap, int(v * 2.2 * a * gs)))
        out.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (w, h), c) for c in glow], g)))
    sh = mask.filter(ImageFilter.GaussianBlur(max(1, size * 0.05))).point(lambda v: int(v * 0.55))
    out.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (w, h), 0)] * 3, sh)), (0, max(1, size // 30)))
    if glitch:                                          # RGB split on the key word (reference "BACK!")
        dx = max(2, size // 22)
        for c, off in (((255, 40, 60), -dx), ((40, 230, 255), dx)):
            lay = Image.merge("RGBA", (*[Image.new("L", (w, h), v) for v in c], mask.point(lambda v: int(v * 0.7))))
            out.alpha_composite(lay, (max(0, off), 0)) if off > 0 else out.alpha_composite(lay.crop((-off, 0, w, h)), (0, 0))
    if it.get("grad"):                                  # vertical gradient fill (P01 chrome, P06 sunset)
        c1, c2 = _rgb(it["grad"][0]), _rgb(it["grad"][1])
        bb = mask.getbbox() or (0, 0, w, h)
        ys = [min(1.0, max(0.0, (y - bb[1]) / max(1, bb[3] - bb[1]))) for y in range(h)]
        chans = []
        for i in range(3):
            col_i = Image.new("L", (1, h))
            col_i.putdata([int(c1[i] + (c2[i] - c1[i]) * t) for t in ys])
            chans.append(col_i.resize((w, h)))
        out.alpha_composite(Image.merge("RGBA", (*chans, mask)))
    else:
        out.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (w, h), c) for c in col], mask)))
    if it.get("italic"):
        k = 0.2
        out = out.transform((w, h), Image.AFFINE, (1, k, -k * h / 2, 0, 1, 0), Image.BICUBIC)   # lean, centred
    if it.get("dim"):
        alpha *= 0.5
    if alpha < 0.999:
        a = out.getchannel("A").point(lambda v: int(v * max(0.0, alpha)))
        out.putalpha(a)
    return out


def render_phrase(lines: list[dict], bw: int, bh: int, pad: int, style: dict, t: float, scale_px: float = 1.0,
                  fade: float = 1.0) -> Image.Image:
    """The phrase block at output time t: spoken words on (fading in), later words not drawn yet."""
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    y = pad
    for ln in lines:
        x = (bw - ln["w"]) / 2
        for wi, it in enumerate(ln["words"]):
            ww = RS._wwidth(it)
            first = it.get("first", False)
            on = t >= it["s"] - 0.04 or first
            if on:
                a = 1.0 if first else min(1.0, max(0.0, (t - (it["s"] - 0.04)) / (FADE_IN_FR / 30.0)))
                nl = None
                if style["reveal"] == "letters":
                    dur = max(0.12, it["e"] - it["s"])
                    nl = len(it["t"]) if first and t < it["s"] else \
                        max(1, math.ceil(len(it["t"]) * min(1.0, max(0.0, (t - it["s"] + 0.04) / dur))))
                sp = _word_sprite(it, scale_px, nl, a * fade, glitch=style["fx"] == "glitch",
                                  scan=style["fx"] == "scan")
                m = int(it["size"] * scale_px * 0.55)
                img.alpha_composite(sp, (max(0, int(x) - m), max(0, int(y + (ln["h"] - it["size"] * 1.18) / 2) - m)))
            x += ww + ln["sp"]
        y += ln["h"] + 8
    return img


def _overlap(a, b) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return float(w * h) if w > 0 and h > 0 else 0.0


def _px_faces(faces: list[tuple], W: int, H: int) -> list[tuple]:
    out = []
    for x0, y0, x1, y1 in faces:
        fw, fh = (x1 - x0) * W, (y1 - y0) * H
        out.append((x0 * W - fw * (0.25 + FACE_GROW), y0 * H - fh * (0.25 + FACE_GROW),
                    fw * (1.5 + 2 * FACE_GROW), fh * (1.5 + 2 * FACE_GROW)))
    return out


def plan_events(chunks: list[tuple], faces_for, W: int, H: int, fps: int, seed: str) -> list[dict]:
    """chunks: [(seg_key, words [{raw, s, e}], s, e)] on the output timeline; faces_for(f0, f1) -> relative face
    boxes (x0, y0, x1, y1). Returns vicestyle caption events (first step pops in, the rest are reveal sub-steps)."""
    seq = RS.sequence(len(chunks), seed)
    scale = min(W, H) / 1080.0
    lay = {"plate_x": 0, "plate_y": 0, "plate_w": W, "plate_h": H}
    events, lock = [], {}
    for ci, (key, ch, s, e) in enumerate(chunks):
        st = RS.STYLES[seq[ci]]
        f0, f1 = int(round(s * fps)), int(round(e * fps))
        if f1 - f0 < 4:
            continue
        faces = _px_faces(faces_for(f0, f1), W, H)
        words = [{"word": w["raw"], "s": w["s"], "e": w["e"]} for w in ch]
        got = None
        for only_lock in ((True, False) if key in lock else (False,)):
            for k in (1.0, 0.9, 0.8, 0.72):
                items = RS.items_for(words, st, k * scale)
                if not items:
                    break
                lines, bw, bh, pad = RS.layout(items, st, W * RS.MAX_LINE_FRAC - 60 * scale)
                spots = RS.centre_spots(lay, bw, bh)
                if only_lock:
                    spots = [min(spots, key=lambda q: abs(q[1] + bh / 2 - lock[key]))]
                for x, y in spots:
                    if all(_overlap((x, y, bw, bh), f) == 0 for f in faces):
                        got = (x, y, bw, bh, lines, pad)
                        break
                if got:
                    break
            if got:
                break
        if got is None:
            # centre blocked by faces (two-shot): try beside the speakers with a narrower block
            for k in (1.0, 0.9, 0.8, 0.72, 0.62):
                items = RS.items_for(words, st, k * scale)
                if not items:
                    break
                lines, bw, bh, pad = RS.layout(items, st, W * 0.40)
                for x, y in RS.side_spots(lay, bw, bh):
                    if all(_overlap((x, y, bw, bh), f) == 0 for f in faces):
                        got = (x, y, bw, bh, lines, pad)
                        break
                if got:
                    break
        if got is None:
            continue                     # no face-free spot: no caption (a caption never sits on a face)
        x, y, bw, bh, lines, pad = got
        lock.setdefault(key, y + bh / 2)
        lines[0]["words"][0]["first"] = True
        # reveal steps: every word start (+ fade-in frames), every typed letter, then the fade-out
        cuts = {f0, max(f0 + 1, f1 - FADE_OUT_FR)}
        for ln in lines:
            for it in ln["words"]:
                a = int(round((it["s"] - 0.04) * fps))
                for d in range(FADE_IN_FR):
                    cuts.add(a + d)
                if st["reveal"] == "letters":
                    for j in range(1, len(it["t"]) + 1):
                        cuts.add(int(round((it["s"] + (it["e"] - it["s"]) * j / len(it["t"])) * fps)))
        for d in range(1, FADE_OUT_FR):
            cuts.add(f1 - FADE_OUT_FR + d)
        cuts = sorted(c for c in cuts if f0 <= c < f1)
        text = " ".join(it["t"] for ln in lines for it in ln["words"])
        for j, a in enumerate(cuts):
            b = cuts[j + 1] if j + 1 < len(cuts) else f1
            fade = 1.0 if a < f1 - FADE_OUT_FR else max(0.0, (f1 - a) / FADE_OUT_FR)
            img = render_phrase(lines, bw, bh, pad, st, a / fps, scale, fade)
            ev = {"f0": a, "f1": b, "img": img, "x": int(x), "y": int(y), "pop": j == 0,
                  "anim": "pop" if j == 0 else "none", "zone": "centre", "overlap_px": 0, "text": text,
                  "style": st["id"]}
            if j:
                ev.update(sub=True, reveal=True)
            events.append(ev)
    return events
