"""Riyio story edit for pro-edit (Vice Cartel), ported Dec 4 from riyio-edits main eec72d8 (BiBi t615u: the whole
riyio video system, not only the quality rules).

The video STARTS on a conversation (no action / hook montage before it):
  conversation 1 -> white flash + whoosh, new place -> conversation 2 (only when really found) -> the music drop lands
  on the punch word of the LAST conversation (one hit SFX) -> 9-10 s beat-cut flashback of the title's lead (no
  dialogue, no captions) -> end (BiBi Dec 8 2026: 1-2 conversations, 9-10 s flashback). No end card, no MADE BY. One song = one mood.
1 conversation is fine when only 1 is found; a second one is never invented and one sitting is never split in two.
Timeline maths (beat_unit ... plan_story_timeline) are riyio's pipeline_lib/style.py, unchanged.
"""
from __future__ import annotations

import os

# BiBi Dec 8 2026 (t633u): every video is dialogue first, then the 9-10 s lead flashback. Only games, sports and
# live-music edits (no story conversations to tell) may still be the beat-cut song montage.
# BiBi Dec 9 2026 (t687u): the old song-only beat montage is gone everywhere - games too must be dialogue-first.
SONG_ONLY_CATEGORIES: tuple = ()


def story_only() -> bool:
    return os.environ.get("PRO_STORY_ONLY", "1").strip() != "0"


def montage_allowed(category: str | None, cfg: dict | None = None) -> bool:
    """May this category fall back to the old beat-cut montage when no real conversation is found?"""
    return False                    # BiBi t686u/t687u: never - no story = no video (the clip goes back to the pool)


def old_order(v: dict) -> bool:
    """An unposted render in the old order (beat-cut montage / pre-story layout, talk in the middle of action) of a
    category that must be dialogue-first. Never posted; posted videos are history and are not judged here."""
    if not story_only():
        return False
    if (v.get("category") or "") in SONG_ONLY_CATEGORIES:
        return False
    return v.get("layout") != "story"


# ---------------------------------------------------------------- riyio story timeline (pipeline_lib/style.py)
CONV_MIN, CONV_MAX = 1, 2       # BiBi Dec 8 (t633u): 1-2 separate conversations, never invented
OUTRO_TARGET_S = 9.1            # BiBi Dec 8/9: strong dialogue first, then a ~9 s flashback of the lead at the end
OUTRO_MIN_S, OUTRO_MAX_S = 7.0, 11.0   # it may end early (>= 7 s) rather than repeat a look-alike shot
FLASH_CUT_S = (1.2, 1.4)        # every flashback shot 1.2-1.4 s (snapped to a beat inside that window when one exists)
DIALOGUE_MIN_S = 8.0
TIMELINE_MIN_S, TIMELINE_MAX_S = DIALOGUE_MIN_S + OUTRO_MIN_S, 59.0
END_PAT = [1, 1, 2, 1]
MIN_CUT_S = 0.35
# riyio pipeline_lib/story.py
CONV_MIN_S = 3.0
CONV_MAX_S = 25.0
LAST_MAX_S = 30.0
MAX_SPEECH_GAP_S = 3.0        # riyio dialogue_guard: a longer pause ends one continuous conversation
INTRO_SKIP_S = 15.0           # never start before 15s in a clip longer than 60s (intros / subscribe cards)
OUTRO_SKIP_S = 20.0           # never use a clip's last 20s (end screens)
LEAD_IN_S = 0.25              # picture starts just before the first word
TAIL_S, LAST_TAIL_S = 0.6, 1.0
THIRD_MAX_TOTAL_S = 46.0      # a third conversation only when the three still fit a short (with the montage)
# riyio run_v2 / JuraijEdit SFX + flashes
WHOOSH_LEAD_S = 0.2           # whoosh starts 6 frames before the scene-change flash ...
WHOOSH_LEN_S = 0.47           # ... and lasts 14 frames
SCENE_FLASH = (0.85, 4)       # peak opacity, frames (conversation 1 -> 2)
DROP_FLASH = (0.6, 2)         # soft flash on the drop


def beat_unit(ibi: float) -> int:
    return 1 if ibi >= 0.42 else 2


def median_ibi(beats: list[float], default: float = 0.5) -> float:
    bs = sorted(beats)
    d = sorted(bs[i + 1] - bs[i] for i in range(len(bs) - 1) if bs[i + 1] - bs[i] > 0.15)
    ibi = d[len(d) // 2] if d else default
    return min(max(ibi, 0.25), 1.5)


def subdivide_slow(beats: list[float], slow: float = 0.75) -> list[float]:
    sb = sorted(beats)
    if len(sb) < 4 or median_ibi(sb) <= slow:
        return sb
    mids = [(sb[i] + sb[i + 1]) / 2 for i in range(len(sb) - 1)]
    return sorted(sb + mids)


def beat_cuts(grid: list[float], start: float, end: float, pattern: list[int], unit: int,
              flurry: int = 0) -> list[tuple[float, str]]:
    g = sorted(b for b in grid if start + 0.05 < b < end + 8.0)
    ibi = median_ibi(g) if len(g) > 2 else 0.5
    while not g or g[-1] < end + 2 * ibi:
        g.append((g[-1] if g else start) + ibi)
    g = [start] + g
    out, k, n, t = [], 0, 0, start
    while t < end - 1e-3:
        steps = unit if n < flurry else pattern[(n - flurry) % len(pattern)] * unit
        k2 = min(len(g) - 1, k + steps)
        d = g[k2] - t
        if d < MIN_CUT_S:
            k2 = min(len(g) - 1, k2 + 1)
            d = g[k2] - t
        if end - (t + d) < MIN_CUT_S:
            d = end - t
        if d <= 1e-3:
            break
        out.append((round(d, 3), "flurry" if n < flurry else "beat"))
        t += d
        k = k2
        n += 1
    return out


def flash_cuts(grid: list[float], start: float, end: float) -> list[tuple[float, str]]:
    """Fixed-length flashback cuts, each 1.2-1.4 s: the flashback is split evenly (~1.3 s a shot) and every cut
    point moves onto a song beat within 0.1 s when that keeps both neighbouring shots inside 1.2-1.4 s."""
    lo, hi = FLASH_CUT_S
    span = end - start
    if span <= 1e-3:
        return []
    n = max(1, round(span / 1.3))
    while n > 1 and span / n < lo:
        n -= 1
    while span / n > hi:
        n += 1
    pts = [start + span * i / n for i in range(n + 1)]
    g = sorted(grid)
    for i in range(1, n):
        near = [b for b in g if abs(b - pts[i]) <= 0.1]
        if near:
            b = min(near, key=lambda x: abs(x - pts[i]))
            if lo <= b - pts[i - 1] <= hi and lo <= pts[i + 1] - b <= hi:
                pts[i] = b
    return [(round(pts[i + 1] - pts[i], 3), "flash") for i in range(n)]


def plan_story_timeline(song_beats: list[float], song_drop: float, song_len: float, conv_lens: list[float],
                        punch_rel: float) -> dict:
    """riyio style.plan_story_timeline: conversation 1 at video 0, back to back, the last conversation's punch word
    (punch_rel s into it) is the drop, then a ~6s beat-cut montage. Raises ValueError for a broken plan."""
    lens = [float(x) for x in conv_lens]
    if not (CONV_MIN <= len(lens) <= CONV_MAX):
        raise ValueError(f"{len(lens)} conversation(s): the story edit needs {CONV_MIN}-{CONV_MAX}")
    if any(x <= 0.5 for x in lens):
        raise ValueError("empty conversation")
    if lens[-1] <= punch_rel:
        raise ValueError("punch must be inside the last conversation")
    sb = subdivide_slow(sorted(b for b in song_beats if b >= 0))
    ibi = median_ibi(sb)
    unit = beat_unit(ibi)
    starts, acc = [], 0.0
    for x in lens:
        starts.append(round(acc, 3))
        acc += x
    D_end = acc
    if D_end < DIALOGUE_MIN_S:
        raise ValueError(f"conversations only {D_end:.1f}s together (need {DIALOGUE_MIN_S:.0f}s)")
    if D_end + OUTRO_MIN_S > TIMELINE_MAX_S - 0.3:
        raise ValueError(f"conversations {D_end:.1f}s too long for {TIMELINE_MAX_S:.0f}s")
    outro = min(OUTRO_TARGET_S, TIMELINE_MAX_S - 0.3 - D_end)
    P = starts[-1] + punch_rel
    total = D_end + outro
    cands = [b for b in sb if b >= max(song_drop - 1e-3, P)] + [b for b in sb if P <= b < song_drop - 1e-3]
    drop_b = None
    for b in cands:
        if b - P + total <= song_len - 0.2:
            drop_b = b
            break
    if drop_b is None:
        raise ValueError("song too short for this timeline")
    S = drop_b - P
    grid = [b - S for b in sb if b - S > -1e-3]
    outro_cuts = flash_cuts(grid, D_end, total)
    return {"ibi": round(ibi, 4), "unit": unit, "intro_s": 0.0, "intro_cuts": [],
            "conversation_starts_s": starts, "conversation_lens_s": [round(x, 3) for x in lens],
            "flash_s": starts[1:2], "hard_cut_s": starts[2:],
            "dialogue_start_s": 0.0, "dialogue_end_s": round(D_end, 3), "drop_s": round(P, 3),
            "outro_s": round(outro, 3), "total_s": round(total, 3),
            "song_start": round(S, 3), "song_drop_beat": round(drop_b, 3), "outro_cuts": outro_cuts,
            "end_card": False}


# ---------------------------------------------------------------- conversations
def speech_runs(words: list[dict], max_gap: float = MAX_SPEECH_GAP_S) -> list[list[dict]]:
    """Words ({w, s, e, p}) split into continuous speech runs at every pause > max_gap seconds."""
    runs: list[list[dict]] = []
    for w in sorted(words, key=lambda x: x["s"]):
        if runs and w["s"] - runs[-1][-1]["e"] <= max_gap:
            runs[-1].append(w)
        else:
            runs.append([w])
    return runs


def _trim(run: list[dict], max_s: float) -> list[dict]:
    """Keep the run whole when it fits, else its first max_s seconds ending on a sentence (whisper segment) end."""
    if run[-1]["e"] - run[0]["s"] <= max_s:
        return run
    keep = [w for w in run if w["e"] - run[0]["s"] <= max_s]
    ends = [i for i in range(len(keep) - 1) if keep[i].get("seg") != keep[i + 1].get("seg")]
    return keep[: ends[-1] + 1] if ends and ends[-1] >= 3 else keep


def conversation_candidates(src: str, words: list[dict], dur: float, min_words: int) -> list[dict]:
    """Every continuous run of real spoken lines in one clip, as a conversation window."""
    lo = INTRO_SKIP_S if dur > 60 else 0.0
    hi = dur - OUTRO_SKIP_S if dur > 60 else dur
    ws = [w for w in words if w["s"] >= lo and w["e"] <= hi]
    out = []
    for run in speech_runs(ws):
        run = _trim(run, LAST_MAX_S)
        if len(run) < min_words:
            continue
        s, e = run[0]["s"], run[-1]["e"]
        if e - s < CONV_MIN_S:
            continue
        p = sum(float(w.get("p", 1.0)) for w in run) / len(run)
        out.append({"src": src, "s": s, "e": e, "nw": len(run), "p": p, "min_words": min_words,
                    "spans": [(w["s"], w["e"]) for w in run], "words": run,
                    "text": " ".join(str(w.get("w", "")) for w in run),
                    "score": len(run) * p * (1 + 0.02 * min(e - s, 20.0))})
    return out


def choose_conversations(cands: list[dict], is_real, same_sitting, taken=None) -> list[dict]:
    """1-3 separate real conversations in different places: best first, never two of one sitting, a third only
    when really found and the three still fit. Never invents one. Returned in story order (best one last, so the
    drop lands on the strongest punch)."""
    taken = taken or []
    chosen: list[dict] = []
    for c in sorted(cands, key=lambda c: -c["score"]):
        if len(chosen) >= CONV_MAX:
            break
        n = len(chosen)
        ln = min(c["e"] - c["s"], CONV_MAX_S if n < 2 else LAST_MAX_S) + LEAD_IN_S + LAST_TAIL_S
        tot = sum(x["e"] - x["s"] + LEAD_IN_S + TAIL_S for x in chosen) + ln
        if n == 2 and tot > THIRD_MAX_TOTAL_S:
            continue
        if tot + OUTRO_TARGET_S > TIMELINE_MAX_S - 1.0:
            continue
        if any(t(c) for t in taken):
            continue
        if any(same_sitting(x, c) for x in chosen):
            continue
        if not is_real(c):
            continue
        chosen.append(c)
    if len(chosen) > 1:
        chosen = chosen[1:] + chosen[:1]          # strongest conversation last: the drop is its punch word
        for c in chosen[:-1]:                     # opening / middle conversations are at most CONV_MAX_S
            if c["e"] - c["s"] > CONV_MAX_S:
                keep = _trim(c["words"], CONV_MAX_S)
                c.update(e=keep[-1]["e"], words=keep, spans=[(w["s"], w["e"]) for w in keep], nw=len(keep))
    return chosen


def conversation_lens(chosen: list[dict]) -> list[float]:
    return [round(c["e"] - c["s"] + LEAD_IN_S + (LAST_TAIL_S if i == len(chosen) - 1 else TAIL_S), 3)
            for i, c in enumerate(chosen)]


def punch_rel(chosen: list[dict]) -> float:
    """Seconds into the last conversation (from its in-point) of its last spoken word = the drop."""
    c = chosen[-1]
    return round(c["words"][-1]["s"] - c["s"] + LEAD_IN_S, 3)


# ---------------------------------------------------------------- SFX (riyio sfx_frames / sfx_inside_speech)
def sfx_events(tl: dict, speech_spans: list[tuple[float, float]]) -> tuple[list[dict], list]:
    """Exactly one hit on the drop and one whoosh into the first scene change (after conversation 1's last word).
    A whoosh that would sound over a spoken word is removed. Returns (events, removed)."""
    ev = [{"kind": "hit", "t": tl["drop_s"], "len": 0.7}]
    removed = []
    for f in tl.get("flash_s") or []:
        prev_end = max([b for a, b in speech_spans if b <= f + 1e-3] or [0.0])
        t = round(min(f, max(f - WHOOSH_LEAD_S, prev_end)), 3)
        clash = [(a, b) for a, b in speech_spans if t < b - 0.017 and t + WHOOSH_LEN_S > a + 0.017]
        if clash:
            removed.append((t, clash[:2]))
            continue
        ev.append({"kind": "whoosh", "t": t, "len": WHOOSH_LEN_S})
    return sorted(ev, key=lambda e: e["t"]), removed


def story_problems(meta: dict) -> list[str]:
    """riyio story_checks: 1-2 conversations, the video starts on dialogue, nothing captioned after the drop,
    a 9-10 s ending flashback, no end card / MADE BY, at most one scene-change flash."""
    st = meta.get("story") or {}
    bad = []
    n = len(st.get("conversation_lens_s") or [])
    if not (CONV_MIN <= n <= CONV_MAX):
        bad.append(f"{n} conversation(s): the story edit needs {CONV_MIN}-{CONV_MAX} separate ones")
    segs = meta.get("segment_times") or []
    if float(st.get("intro_s") or 0) > 0.01 or (segs and segs[0].get("kind") != "dialogue"):
        bad.append("action intro before the first conversation")
    mont = float(st.get("dialogue_end_s") or 0)
    last_cap = max([float(c.get("t1", 0)) for c in meta.get("caption_boxes") or []] or [0.0])
    if last_cap > mont + 0.05:
        bad.append("captions continue after the drop")
    o = float(st.get("outro_s") or 0)
    if not (OUTRO_MIN_S - 0.35 <= o <= OUTRO_MAX_S + 0.35):
        bad.append(f"ending montage {o:.1f}s (want {OUTRO_MIN_S:.0f}-{OUTRO_MAX_S:.0f}s)")
    cuts = [float(d) for d, *_ in (st.get("outro_cuts") or [])]
    if any(not (FLASH_CUT_S[0] - 0.05 <= d <= FLASH_CUT_S[1] + 0.05) for d in cuts):
        bad.append("ending flashback cut outside 1.2-1.4 s")
    if st.get("end_card") or meta.get("made_by"):
        bad.append("end card / MADE BY present")
    if len(st.get("flash_s") or []) > 1:
        bad.append("more than one scene-change flash")
    return bad
