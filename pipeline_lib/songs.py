"""Gemini picks an ORIGINAL song for the scene mood; audio comes from the box song pool first."""
from __future__ import annotations

import json
import os
import re
import urllib.parse
from pathlib import Path

from .util import REPO, home, log, run
from . import song_quality as SQ

SONG_SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "title": {"type": "STRING"}, "artist": {"type": "STRING"}, "year": {"type": "INTEGER"},
    "bpm": {"type": "INTEGER"}, "why": {"type": "STRING"}},
    "required": ["title", "artist", "why"]}}

SONG_PROMPT = """Pick songs for a ~38 second beat-synced fan edit (hard cuts on every beat, character dialogue
scenes with the music ducked, full-volume music over action montage).
Category: {category}. Footage: {footage}
Moods seen by the footage checker: {moods}
Style hint: {hint}
Rules:
- ORIGINAL studio recordings only (no remixes, covers, sped-up/slowed, live, mashups, AI songs).
- Must have an official upload (artist channel / VEVO / "Artist - Topic") on YouTube.
- Steady, punchy beat (roughly 90-135 BPM) with an energetic section; it must fit the footage's mood.
- Pick the BEST, most famous, most fitting track for THIS video - a real song people know from top edits. Never a
  meme / joke beat, a "goofy" sound, a ringtone-like or notification-like beep melody, a sound effect or a toy /
  cartoon jingle.
- Do NOT pick any of these recently used songs: {recent}
Return the 8 best options, best first, as JSON."""

AUDIO_EXT = {".m4a", ".mp3", ".wav", ".opus", ".webm", ".aac", ".flac"}
TERM_RX = re.compile(r"^[\w '.,:!?()&+/!.-]+$", re.UNICODE)


def _norm(s: str) -> str:
    s = (s or "").lower().replace("&", "and").replace("-", " ")
    s = re.sub(r"\.(?=\S)", "", s)  # D.M.C. -> DMC
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", s)).strip()


def _artist_key(s: str) -> str:
    return re.split(r"\b(?:ft|feat|featuring|with)\b", _norm(s))[0].strip()


def safe_search_term(s: str) -> str | None:
    s = (s or "").strip()
    if not s or s.startswith("-") or len(s) > 80 or not TERM_RX.match(s):
        return None
    return s


def catalogue(cfg: dict | None = None) -> list[dict]:
    """Static song pool from config/songs.json plus each category's fallback_songs."""
    songs, seen = [], set()

    def add(item):
        if not isinstance(item, dict):
            return
        title, artist = safe_search_term(item.get("title") or ""), safe_search_term(item.get("artist") or "")
        if not title or not artist:
            return
        tag = _norm(f"{title} - {artist}")
        if tag in seen:
            return
        seen.add(tag)
        songs.append({"title": title, "artist": artist, "why": item.get("why") or "",
                      "genres": clean_genres(item.get("genres"))})

    p = REPO / "config" / "songs.json"
    if p.exists():
        try:
            for item in json.loads(p.read_text()).get("songs") or []:
                add(item)
        except Exception as ex:
            log("songs catalogue unreadable:", str(ex)[:160])
    for name, c in (cfg or {}).get("categories", {}).items():
        for item in c.get("fallback_songs") or []:
            add({**item, "genres": item.get("genres") or [name]})
    return songs


GENRES = ("gta", "gaming", "movie", "romance", "series", "marvel", "dc", "anime", "celebrity", "comedy")   # Dec 9: no sports / music


def clean_genres(g) -> list[str]:
    if isinstance(g, str):
        g = [g]
    return [x for x in (g or []) if isinstance(x, str) and x in GENRES]


def tag_key(title: str, artist: str) -> str:
    return _norm(f"{title} - {artist}")


def genres_of(rec: dict, index: dict | None = None) -> list[str]:
    """Genres from the record itself, else from the tagged config catalogue (title match)."""
    g = clean_genres(rec.get("genres"))
    if g or not index:
        return g
    hit = index.get(tag_key(rec.get("title") or "", rec.get("artist") or ""))
    if hit is None:
        hit = index.get("t:" + _norm(rec.get("title") or ""))
    return list(hit or [])


def genre_index(cfg: dict | None = None) -> dict:
    idx = {}
    for s in catalogue(cfg):
        if s["genres"]:
            idx[tag_key(s["title"], s["artist"])] = s["genres"]
            idx.setdefault("t:" + _norm(s["title"]), s["genres"])
    return idx


# --no-playlist would collapse ytsearchN to a single hit, so search uses a slimmer flag set.
SEARCH_OPTS = ["--no-warnings", "--remote-components", "ejs:github", "--retries", "5",
               "--socket-timeout", "30"]


def find_official(title: str, artist: str, extra: list | None = None) -> dict | None:
    """Search YouTube for the official upload (Topic / VEVO / artist channel)."""
    title, artist = safe_search_term(title) or "", safe_search_term(artist) or ""
    if not title or not artist:
        return None
    entries = []
    for q in (f"ytsearch10:{artist} - {title} official audio",
              f"ytsearch10:{artist} {title} official"):
        r = run(["yt-dlp", *SEARCH_OPTS, *(extra or []), "--flat-playlist", "-J", q],
                timeout=300, check=False)
        if r.returncode != 0:
            continue
        try:
            data = json.loads(r.stdout or "{}")
        except Exception:
            continue
        batch = data.get("entries") or []
        if not batch and data.get("id"):
            batch = [data]
        entries.extend(e for e in batch if isinstance(e, dict) and e.get("id"))
    if not entries:
        return None
    nt, na = _norm(title), _artist_key(artist)
    tokens = [w for w in na.split() if w not in {"the", "and", "of", "a", "an"}]
    best = None
    for e in entries:
        if not isinstance(e, dict) or not e.get("id"):
            continue
        et, ch = _norm(e.get("title") or ""), e.get("channel") or e.get("uploader") or ""
        nch = _norm(ch)
        dur = e.get("duration") or 0
        title_hit = nt in et or (nt.replace(" ", "") in et.replace(" ", "") and len(nt) >= 5)
        if not (90 <= dur <= 600) or not title_hit:
            continue
        if re.search(r"\b(remix|cover|live|slowed|sped|nightcore|8d|karaoke|instrumental|reverb|edit|lyrics)\b", et) and \
                not re.search(r"\b(remix|live|edit)\b", nt):
            continue
        art_hit = bool(na) and (na in nch or nch in na or (tokens and tokens[0] in nch and (len(tokens) == 1 or tokens[1] in nch)))
        official_vevo = nch.endswith("vevo")
        score = 0
        if ch.endswith(" - Topic") and art_hit:
            score = 3
        elif official_vevo and art_hit:
            score = 2.5
        elif art_hit and len(nch) > 2:
            score = 2
        elif e.get("channel_is_verified") and art_hit:
            score = 1.5
        if score and (best is None or score > best[0]):
            best = (score, e, ch)
    if not best:
        return None
    e = best[1]
    vid = e["id"]
    if not re.fullmatch(r"[\w-]{11}", vid):
        return None
    return {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "channel": best[2],
            "verified": e.get("channel_is_verified")}


def load_box_songs(sdir: Path) -> list[dict]:
    recs = []
    for name in ("manifest.json", "songs_manifest.json"):
        p = sdir / name
        if not p.exists():
            continue
        try:
            recs = list(json.loads(p.read_text()).get("songs") or [])
            break
        except Exception:
            continue
    from .song_official import check as official_check
    out = []
    for rec in recs:
        if not isinstance(rec, dict) or not rec.get("title") or not rec.get("artist"):
            continue
        ok_off, why = official_check(rec, rec.get("artist"), rec.get("title"))
        if not ok_off:      # covers / tributes / fan rips are never used, even before the box purges them
            log(f"song pool: skip unofficial {rec.get('title')} - {rec.get('artist')}: {why}")
            continue
        if song_audio_path(sdir, rec):
            out.append(rec)
    return out


def compute_bpm(path: Path) -> float | None:
    """Tempo of an audio file with librosa (box only, no AI). None if librosa is missing or it fails."""
    try:
        import librosa
        y, sr = librosa.load(str(path), sr=22050, mono=True, duration=90)
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        t = float(tempo[0] if hasattr(tempo, "__len__") else tempo)
        return round(t, 1) if 40 <= t <= 220 else None
    except Exception:
        return None


def song_audio_path(sdir: Path, rec: dict) -> Path | None:
    names = []
    if rec.get("file"):
        names.append(rec["file"])
    if rec.get("id"):
        names.extend(f"{rec['id']}{ext}" for ext in AUDIO_EXT)
    for name in names:
        if not isinstance(name, str) or "/" in name or name.startswith("."):
            continue
        p = sdir / name
        if p.is_file() and p.suffix.lower() in AUDIO_EXT and p.stat().st_size > 1000:
            return p
    return None


def match_cached(cached: list[dict], title: str, artist: str) -> dict | None:
    nt, na = _norm(title), _artist_key(artist)
    if not nt:
        return None
    hits = []
    for rec in cached:
        if _norm(rec.get("title") or "") != nt:
            continue
        ra = _artist_key(rec.get("artist") or "")
        if not na or not ra or na == ra or na in ra or ra in na:
            hits.append(rec)
    return hits[0] if hits else None


def as_wav(src: Path, sdir: Path) -> Path | None:
    if not src or not src.exists():
        return None
    if src.suffix.lower() == ".wav" and src.stat().st_size > 1000:
        return src
    wav = sdir / f"{src.stem}.wav"
    if wav.exists() and wav.stat().st_size > 1000:
        return wav
    r = run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", str(wav)],
            timeout=300, check=False)
    if r.returncode == 0 and wav.exists() and wav.stat().st_size > 1000:
        return wav
    log("ffmpeg wav convert failed:", src.name, (r.stderr or "")[-200:])
    wav.unlink(missing_ok=True)
    return None


def _result(title: str, artist: str, why: str, wav: Path, rec: dict, how: str) -> dict:
    q = urllib.parse.quote(f"{artist} {title}")
    return {"title": title, "artist": artist, "why": why, "path": str(wav),
            "url": rec.get("url") or "", "official_channel": rec.get("channel") or rec.get("official_channel") or "",
            "spotify_search": f"https://open.spotify.com/search/{q}", "picked_by": how}


SONG_PROMPT_GENRE = """Pick ONE song for a ~38 second beat-synced {category} fan edit (hard cuts on the beat,
dialogue scenes with the music ducked). The whole edit uses this single song from start to end.
Footage: {footage}
Moods seen by the footage checker: {moods}
Genre vibe: {hint}
Songs already in our {category} stock (prefer one of these if it truly fits): {stock}
Rules:
- The song must truly match the {category} vibe and these scenes; if no stock song fits well you may name a
  different well-known ORIGINAL studio recording (no remixes, covers, sped-up/slowed, live, mashups, AI songs)
  that has an official upload (artist channel / VEVO / "Artist - Topic") on YouTube.
- Steady, punchy beat (roughly 90-135 BPM) with an energetic section.
- NO rap / hip-hop / trap / drill songs (owner rule 2 Dec). Pick big, popular tracks that already work on
  viral edits: rock and pop anthems, synthwave/80s, EDM, phonk, funk, cinematic/orchestral. English songs only - never Hindi/Bollywood/Punjabi.
- Pick the BEST, most famous, most fitting track for THIS video - a real song people know from top edits. Never a
  meme / joke beat, a "goofy" sound, a ringtone-like or notification-like beep melody, a sound effect or a toy /
  cartoon jingle.
- Do NOT pick any of these recently used songs: {recent}
Return the 6 best options, best first, as JSON."""


def _remember_new_song(sdir: Path, rec: dict) -> None:
    """Add a song the runner downloaded to the local manifest + new_songs.json (published to the stock later)."""
    for name in ("manifest.json", "new_songs.json"):
        p = sdir / name
        try:
            data = json.loads(p.read_text()) if p.exists() else {"songs": []}
        except Exception:
            data = {"songs": []}
        if not isinstance(data.get("songs"), list):
            data = {"songs": []}
        if not any(r.get("id") == rec["id"] for r in data["songs"] if isinstance(r, dict)):
            data["songs"].append(rec)
        p.write_text(json.dumps(data, indent=1))


def download_official(o: dict, sdir: Path, genres: list[str], by: str, extra: list | None = None) -> dict | None:
    """Search + download one ORIGINAL studio recording (m4a). Title/artist must be plain search terms
    (data only — never used as a URL or shell). Tries SoundCloud, YouTube frontends, Archive, Pixabay
    (and official YouTube first when not on GitHub Actions). See pipeline_lib.song_fetch."""
    from .song_fetch import fetch_original
    return fetch_original(o, sdir, genres, by, extra=extra)


_CLIP_MOOD_HINTS = {
    "love": ("romantic", "love", "tender", "soft", "kiss", "heart"),
    "fun": ("funny", "comedy", "playful", "light", "silly", "laugh"),
    "dark": ("dark", "tense", "menacing", "brooding", "noir", "sinister"),
    "epic": ("epic", "heroic", "battle", "action", "triumphant", "intense"),
    "high-energy": ("hype", "action", "fast", "energetic", "intense", "chase"),
    "glam": ("glamorous", "red carpet", "elegant", "celebration"),
    "swagger": ("cool", "swagger", "crime", "heist", "street"),
}
_BPM_RANGE = {"high-energy": (110, 180), "epic": (90, 180), "swagger": (85, 130), "fun": (100, 135),
              "love": (60, 108), "dark": (60, 130), "glam": (95, 130)}


def song_fit_score(rec: dict, category: str, cfg: dict, clip_moods: str = "") -> float:
    """How well a stock song fits this edit: the genre's moods (action -> high-energy, romance -> love,
    comedy -> fun), the clips' own mood words from the vet, and the song's bpm (computed on the box)."""
    want = list(((cfg.get("categories") or {}).get(category) or {}).get("mood") or [])
    low = (clip_moods or "").lower()
    for mood, words in _CLIP_MOOD_HINTS.items():
        if any(w in low for w in words) and mood not in want:
            want.append(mood)
    mood = (rec.get("mood") or "").lower()
    score = 3.0 if mood and mood in want[:2] else (1.5 if mood in want else 0.0)
    try:
        bpm = float(rec.get("bpm") or 0)
    except (TypeError, ValueError):
        bpm = 0
    if bpm and want:
        lo, hi = _BPM_RANGE.get(want[0], (0, 999))
        score += 1.0 if lo <= bpm <= hi or lo <= bpm * 2 <= hi or lo <= bpm / 2 <= hi else -1.0
    return score


_RAP = re.compile(r"\b(rap|rapper|hip[ -]?hop|trap|drill|boom ?bap|grime|gangsta)\b", re.I)


_RAP_ARTISTS: set | None = None


def is_rap(rec: dict) -> bool:
    """Owner rule (2 Dec 2026): no rap songs. Uses the stock's mood/genre/why tags."""
    global _RAP_ARTISTS
    if _RAP_ARTISTS is None:
        try:
            _RAP_ARTISTS = {_artist_key(a) for a in (load_songs_cfg().get("no_rap_artists") or [])}
        except Exception:
            _RAP_ARTISTS = set()
    if _artist_key(str(rec.get("artist") or "")) in _RAP_ARTISTS:
        return True
    blob = " ".join(str(rec.get(k) or "") for k in ("mood", "music_genre", "style", "why", "tags"))
    return bool(_RAP.search(blob))


_HINDI_ARTISTS = {"arijit singh", "jubin nautiyal", "vishal mishra", "varun jain", "alka yagnik", "jasleen royal",
                  "kaifi khalil", "mohit chauhan", "pritam", "shreya ghoshal", "atif aslam", "badshah", "diljit dosanjh",
                  "neha kakkar", "sonu nigam", "a r rahman", "ar rahman", "yo yo honey singh", "honey singh",
                  "ap dhillon", "karan aujla", "sidhu moose wala", "darshan raval", "b praak", "anuv jain",
                  "tanishk bagchi", "amit trivedi", "vishal shekhar", "shankar mahadevan", "lata mangeshkar",
                  "kishore kumar", "sunidhi chauhan", "armaan malik", "kk", "sachet tandon", "guru randhawa",
                  "king", "divine", "emiway bantai", "raftaar", "mithoon", "ankit tiwari", "javed ali"}
_HINDI_RX = re.compile(r"[\u0900-\u0DFF]|\b(bollywood|hindi|punjabi|desi|bhojpuri|tollywood|t-series|tseries|"
                       r"saregama|zee music|tips official|yrf|eros now|aditya music|speed records)\b", re.I)


def is_hindi(rec: dict) -> bool:
    """BiBi Dec 9 2026 (t686u): pro-edit is English only - no Hindi / Bollywood / Punjabi song is ever picked.
    Files already in the songs release are only skipped, never deleted."""
    if _artist_key(str(rec.get("artist") or "")) in {_artist_key(a) for a in _HINDI_ARTISTS}:
        return True
    blob = " ".join(str(rec.get(k) or "") for k in ("title", "artist", "mood", "music_genre", "style", "why",
                                                     "tags", "channel", "credit"))
    return bool(_HINDI_RX.search(blob))


def song_flagged(state, rec: dict) -> bool:
    """A meme / ringtone / sound-effect title, or a song already heard as ringtone-like (remembered in state).
    Such songs are only skipped: the file stays in the songs release and the lists are never edited."""
    if SQ.meme_title(rec):
        return True
    tones = (getattr(state, "d", None) or {}).get("song_tone") or {}
    return bool((tones.get(tag_key(str(rec.get("title") or ""), str(rec.get("artist") or ""))) or {}).get("ringtone"))


def song_sounds_ok(state, title: str, artist: str, wav) -> bool:
    """Listen to the track once (Dec 4, riyio run 47290970787 "last m ringtoon"): a repeating high pure beep
    (phone ringtone / notification sound) never ships. The verdict is remembered in state.json ("song_tone",
    saved to branch pipeline-state), so each song is measured only once."""
    d = getattr(state, "d", None)
    tones = d.setdefault("song_tone", {}) if isinstance(d, dict) else {}
    key = tag_key(title, artist)
    t = tones.get(key)
    if not isinstance(t, dict) or "ringtone" not in t:
        try:
            bad, score = SQ.ringtone_like(Path(wav))
        except FileNotFoundError as ex:
            # the decoder (ffmpeg) is missing on THIS machine (e.g. GitHub CI): the audio can not be measured here.
            # Not a verdict on the song: nothing is remembered, the song is not blamed, and the finished video's QA
            # (qa.py, runs where ffmpeg exists) still listens for a ringtone. Real .wav stock is measured without
            # ffmpeg (song_quality._load_wav), so a real ringtone .wav is still skipped even here.
            log("song ringtone check could not run here (no decoder), not blamed:", f"{title} - {artist}", repr(ex)[:120])
            return True
        except Exception as ex:
            log("song ringtone check failed (song skipped this time):", f"{title} - {artist}", repr(ex)[:120])
            return False
        t = {"ringtone": bool(bad), "score": score}
        tones[key] = t
    if t.get("ringtone"):
        log(f"song sounds like a ringtone (score {t.get('score')}), skipped (file kept):", f"{title} - {artist}")
        return False
    return True


def pick_song(gem, state, category: str, clips: list[dict], cfg: dict, banned: set, rng=None) -> dict:
    """ONE song per video, from the songs tagged with this video's genre, rotated by song_cooldown_days.
    Gemini may rank the genre stock or ask for a specific song not in stock; that song is then fetched from
    its official upload, used for this edit and added to the genre stock (new_songs.json -> songs release)."""
    import random
    rng = rng or random.Random()
    moods = "; ".join(sorted({c.get("mood") or "" for c in clips if c.get("mood")}))[:600]
    footage = "; ".join(sorted({f'{c.get("title")} ({c.get("credit")})' for c in clips}))[:600]
    recent = state.recent_songs(cfg.get("song_cooldown_days", 10)) + sorted(banned)
    recent_l = {_norm(x) for x in recent}
    sdir = home() / "songs"
    sdir.mkdir(exist_ok=True)
    idx = genre_index(cfg)
    cached = load_box_songs(sdir)
    pool = [r for r in cached if category in genres_of(r, idx)]
    log(f"song stock for {category}: {len(pool)} tagged songs with audio")
    # BiBi's own song list (Dec 9): when the pool has BiBi's songs, ONLY those are used (old songs stay in the
    # release as backup, never picked). No Gemini new-song fetch, no seeds. PE_BIBI_SONGS_ONLY=0 turns it off.
    bibi_all = [r for r in cached if r.get("bibi")]
    bibi_mode = bool(bibi_all) and os.environ.get("PE_BIBI_SONGS_ONLY", "1") != "0"
    if bibi_mode:
        pool = [r for r in pool if r.get("bibi")] or bibi_all
        cached = pool
        log(f"BiBi song list only: {len(pool)} BiBi songs for {category}")

    def usable(o: dict) -> bool:
        tag = f'{o["title"]} - {o["artist"]}'
        return _norm(tag) not in recent_l and tag not in banned

    fresh = [r for r in pool if usable(r) and (r.get("bibi") or (not is_rap(r) and not is_hindi(r)))
             and not song_flagged(state, r)]
    skipped = sorted({f'{r.get("title")} - {r.get("artist")}' for r in pool if usable(r) and song_flagged(state, r)})
    if skipped:
        log("songs skipped (meme / ringtone-like, files kept):", "; ".join(skipped)[:300])
    rng.shuffle(fresh)
    # best mood / genre / bpm fit first (shuffle above keeps ties varied)
    fresh.sort(key=lambda r: -song_fit_score(r, category, cfg, moods))
    opts = []
    picker = "gemini"
    if gem is not None:
        import concurrent.futures as _cf
        _pool = _cf.ThreadPoolExecutor(max_workers=1)
        try:
            _fut = _pool.submit(lambda: gem.generate([{"text": SONG_PROMPT_GENRE.format(
                category=category, footage=footage, moods=moods or "n/a",
                hint=cfg["categories"][category].get("song_hint", ""),
                stock="; ".join(f'{r["title"]} - {r["artist"]}'
                                + (f' [{r.get("mood") or "?"}, {r.get("bpm") or "?"} bpm]' if r.get("mood") or r.get("bpm") else "")
                                for r in fresh[:40]) or "none",
                recent=", ".join(recent[-60:]) or "none")}], schema=SONG_SCHEMA, temperature=0.7))
            # hard wall-clock cap: a hung Gemini must not eat the 10-min attempt budget
            opts = _fut.result(timeout=int(cfg.get("song_pick_timeout_s", 60)))
        except Exception as ex:
            log("gemini song pick failed/timed out, rotating the genre stock:", (type(ex).__name__ + " " + str(ex))[:160])
            opts = []
        finally:
            _pool.shutdown(wait=False)
    if not opts:
        # Gemini out of quota / hung: backup brains (OpenRouter vision sees frames, Groq gets scene text)
        try:
            from .llm_fallback import backup_song_options
            prompt = SONG_PROMPT_GENRE.format(
                category=category, footage=footage, moods=moods or "n/a",
                hint=cfg["categories"][category].get("song_hint", ""),
                stock="; ".join(f'{r["title"]} - {r["artist"]}'
                                + (f' [{r.get("mood") or "?"}, {r.get("bpm") or "?"} bpm]' if r.get("mood") or r.get("bpm") else "")
                                for r in fresh[:40]) or "none",
                recent=", ".join(recent[-60:]) or "none")
            opts = backup_song_options(prompt, category, clips, cfg)
            picker = "backup AI"
        except Exception as ex:
            log("backup song brain failed:", (type(ex).__name__ + " " + str(ex))[:160])
            opts = []
    opts = [o for o in (opts or []) if isinstance(o, dict) and safe_search_term(o.get("title") or "")
            and safe_search_term(o.get("artist") or "") and not is_rap(o) and not is_hindi(o)
            and not song_flagged(state, o)][:6]

    # 1) Gemini's choice when it is in the genre stock (or any cached song Gemini names for this genre)
    for o in opts:
        if not usable(o):
            continue
        rec = match_cached(pool, o["title"], o["artist"]) or match_cached(cached, o["title"], o["artist"])
        if rec:
            if song_flagged(state, rec):
                continue
            wav = as_wav(song_audio_path(sdir, rec), sdir)
            if wav and song_sounds_ok(state, rec["title"], rec["artist"], wav):
                log(f"using stock song ({picker} pick):", f'{rec["title"]} - {rec["artist"]}')
                return _result(rec["title"], rec["artist"], o.get("why", ""), wav, rec, "gemini-stock")
    # 2) Gemini wants a song we don't have: fetch it once (best option only), use it, add it to the stock
    for o in ([] if bibi_mode else opts[:2]):
        if not usable(o) or match_cached(cached, o["title"], o["artist"]):
            continue
        tag = f'{o["title"]} - {o["artist"]}'
        rec = download_official(o, sdir, [category], "runner-gemini")
        if not rec:
            log("gemini song not fetchable:", tag)
            banned.add(tag)
            continue
        wav = as_wav(sdir / rec["file"], sdir)
        if wav and song_sounds_ok(state, rec["title"], rec["artist"], wav):
            _remember_new_song(sdir, rec)
            log("using new song (gemini request, added to stock):", tag)
            return _result(rec["title"], rec["artist"], o.get("why", ""), wav, rec, "gemini-new")
    # 3) rotate the genre stock: random unused song tagged with this genre
    for rec in fresh:
        wav = as_wav(song_audio_path(sdir, rec), sdir)
        if wav and song_sounds_ok(state, rec["title"], rec["artist"], wav):
            log("using genre stock song:", f'{rec["title"]} - {rec["artist"]}')
            return _result(rec["title"], rec["artist"], rec.get("why", ""), wav, rec, "genre-stock")
    # 4) genre-tagged catalogue / seed songs not yet downloaded
    seeds = [s for s in catalogue(cfg) if category in s["genres"]]
    seeds += [{**x, "genres": [category]} for x in (load_songs_cfg().get("seeds") or {}).get(category, [])
              if isinstance(x, dict)]
    for o in ([] if bibi_mode else seeds[:12]):
        if not usable(o) or match_cached(cached, o["title"], o["artist"]) or song_flagged(state, o):
            continue
        rec = download_official(o, sdir, [category], "runner-seed")
        wav = as_wav(sdir / rec["file"], sdir) if rec else None
        if wav and song_sounds_ok(state, rec["title"], rec["artist"], wav):
            _remember_new_song(sdir, rec)
            return _result(rec["title"], rec["artist"], o.get("why", ""), wav, rec, "genre-seed")
        banned.add(f'{o["title"]} - {o["artist"]}')
    # 4b) BiBi list, every song on cooldown: the least recently used BiBi song (never an old song)
    if bibi_mode:
        last = {}
        for i, u in enumerate((getattr(state, "d", None) or {}).get("songs") or []):
            last[_norm(f'{u.get("title")} - {u.get("artist")}')] = i
        for rec in sorted(pool, key=lambda r: last.get(_norm(f'{r["title"]} - {r["artist"]}'), -1)):
            if song_flagged(state, rec) or f'{rec["title"]} - {rec["artist"]}' in banned:
                continue
            wav = as_wav(song_audio_path(sdir, rec), sdir)
            if wav and song_sounds_ok(state, rec["title"], rec["artist"], wav):
                log("BiBi list all on cooldown; least recently used:", f'{rec["title"]} - {rec["artist"]}')
                return _result(rec["title"], rec["artist"], rec.get("why", ""), wav, rec, "bibi-lru")
    # 5) last resort: any unused song in the pool (logged loudly; genre stock is empty)
    for rec in cached:
        if usable(rec) and not song_flagged(state, rec):
            wav = as_wav(song_audio_path(sdir, rec), sdir)
            if wav and song_sounds_ok(state, rec["title"], rec["artist"], wav):
                log(f"WARNING: {category} song stock empty; using untagged pool song")
                return _result(rec["title"], rec["artist"], rec.get("why", ""), wav, rec, "box-pool")
    raise RuntimeError("no usable song found")


def load_songs_cfg() -> dict:
    try:
        return json.loads((REPO / "config" / "songs.json").read_text())
    except Exception:
        return {}
