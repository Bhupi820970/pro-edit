#!/usr/bin/env python3
"""Dec 4 quality rules ported from riyio-edits eec72d8 (the How to Train Your Dragon video).

A dialogue scene is real continuous spoken lines (no one-word fragments with noise between them), one sitting is
never split into two scenes, no extra booms / whooshes / SFX over speech, no meme / ringtone-like song (skipped and
remembered, files kept), captions rotate through all 15 real patterns without repeat and never sit on a face, and the
final QA fails an HTTYD-type video."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("VICE_PIPELINE_HOME", tempfile.mkdtemp(prefix="vice-ph-q-"))

import caption_patterns as CP  # noqa: E402
import vicestyle as V  # noqa: E402
from pipeline_lib import qa as QA  # noqa: E402
from pipeline_lib import song_quality as SQ  # noqa: E402
from pipeline_lib import songs as SONGS  # noqa: E402

# the HTTYD "conversation": "Chief" ... 4.5s ... "I don't have any more" ... 21.7s of dragon noises ... "Thanks"
HTTYD_SPANS = [(0.0, 0.8), (5.26, 5.4), (5.4, 6.4), (6.44, 6.68), (6.68, 6.84), (6.84, 7.4), (29.1, 29.6)]


def _win(spans, src="a.mp4", s=0.0, min_words=6):
    e = spans[-1][1] if spans else s + 4
    return {"src": src, "s": s, "e": e, "nw": len(spans), "spans": list(spans), "p": 0.9, "min_words": min_words}


def _lines(start, n, step=0.42):
    return [(round(start + i * step, 2), round(start + i * step + 0.35, 2)) for i in range(n)]


class RealSpokenLines(unittest.TestCase):
    def test_httyd_fragments_are_not_a_dialogue_scene(self):
        w = _win(HTTYD_SPANS)
        self.assertIn("without speech", V.spoken_lines_problem(w))
        self.assertGreater(V.max_word_gap(HTTYD_SPANS), 20)
        ok, why = V.speech_not_music(w, audio=np.zeros(16000))
        self.assertFalse(ok)

    def test_too_few_words_is_not_a_line(self):
        self.assertIn("spoken word", V.spoken_lines_problem(_win(_lines(0, 4))))

    def test_continuous_real_dialogue_is_kept(self):
        self.assertEqual(V.spoken_lines_problem(_win(_lines(0, 12))), "")

    def test_games_and_sports_need_5_words_movies_6(self):
        for c in ("gta", "gaming", "sports"):
            self.assertEqual(V.min_dialogue_words(c), 5)
        for c in ("movie", "series", "anime", "romance", None):
            self.assertEqual(V.min_dialogue_words(c), 6)
        self.assertEqual(V.spoken_lines_problem(_win(_lines(0, 5), min_words=5)), "")
        self.assertNotEqual(V.spoken_lines_problem(_win(_lines(0, 5), min_words=6)), "")

    def test_auto_plan_passes_the_genre_word_floor_to_every_window(self):
        import inspect
        self.assertIn("min_words", inspect.signature(V.auto_plan).parameters)
        src = (HERE / "pipeline.py").read_text()
        self.assertIn("min_words=V.min_dialogue_words(category)", src)


class OneSittingIsOneScene(unittest.TestCase):
    def test_same_picture_is_the_same_sitting(self):
        h = np.ones(64) / 64
        self.assertTrue(V.same_sitting(_win(_lines(10, 10), "a.mp4", 10), _win(_lines(200, 10), "b.mp4", 200),
                                       hist=lambda src, t: h))

    def test_different_places_are_two_scenes(self):
        def hist(src, t):
            v = np.zeros(64)
            v[0 if src == "a.mp4" else 63] = 1.0
            return v
        self.assertFalse(V.same_sitting(_win(_lines(10, 10), "a.mp4", 10), _win(_lines(200, 10), "b.mp4", 200),
                                        hist=hist))

    def test_close_lines_of_one_video_with_a_similar_picture_are_one_sitting(self):
        def hist(src, t):          # 0.7 similar: a different scene far away, the same sitting when 10s apart
            v = np.zeros(64)
            v[0], v[1 if t < 30 else 2] = 0.7, 0.3
            return v
        a, b = _win(_lines(10, 10), "a.mp4", 10), _win(_lines(24, 10), "a.mp4", 24)
        self.assertTrue(V.same_sitting(a, b, hist=hist))
        far = _win(_lines(300, 10), "c.mp4", 300)
        self.assertFalse(V.same_sitting(a, far, hist=hist))


class NoExtraSfxAndHttydQaFails(unittest.TestCase):
    def _clean(self):
        sp1, sp2 = _lines(3.0, 12), _lines(15.0, 10)
        return {"dialogue_speech": [{"t0": 3.0, "t1": 8.5, "words": 12, "max_gap_s": 0.07, "spans": sp1},
                                    {"t0": 15.0, "t1": 19.5, "words": 10, "max_gap_s": 0.07, "spans": sp2}],
                "sfx_events": [], "montage_source_audio": 0, "song_meme": False, "song_ringtone": False}

    def test_a_clean_plan_passes(self):
        self.assertEqual(QA.quality_problems(self._clean()), [])

    def test_httyd_type_plan_fails(self):
        meta = {"dialogue_speech": [{"t0": 0.0, "t1": 30.0, "words": 7, "max_gap_s": 21.7, "spans": HTTYD_SPANS}],
                "sfx_events": [{"kind": "boom", "t": 31.0}, {"kind": "boom", "t": 33.0},
                               {"kind": "whoosh", "t": 5.3}, {"kind": "whoosh", "t": 36.0}],
                "montage_source_audio": 0, "song_title": "GOOFY AHH BEAT - Shmovin",
                "song_meme": SQ.meme_title({"title": "GOOFY AHH BEAT", "artist": "Shmovin"}), "song_ringtone": True}
        bad = " | ".join(QA.quality_problems(meta))
        for want in ("without speech", "hit / boom", "whoosh", "over spoken words", "ringtone"):
            self.assertIn(want, bad)

    def test_a_one_word_scene_fails(self):
        meta = self._clean()
        meta["dialogue_speech"][1].update(words=3)
        self.assertTrue(QA.quality_problems(meta))
        self.assertEqual(QA.quality_problems(meta, 3), [])

    def test_source_noise_under_montage_fails(self):
        meta = {**self._clean(), "montage_source_audio": 2}
        self.assertTrue(QA.quality_problems(meta))

    def test_qa_video_fails_any_caption_on_a_face_and_a_ringtone_ending(self):
        info = {"format": {"duration": "40.0"},
                "streams": [{"codec_type": "video", "width": 2160, "height": 3840}, {"codec_type": "audio"}]}
        done = mock.Mock(stderr="mean_volume: -14.0 dB")
        meta = {**self._clean(), "res": [2560, 1440], "letterbox_bar": 110, "segment_times": [],
                "caption_boxes": [{"t0": 3.0, "t1": 3.5, "text": "HEY", "box": [200, 400, 300, 120],
                                   "overlap_px": 1}]}
        with mock.patch.object(QA, "probe", return_value=info), mock.patch.object(QA, "run", return_value=done), \
                mock.patch.object(SQ, "ringtone_like", return_value=(True, 0.5)):
            r = QA.qa_video("x.mp4", meta, "shorts", {"qa_duration": [28, 50]})
        self.assertFalse(r["checks"]["captions_clear_of_faces"]["ok"])
        self.assertFalse(r["checks"]["ending_not_ringtone"]["ok"])
        self.assertFalse(r["pass"])

    def test_renderer_adds_only_the_riyio_sfx_pair(self):
        from pipeline_lib import story_edit as SE
        tl = {"drop_s": 20.0, "flash_s": [7.0]}
        ev, _ = SE.sfx_events(tl, [(1.0, 6.2), (7.5, 19.0), (20.0, 20.4)])
        self.assertEqual(sorted(e["kind"] for e in ev), ["hit", "whoosh"])
        self.assertEqual(QA.quality_problems({**self._clean(), "sfx_events": ev,
                                              "dialogue_speech": [{"t0": 0, "t1": 7.0, "words": 9, "max_gap_s": 0.3,
                                                                   "spans": [(1.0, 6.2)]}]}), [])


def _write_wav(path, x, sr=22050):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", str(path)],
                   input=pcm, check=True)


def _ringtone(sr=22050, dur=12.0):
    t = np.arange(int(sr * dur)) / sr
    bass = 0.25 * np.sin(2 * np.pi * 80 * t) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 2 * t)))
    return bass + 0.30 * np.sin(2 * np.pi * 5280 * t) * ((t * 4) % 1 < 0.5)


def _music(sr=22050, dur=12.0):
    rng = np.random.default_rng(1)
    t = np.arange(int(sr * dur)) / sr
    chord = sum(0.12 * np.sin(2 * np.pi * f * t) for f in (220, 277, 330, 440, 660, 880, 1320))
    return chord + 0.05 * rng.standard_normal(len(t)) * ((t * 8) % 1 < 0.1)


class FakeState:
    def __init__(self):
        self.d = {}


class NoMemeOrRingtoneSongs(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_ringtone_is_heard_and_real_music_is_not(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "ring.wav", Path(d) / "music.wav"
            _write_wav(a, _ringtone())
            _write_wav(b, _music())
            bad, sc = SQ.ringtone_like(a)
            ok, sc2 = SQ.ringtone_like(b)
            self.assertTrue(a.exists() and b.exists())        # the check never deletes a file
        self.assertTrue(bad and sc > SQ.RINGTONE_MAX)
        self.assertTrue(not ok and sc2 <= SQ.RINGTONE_MAX)

    def test_meme_titles_are_skipped(self):
        st = FakeState()
        self.assertTrue(SONGS.song_flagged(st, {"title": "GOOFY AHH BEAT", "artist": "Shmovin"}))
        self.assertTrue(SONGS.song_flagged(st, {"title": "iPhone Ringtone", "artist": "x"}))
        self.assertFalse(SONGS.song_flagged(st, {"title": "Blinding Lights", "artist": "The Weeknd"}))

    def test_ear_check_runs_once_is_remembered_and_keeps_the_file(self):
        st = FakeState()
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.wav"
            f.write_bytes(b"x")
            with mock.patch.object(SQ, "ringtone_like", return_value=(True, 0.5)) as m:
                self.assertFalse(SONGS.song_sounds_ok(st, "Beep Song", "Someone", f))
                self.assertFalse(SONGS.song_sounds_ok(st, "Beep Song", "Someone", f))
            self.assertEqual(m.call_count, 1)
            self.assertTrue(f.exists())
        self.assertTrue(SONGS.song_flagged(st, {"title": "Beep Song", "artist": "Someone"}))
        with mock.patch.object(SQ, "ringtone_like", return_value=(False, 0.01)):
            self.assertTrue(SONGS.song_sounds_ok(st, "Real Song", "Band", "x.wav"))

    def test_prompts_ask_for_the_best_real_song_not_a_meme(self):
        for p in (SONGS.SONG_PROMPT, SONGS.SONG_PROMPT_GENRE):
            self.assertIn("ringtone", p)
            p.format(category="movie", footage="f", moods="m", hint="h", stock="s", recent="r")


class CaptionPatternRotation(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        # the one-style-per-video P rotation is kept behind PRO_REF_CAPTIONS=0 (default is the REF mix, Dec 8)
        self.env = mock.patch.dict(os.environ, {"VICE_PIPELINE_HOME": self.td, "PRO_REF_CAPTIONS": "0"})
        self.env.start()
        from pipeline_lib.state import State
        self.State = State

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.td, ignore_errors=True)

    def test_all_15_real_patterns_before_any_repeat_never_twice_in_a_row(self):
        self.assertEqual(len(CP.ROTATION), 15)
        self.assertNotIn("R00", CP.ROTATION)
        st = self.State()
        seq = []
        for i in range(60):
            p = st.pick_pattern("youtube")
            st.use_pattern(p, f"v{i}", "youtube")
            st.save()
            st = self.State()                 # reload from state.json: the rotation persists
            seq.append(p)
        for k in range(4):
            self.assertEqual(sorted(seq[k * 15:(k + 1) * 15]), sorted(CP.ROTATION))
        self.assertTrue(all(a != b for a, b in zip(seq, seq[1:])))

    def test_platforms_rotate_on_their_own(self):
        st = self.State()
        st.use_pattern("P03", "y1", "youtube")
        self.assertEqual(st.pattern_cycle("instagram"), [])
        self.assertEqual(st.pattern_cycle("youtube"), ["P03"])

    def test_old_history_seeds_the_running_cycle(self):
        st = self.State()
        st.d["patterns"] = [{"id": p, "at": "2026-12-01T00:00:00", "video": "v", "platform": "youtube"}
                            for p in ("P01", "P02", "P03", "P04")]
        self.assertEqual(st.pattern_cycle("youtube"), ["P01", "P02", "P03", "P04"])
        for _ in range(20):
            self.assertNotIn(st.pick_pattern("youtube"), {"P01", "P02", "P03", "P04"})

    def test_state_is_saved_to_pipeline_state_with_a_commit_identity(self):
        wf = (HERE / ".github/workflows/produce.yml").read_text()
        self.assertIn('cp "$VICE_PIPELINE_HOME/state.json" "$P/"', wf)
        self.assertIn("-c user.name=vice-pipeline-bot -c user.email=actions@users.noreply.github.com commit", wf)


class CaptionNeverOnAFace(unittest.TestCase):
    def test_a_caption_with_no_face_free_spot_is_skipped(self):
        seg = V.Seg("dialogue", "a.mp4", 0.0, 8)
        seg.t0, seg.t1 = 0.0, 4.0
        chunk = [{"raw": "HELLO", "s": 0.5, "e": 0.9}, {"raw": "THERE", "s": 0.9, "e": 1.3}]
        big = (0.0, 0.0, 1.0, 1.0)            # a face filling the whole picture: nowhere is face-free
        from PIL import Image
        with mock.patch.object(V, "caption_chunks", return_value=[(seg, chunk, 0.5, 1.3)]), \
                mock.patch.object(V, "read_frames", side_effect=lambda v, idx: {i: np.zeros((8, 8, 3), np.uint8)
                                                                                for i in idx}), \
                mock.patch.object(V, "find_faces", return_value=[big]), \
                mock.patch.object(V, "render_block", side_effect=lambda *a, **k: Image.new("RGBA", (300, 120))):
            ev = V.build_captions_pattern([seg], 2560, 1440, "", Path("x.mp4"), CP.get("P04"))
        self.assertEqual(ev, [])

    def test_a_face_free_spot_is_used_when_there_is_one(self):
        seg = V.Seg("dialogue", "a.mp4", 0.0, 8)
        seg.t0, seg.t1 = 0.0, 4.0
        chunk = [{"raw": "HELLO", "s": 0.5, "e": 0.9}]
        face = (0.40, 0.30, 0.55, 0.55)
        from PIL import Image
        with mock.patch.object(V, "caption_chunks", return_value=[(seg, chunk, 0.5, 0.9)]), \
                mock.patch.object(V, "read_frames", side_effect=lambda v, idx: {i: np.zeros((8, 8, 3), np.uint8)
                                                                                for i in idx}), \
                mock.patch.object(V, "find_faces", return_value=[face]), \
                mock.patch.object(V, "render_block", side_effect=lambda *a, **k: Image.new("RGBA", (300, 120))):
            ev = V.build_captions_pattern([seg], 2560, 1440, "", Path("x.mp4"), CP.get("P02"))
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["overlap_px"], 0)


if __name__ == "__main__":
    unittest.main()
