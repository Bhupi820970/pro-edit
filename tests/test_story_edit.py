#!/usr/bin/env python3
"""Dec 4 (BiBi t615u): pro-edit makes videos with the whole riyio story system (riyio-edits main eec72d8).
Starts on a conversation, 1-2 separate real conversations (BiBi Dec 8; was 1-3) (never invented, one sitting never split), white flash +
whoosh only into conversation 2, hard cut into a 3rd, the drop (one hit) on the last punch word, a ~6s montage, no
end card, white title banner on top of the picture, VICE CARTEL watermark kept, captions never R00."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("VICE_PIPELINE_HOME", tempfile.mkdtemp(prefix="vice-ph-s-"))

import caption_patterns as CP  # noqa: E402
import vicestyle as V  # noqa: E402
from pipeline_lib import qa as QA  # noqa: E402
from pipeline_lib import story_edit as SE  # noqa: E402

BEATS = [round(i * 0.5, 3) for i in range(0, 400)]        # 120 bpm song, 200 s


def words(start, n, step=0.45, seg=None):
    return [{"w": f"word{i}", "s": round(start + i * step, 3), "e": round(start + i * step + 0.35, 3), "p": 0.9,
             "seg": seg if seg is not None else start + (i // 8)} for i in range(n)]


def conv(src, s, n, score=None):
    ws = words(s, n)
    c = {"src": src, "s": ws[0]["s"], "e": ws[-1]["e"], "nw": n, "p": 0.9, "min_words": 6, "words": ws,
         "spans": [(w["s"], w["e"]) for w in ws], "text": "x", "score": score if score is not None else n}
    return c


class Timeline(unittest.TestCase):
    def test_starts_on_dialogue_flash_into_2_drop_on_punch_then_9_to_10s_lead_flashback(self):
        # BiBi Dec 8 2026 (t633u): strong dialogue first (1-2 conversations), then a 9-10 s flashback at the end
        tl = SE.plan_story_timeline(BEATS, 60.0, 200.0, [7.0, 12.0], 8.6)
        self.assertEqual(tl["intro_s"], 0.0)
        self.assertEqual(tl["conversation_starts_s"], [0.0, 7.0])
        self.assertEqual(tl["flash_s"], [7.0])
        self.assertEqual(tl["hard_cut_s"], [])
        self.assertAlmostEqual(tl["drop_s"], 15.6)
        self.assertAlmostEqual(tl["song_drop_beat"] - tl["song_start"], tl["drop_s"], places=3)
        self.assertTrue(9.0 <= tl["outro_s"] <= 10.4)
        self.assertAlmostEqual(tl["outro_s"], SE.OUTRO_TARGET_S)
        self.assertAlmostEqual(sum(d for d, _ in tl["outro_cuts"]), tl["outro_s"], places=2)
        self.assertFalse(tl["end_card"])

    def test_a_third_conversation_is_refused(self):
        with self.assertRaises(ValueError):
            SE.plan_story_timeline(BEATS, 60.0, 200.0, [7.0, 12.0, 10.0], 8.6)

    def test_problems_flag_old_short_montage_and_three_conversations(self):
        ok = {"story": {"conversation_lens_s": [7.0, 12.0], "dialogue_end_s": 19.0, "outro_s": 9.6, "flash_s": [7.0]},
              "segment_times": [{"kind": "dialogue"}], "caption_boxes": [{"t1": 18.5}]}
        self.assertEqual(SE.story_problems(ok), [])
        old = {**ok, "story": {**ok["story"], "outro_s": 6.0}}
        self.assertTrue(any("ending montage" in b for b in SE.story_problems(old)))
        three = {**ok, "story": {**ok["story"], "conversation_lens_s": [7.0, 12.0, 10.0]}}
        self.assertTrue(any("conversation" in b for b in SE.story_problems(three)))
        action_first = {**ok, "segment_times": [{"kind": "montage"}, {"kind": "dialogue"}]}
        self.assertTrue(any("action intro" in b for b in SE.story_problems(action_first)))

    def test_one_conversation_has_no_scene_change(self):
        tl = SE.plan_story_timeline(BEATS, 60.0, 200.0, [14.0], 12.0)
        self.assertEqual(tl["flash_s"], [])
        self.assertEqual(tl["hard_cut_s"], [])

    def test_too_little_dialogue_is_refused(self):
        with self.assertRaises(ValueError):
            SE.plan_story_timeline(BEATS, 60.0, 200.0, [4.0], 3.0)


class Conversations(unittest.TestCase):
    def test_httyd_fragments_are_never_a_conversation(self):
        ws = [{"w": "Chief", "s": 20.0, "e": 20.8, "p": .9, "seg": 1}] + \
             [dict(w, s=w["s"], e=w["e"]) for w in words(25.3, 5, seg=2)] + \
             [{"w": "Thanks", "s": 49.1, "e": 49.6, "p": .9, "seg": 3}]
        self.assertEqual(SE.conversation_candidates("a.mp4", ws, 120.0, 6), [])

    def test_a_continuous_run_is_one_conversation_and_intros_are_skipped(self):
        ws = words(2.0, 12) + words(30.0, 14)
        got = SE.conversation_candidates("a.mp4", ws, 120.0, 6)
        self.assertEqual(len(got), 1)                    # the run inside the first 15s is skipped
        self.assertAlmostEqual(got[0]["s"], 30.0)
        self.assertEqual(got[0]["nw"], 14)

    def test_a_long_run_is_trimmed_on_a_sentence_end(self):
        ws = words(20.0, 90, seg=None)
        got = SE.conversation_candidates("a.mp4", ws, 300.0, 6)[0]
        self.assertLessEqual(got["e"] - got["s"], SE.LAST_MAX_S)

    def test_one_sitting_is_never_two_scenes_and_nothing_is_invented(self):
        a, b = conv("a.mp4", 30, 12, 20), conv("a.mp4", 45, 12, 15)
        got = SE.choose_conversations([a, b], lambda c: True, lambda x, y: True)
        self.assertEqual(len(got), 1)
        got = SE.choose_conversations([a], lambda c: True, lambda x, y: False)
        self.assertEqual(len(got), 1)
        self.assertEqual(SE.choose_conversations([a], lambda c: False, lambda x, y: False), [])

    def test_two_places_strongest_last_never_a_third(self):
        # BiBi Dec 8 2026: 1-2 separate conversations (was 1-3)
        a, b, c = conv("a.mp4", 30, 12, 30), conv("b.mp4", 40, 14, 20), conv("c.mp4", 50, 10, 10)
        got = SE.choose_conversations([a, b, c], lambda x: True, lambda x, y: False)
        self.assertEqual([x["src"] for x in got], ["b.mp4", "a.mp4"])
        long = [conv("a.mp4", 30, 50, 30), conv("b.mp4", 40, 40, 20), conv("c.mp4", 50, 30, 10)]
        self.assertEqual(len(SE.choose_conversations(long, lambda x: True, lambda x, y: False)), 2)

    def test_used_footage_is_skipped(self):
        a, b = conv("a.mp4", 30, 12, 30), conv("b.mp4", 40, 14, 20)
        got = SE.choose_conversations([a, b], lambda x: True, lambda x, y: False,
                                      taken=[lambda c: c["src"] == "a.mp4"])
        self.assertEqual([x["src"] for x in got], ["b.mp4"])


class Sfx(unittest.TestCase):
    def test_one_hit_on_the_drop_one_whoosh_after_conversation_1(self):
        tl = {"drop_s": 25.0, "flash_s": [8.0]}
        ev, removed = SE.sfx_events(tl, [(1.0, 7.5), (8.6, 24.0), (25.0, 25.3)])
        self.assertEqual([(e["kind"], e["t"]) for e in ev], [("whoosh", 7.8), ("hit", 25.0)])
        self.assertEqual(removed, [])

    def test_whoosh_never_before_the_last_word_and_removed_on_speech(self):
        ev, _ = SE.sfx_events({"drop_s": 25.0, "flash_s": [8.0]}, [(1.0, 7.9), (8.6, 24.0)])
        self.assertEqual([e["t"] for e in ev if e["kind"] == "whoosh"], [7.9])
        ev, removed = SE.sfx_events({"drop_s": 25.0, "flash_s": [8.0]}, [(1.0, 7.5), (8.05, 24.0)])
        self.assertEqual([e["kind"] for e in ev], ["hit"])
        self.assertTrue(removed)

    def test_sfx_sounds_are_self_made(self):
        for k in ("hit", "whoosh"):
            x = V.sfx_wave(k)
            self.assertEqual(x.shape[1], 2)
            self.assertGreater(float(np.abs(x).max()), 0.1)
            self.assertLess(float(np.abs(x[-10:]).max()), 0.05)


class StoryQa(unittest.TestCase):
    def _meta(self):
        tl = SE.plan_story_timeline(BEATS, 60.0, 200.0, [7.0, 12.0], 10.0)
        return {"layout": "story", "story": tl,
                "segment_times": [{"kind": "dialogue", "t0": 0, "t1": 7}, {"kind": "dialogue", "t0": 7, "t1": 19},
                                  {"kind": "montage", "t0": 19, "t1": 20}],
                "caption_boxes": [{"t0": 1.0, "t1": 1.5}, {"t0": 17.0, "t1": 18.0}]}

    def test_a_good_story_passes(self):
        self.assertEqual(SE.story_problems(self._meta()), [])

    def test_montage_intro_captions_after_drop_end_card_and_two_flashes_fail(self):
        m = self._meta()
        m["segment_times"][0]["kind"] = "montage"
        m["caption_boxes"].append({"t0": 20.0, "t1": 21.0})
        m["story"] = {**m["story"], "flash_s": [7.0, 19.0], "end_card": True}
        bad = " | ".join(SE.story_problems(m))
        for want in ("action intro", "after the drop", "end card", "flash"):
            self.assertIn(want, bad)

    def test_qa_runs_the_story_checks(self):
        info = {"format": {"duration": "26.0"},
                "streams": [{"codec_type": "video", "width": 2160, "height": 3840}, {"codec_type": "audio"}]}
        done = mock.Mock(stderr="mean_volume: -14.0 dB")
        m = {**self._meta(), "res": [2560, 1440], "letterbox_bar": 0, "caption_boxes": []}
        m["segment_times"][0]["kind"] = "montage"
        with mock.patch.object(QA, "probe", return_value=info), mock.patch.object(QA, "run", return_value=done), \
                mock.patch("pipeline_lib.song_quality.ringtone_like", return_value=(False, 0.0)):
            r = QA.qa_video("x.mp4", m, "shorts", {"qa_duration": [13, 60]})
        self.assertFalse(r["checks"]["story_structure"]["ok"])


class StoryPlanAndRender(unittest.TestCase):
    def test_story_plan_starts_on_dialogue_and_ends_on_a_montage_of_the_title(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for n in ("a.mp4", "b.mp4"):
                (d / n).write_bytes(b"x")
            a, b = str(d / "a.mp4"), str(d / "b.mp4")
            wmap = {a: words(30.0, 14), b: words(60.0, 16)}
            shots = {a: [V.Shot(a, 100 + i * 3, 102.8 + i * 3, motion=5, color=.5) for i in range(12)],
                     b: [V.Shot(b, 120 + i * 3, 122.8 + i * 3, motion=5, color=.5) for i in range(12)]}

            def hist(src, t):
                v = np.zeros(64)
                v[int(t) % 64] = 1.0
                return v
            with mock.patch.object(V, "dedupe_clips", side_effect=lambda fs: fs), \
                    mock.patch.object(V, "scan_clip", side_effect=lambda f: shots[str(f)]), \
                    mock.patch.object(V, "probe_duration", return_value=300.0), \
                    mock.patch.object(V, "transcribe", side_effect=lambda f, s, du, **k: wmap[str(f)]), \
                    mock.patch.object(V, "is_real_dialogue", return_value=True), \
                    mock.patch.object(V, "color_hist", side_effect=hist):
                segs, tl = V.story_plan(d / "s.wav", d, {"beats": BEATS, "period": 0.5, "duration": 200.0,
                                                         "rms": [1.0] * 2000, "rms_hop": 0.1})
        kinds = [s.kind for s in segs]
        self.assertEqual(kinds[:2], ["dialogue", "dialogue"])
        self.assertTrue(all(k == "montage" for k in kinds[2:]) and len(kinds) > 4)
        self.assertEqual(tl["flash_s"], [tl["conversation_starts_s"][1]])
        self.assertAlmostEqual(sum(s.dur for s in segs), tl["total_s"], places=2)
        self.assertEqual(len({(s.src, round(s.start, 2)) for s in segs}), len(segs))     # no shot twice
        self.assertTrue(all(not s.bars for s in segs if s.kind == "dialogue"))      # no 21:9 bars: no gap
        self.assertNotIn("drawbox", V.seg_filter(V.Seg("dialogue", "x", 0, 0, dur=2, bars=False, gamma=1.0), 64, 36))
        self.assertIn("drawbox", V.seg_filter(V.Seg("dialogue", "x", 0, 0, dur=2, gamma=1.0), 64, 36))
        V.layout(segs, {"period": 0.5, "beats": BEATS}, tl["song_start"])
        self.assertEqual(segs[0].t0, 0.0)
        self.assertAlmostEqual(segs[2].t0, tl["dialogue_end_s"], delta=1 / 30)

    def test_no_conversation_raises_for_the_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.mp4").write_bytes(b"x")
            with mock.patch.object(V, "dedupe_clips", side_effect=lambda fs: fs), \
                    mock.patch.object(V, "scan_clip", return_value=[]), \
                    mock.patch.object(V, "probe_duration", return_value=100.0), \
                    mock.patch.object(V, "transcribe", return_value=[]):
                with self.assertRaises(V.NoConversation):
                    V.story_plan(d / "s.wav", d, {"beats": BEATS, "period": 0.5, "duration": 200.0})

    def test_flash_into_conversation_2_and_a_soft_drop_flash(self):
        ev = V.flash_events({"flash_s": [7.0], "drop_s": 20.0}, 64, 36)
        self.assertEqual([(e["f0"], e["f1"], e["peak"]) for e in ev], [(210, 214, 0.85), (600, 602, 0.6)])
        self.assertTrue(all(e["sub"] for e in ev))           # not captions

    def test_white_banner_with_black_title(self):
        im = V.banner_png("HE NEVER LEFT", 1080, 135, V.font_path())
        a = np.asarray(im.convert("RGB"))
        self.assertEqual(tuple(a[2, 2]), (255, 255, 255))
        self.assertLess(int(a.min()), 40)                     # black text drawn
        src = (HERE / "vicestyle.py").read_text()
        self.assertIn("overlay=0:{vy - bh}", src)             # bottom edge of the banner = top of the picture

    def test_pipeline_uses_the_story_edit_keeps_vice_cartel_and_the_banner(self):
        src = (HERE / "pipeline.py").read_text()
        self.assertIn("segs, story = splan()", src)
        self.assertIn('"VICE CARTEL"', src)
        self.assertNotIn("RIYIO", src)
        self.assertIn('banner=m["hook"] if story else None', src)
        self.assertIn("story=story)", src)

    def test_captions_never_r00(self):
        self.assertNotIn("R00", CP.ROTATION)
        self.assertNotIn("R00", CP.BY_ID)
        self.assertEqual(CP.get("R00")["id"], "P01")


if __name__ == "__main__":
    unittest.main()
