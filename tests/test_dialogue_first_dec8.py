"""BiBi Dec 8 2026 (t633u): dialogue scenes FIRST, then a 9-10 s flashback of the named lead at the END - never the
old "action -> talk -> action" beat montage (games / sports / live music may stay song-only); old-order renders that
were never posted do not go out; captions change style every line like his John Wick reference."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline_lib import story_edit as SE
from pipeline_lib import lead_face as LF
from pipeline_lib import ref_captions as RC
from pipeline_lib.publish import stock
import caption_patterns as CP
import ref_caption_styles as RS


class Order(unittest.TestCase):
    def test_flashback_is_7_to_11s_of_1_2_to_1_4s_cuts_and_1_or_2_conversations(self):
        self.assertEqual((SE.CONV_MIN, SE.CONV_MAX), (1, 2))
        self.assertTrue(7.0 <= SE.OUTRO_MIN_S < SE.OUTRO_TARGET_S < SE.OUTRO_MAX_S <= 11.0)
        grid = [i * 0.47 for i in range(300)]
        for o in (7.0, 8.3, 9.1, 10.2, 11.0):
            cuts = SE.flash_cuts(grid, 31.0, 31.0 + o)
            self.assertAlmostEqual(sum(d for d, _ in cuts), o, places=2)
            self.assertTrue(all(1.2 - 1e-6 <= d <= 1.4 + 1e-6 for d, _ in cuts), cuts)

    def test_old_beat_montage_is_gone_for_every_category(self):
        # BiBi Dec 9 (t686u/t687u): no "action - caption - action" montage anywhere, games included
        for env in ("1", "0"):
            with mock.patch.dict(os.environ, {"PRO_STORY_ONLY": env}):
                for c in ("gta", "gaming", "movie", "romance", "series", "marvel", "dc", "anime", "celebrity",
                          "comedy"):
                    self.assertFalse(SE.montage_allowed(c, {}), c)

    def test_producer_uses_the_gate(self):
        src = (ROOT / "pipeline.py").read_text()
        self.assertIn("montage_allowed(category, CFG)", src)
        self.assertIn("dialogue-first required", src)


class Stock(unittest.TestCase):
    ITEMS = [
        {"id": "old-movie", "platform": "youtube", "category": "movie", "layout": "beat-montage"},
        {"id": "older-dc", "platform": "youtube", "category": "dc"},
        {"id": "story-movie", "platform": "youtube", "category": "movie", "layout": "story"},
        {"id": "gta-montage", "platform": "youtube", "category": "gta", "layout": "beat-montage"},
        {"id": "posted-old", "platform": "youtube", "category": "movie", "layout": "beat-montage"},
    ]

    def test_old_order_never_uploads_games_included(self):
        with mock.patch.dict(os.environ, {"PRO_STORY_ONLY": "1"}):
            got = [i["id"] for i in stock.unposted_for(self.ITEMS, "youtube", {"posted-old"})]
            self.assertEqual(got, ["story-movie"])
            self.assertEqual(stock.pick_next(self.ITEMS, "youtube", set())["id"], "story-movie")
            self.assertEqual(stock.counts(self.ITEMS, set())["youtube"], 1)     # so the producer refills

    def test_manifest_carries_the_layout(self):
        rec = stock.video_record({"id": "x", "path": "/tmp/x.mp4", "layout": "story", "category": "movie"})
        self.assertEqual(rec["layout"], "story")


class Lead(unittest.TestCase):
    @staticmethod
    def _v(seed):
        v = np.random.default_rng(seed).normal(size=128)
        return v / np.linalg.norm(v)

    def test_lead_is_the_face_seen_most_and_ranks_first(self):
        hero, villain = self._v(1), self._v(2)
        jitter = lambda v, s: (v + 0.15 * self._v(s)) / np.linalg.norm(v + 0.15 * self._v(s))
        feats = [jitter(villain, 10), jitter(villain, 11)] + [jitter(hero, 20 + i) for i in range(5)]
        lead = LF.pick_lead(feats)
        self.assertGreater(LF.same(lead, hero), LF.SAME_PERSON)
        self.assertLess(LF.same(lead, villain), LF.SAME_PERSON)
        self.assertEqual(LF.shot_kind([{"feat": jitter(hero, 40)}], lead), "lead")
        self.assertEqual(LF.shot_kind([{"feat": villain}], lead), "other")
        self.assertEqual(LF.shot_kind([], lead), "other")
        self.assertEqual(LF.shot_kind([{"feat": None}], None), "single")         # no models: one-person shots
        self.assertLess(LF.RANK["lead"], LF.RANK["single"])
        self.assertLess(LF.RANK["single"], LF.RANK["other"])

    def test_story_plan_orders_the_montage_by_lead(self):
        src = (ROOT / "vicestyle.py").read_text()
        self.assertIn("_lead_kinds(chosen, pool)", src)
        self.assertIn("order.sort(key=lambda sh: LF.RANK", src)


LINES = ["Baba Yaga", "it was just a car", "a final gift from my wife", "and your son", "took that from me",
         "stole that from me", "killed that from me", "people keep asking if", "i haven't had an answer",
         "but now yeah", "i'm thinking i'm back", "human being like you", "it's a gold bracelet",
         "i don't deserve it", "just a dog", "now i'm back"]


def _chunks():
    out, t = [], 0.3
    for i, ln in enumerate(LINES):
        ws = ln.split()
        ch = [{"raw": w, "s": t + 0.35 * j, "e": t + 0.35 * j + 0.3} for j, w in enumerate(ws)]
        e = t + 0.35 * len(ws) + 0.5
        out.append((i // 3, ch, t, e))
        t = e + 0.05
    return out


class Captions(unittest.TestCase):
    def test_default_pattern_is_the_reference_mix(self):
        import tempfile
        with mock.patch.dict(os.environ, {"VICE_PIPELINE_HOME": tempfile.mkdtemp()}):
            os.environ.pop("PRO_REF_CAPTIONS", None)
            from pipeline_lib.state import State
            self.assertEqual(State().pick_pattern("youtube"), "REF")
        self.assertTrue(CP.get("REF")["ref"])
        self.assertEqual(len(CP.ROTATION), 15)
        self.assertNotIn("R00", CP.ALLOWED)

    def test_style_changes_every_line_centred_never_on_a_face(self):
        W, H, face = 1080, 1350, (0.36, 0.20, 0.62, 0.42)
        ev = RC.plan_events(_chunks(), lambda a, b: [face], W, H, 30, "vid-1")
        heads = [e for e in ev if not e.get("sub")]
        self.assertGreaterEqual(len(heads), len(LINES) - 1)
        styles = [e["style"] for e in heads]
        self.assertEqual(len(set(styles)), len(RS.STYLES))      # all 6 own styles used
        self.assertTrue(all(a != b for a, b in zip(styles, styles[1:])))
        fx = RC._px_faces([face], W, H)[0]
        for e in ev:
            box = (e["x"], e["y"], e["img"].width, e["img"].height)
            self.assertEqual(RC._overlap(box, fx), 0)
            self.assertLessEqual(abs(e["x"] + e["img"].width / 2 - W / 2), 2)
            self.assertTrue(W * 0.02 <= e["x"] and e["x"] + e["img"].width <= W * 0.98)     # QA safe area
        self.assertNotEqual([e["style"] for e in RC.plan_events(_chunks(), lambda a, b: [], W, H, 30, "vid-2")
                             if not e.get("sub")], styles)

    def test_words_appear_as_spoken_and_the_phrase_fades_out(self):
        W, H = 1080, 1350
        ch = _chunks()[1:2]
        ev = RC.plan_events(ch, lambda a, b: [], W, H, 30, "x")
        alpha = [int(np.asarray(e["img"].getchannel("A")).astype(int).sum()) for e in ev]
        self.assertTrue(ev[0]["pop"] and all(e.get("sub") for e in ev[1:]))
        peak = alpha.index(max(alpha))
        self.assertLess(alpha[0], alpha[peak] * 0.6)              # first word only at the start
        self.assertLess(alpha[-1], alpha[peak] * 0.5)             # fading out at the end
        self.assertEqual(ev[-1]["f1"], int(round(ch[0][3] * 30)))

    def test_six_own_caption_styles_with_real_fonts(self):
        self.assertEqual(len(RS.STYLES), 6)                   # BiBi Dec 9: pro-edit's own family, not Skywalker's
        for f in set(RS.FONT_FILES.values()):
            self.assertTrue((ROOT / "assets" / "fonts" / f).exists(), f)


if __name__ == "__main__":
    unittest.main()
