"""Automatic QA for a rendered video."""
from __future__ import annotations

import json
import re

from .util import run, probe


def qa_video(path: str, meta: dict, fmt: str, cfg: dict) -> dict:
    checks = {}
    info = probe(path)
    dur = float(info["format"]["duration"])
    vs = [s for s in info["streams"] if s.get("codec_type") == "video"]
    aus = [s for s in info["streams"] if s.get("codec_type") == "audio"]
    lo, hi = cfg.get("qa_duration", [40, 70])
    checks["duration"] = {"ok": lo <= dur <= hi, "value": round(dur, 2)}
    # every FINAL video is a 4K master: Shorts/Reels 2160x3840 vertical, wide (YouTube) 3840x2160.
    # (26 Nov: wanting 2160x3840 for wide too failed every YouTube video on resolution.)
    want = (2160, 3840) if fmt == "shorts" else (3840, 2160)
    got = (vs[0]["width"], vs[0]["height"]) if vs else (0, 0)
    checks["resolution"] = {"ok": got == want, "value": f"{got[0]}x{got[1]}", "want": f"{want[0]}x{want[1]}"}
    checks["min_1080p"] = {"ok": bool(vs) and min(got) >= 1080, "value": f"{got[0]}x{got[1]}"}
    # audio present and not silent
    mv = -99.0
    if aus:
        r = run(["ffmpeg", "-v", "info", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"], check=False)
        m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
        mv = float(m.group(1)) if m else -99.0
    checks["audio"] = {"ok": bool(aus) and mv > -35, "mean_db": mv}
    # black frames anywhere but the ending (cut to black on the beat)
    r = run(["ffmpeg", "-v", "info", "-i", path, "-vf", "blackdetect=d=0.25:pix_th=0.06", "-an", "-f", "null", "-"],
            check=False)
    blacks = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)]
    mid_black = [b for b in blacks if b[1] < dur - 1.2]
    checks["black_frames"] = {"ok": not mid_black, "mid_video": mid_black[:5],
                              "ending_black": any(b[1] >= dur - 0.2 for b in blacks)}
    # captions: inside the safe area (picture area between letterbox bars, 2.5% side margin), no face overlap
    W, H = meta.get("res", [2560, 1440])
    bar = meta.get("letterbox_bar", 0)
    bad, face = [], []
    for c in meta.get("caption_boxes", []):
        x, y, w, h = c["box"]
        if x < W * 0.02 or x + w > W * 0.98 or y < bar or y + h > H - bar:
            bad.append(c["text"])
        if c.get("overlap_px", 0) > 0:      # Dec 4: a caption NEVER sits on a face (was: up to 2% allowed)
            face.append(c["text"])
    checks["captions_safe_area"] = {"ok": not bad, "outside": bad[:5], "count": len(meta.get("caption_boxes", []))}
    checks["captions_clear_of_faces"] = {"ok": not face, "covering": face[:5]}
    # captions only during dialogue segments (never song lyrics over montage)
    dl = [(s["t0"], s["t1"]) for s in meta.get("segment_times", []) if s["kind"] == "dialogue"]
    stray = [c["text"] for c in meta.get("caption_boxes", [])
             if not any(a - 0.05 <= c["t0"] and c["t1"] <= b + 0.05 for a, b in dl)]
    checks["captions_only_in_dialogue"] = {"ok": not stray, "stray": stray[:5]}
    checks["no_name_pops"] = {"ok": not any(s.get("name") for s in meta.get("segments", []))}
    bad_q = quality_problems(meta, int(cfg.get("dialogue_min_words") or 6))
    checks["real_spoken_lines_sfx_song"] = {"ok": not bad_q, "problems": bad_q[:8]}
    if meta.get("layout") == "story":
        from .story_edit import story_problems
        bad_s = story_problems(meta)
        checks["story_structure"] = {"ok": not bad_s, "problems": bad_s[:8]}
    try:
        from .song_quality import ringtone_like
        tone, score = ringtone_like(path, max(0.0, dur - 8.0), 8.0)
    except Exception as ex:          # analysis unavailable: do not fail the video on the tool itself
        tone, score = False, f"n/a ({type(ex).__name__})"
    checks["ending_not_ringtone"] = {"ok": not tone, "score": score}
    return {"pass": all(c["ok"] for c in checks.values()), "checks": checks}



MAX_WORD_GAP_S = 3.0


def quality_problems(meta: dict, min_words: int = 6) -> list[str]:
    """Dec 4 (ported from riyio-edits eec72d8, the How to Train Your Dragon video): fail a video whose dialogue
    scene is word fragments (too few words, long pauses between them), that has extra booms / whooshes or a sound
    effect over speech, or whose song is a meme / ringtone-like track. Pure function of the render meta."""
    bad = []
    speech = meta.get("dialogue_speech") or []
    for i, d in enumerate(speech):
        if d.get("words") is None:
            continue
        if int(d["words"]) < min_words:
            bad.append(f"dialogue {i + 1} has only {d['words']} spoken word(s) (not a real line)")
        if float(d.get("max_gap_s") or 0) > MAX_WORD_GAP_S + 0.25:
            bad.append(f"dialogue {i + 1} has {d['max_gap_s']}s without speech between its words")
    sfx = meta.get("sfx_events") or []
    hits = [e for e in sfx if e.get("kind") in ("hit", "boom", "impact")]
    whooshes = [e for e in sfx if e.get("kind") == "whoosh"]
    others = [e for e in sfx if e not in hits and e not in whooshes]
    if len(hits) > 1:
        bad.append(f"{len(hits)} hit / boom SFX (only the last punch may have one)")
    first_end = speech[0]["t1"] if speech else None
    if len(whooshes) > 1 or any(first_end is None or abs(float(e.get("t", 0)) - first_end) > 1.0 for e in whooshes):
        bad.append("whoosh SFX outside the change after the first conversation")
    if others:
        bad.append(f"extra sound effects: {[e.get('kind') for e in others][:5]}")
    spans = [tuple(sp) for d in speech for sp in d.get("spans") or []]
    # the drop hit lands ON the punch word by design (riyio); a whoosh must never sound over a spoken word
    tol = 0.017      # half a frame, as riyio's sfx_inside_speech / story_edit.sfx_events
    over = [e for e in whooshes if any(float(e.get("t", 0)) < b - tol and
                                       float(e.get("t", 0)) + float(e.get("len", 0.45)) > a + tol for a, b in spans)]
    if over:
        bad.append(f"SFX over spoken words at {[round(float(e.get('t', 0)), 2) for e in over][:5]}s")
    if int(meta.get("montage_source_audio") or 0) > 0:
        bad.append("source sound under the montage (extra booms / noises over the song)")
    if meta.get("song_meme") or meta.get("song_ringtone"):
        bad.append(f"song {meta.get('song_title') or ''} is a meme / ringtone-like track".replace("  ", " "))
    return bad
