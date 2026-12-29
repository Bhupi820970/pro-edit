#!/usr/bin/env python3
"""BiBi Dec 9: pro-edit downloaders work like Skywalker's - a shared claim register so 3 downloaders never take
the same video or scene, --start-at for extra downloaders, and the render's dialogue check at download time."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import box_fetch as B  # noqa: E402
from pipeline_lib import clip_claims as CC  # noqa: E402

_CLEAN = patch("pipeline_lib.overlay_check.check_clip", return_value=(True, "clean", {}))


def _e(i, title, ch="Movieclips"):
    vid = f"{i:011d}"[-11:]
    return {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "title": title, "channel": ch,
            "verified": True, "duration": 180}


def _box(td, start_at=0):
    a = SimpleNamespace(repo="x/y", dir=Path(td), cookies_from_browser=None, no_gemini=True, dry_run=True,
                        start_at=start_at)
    return B.Box(a)


def _fake_ytdlp(calls):
    def f(args, timeout=1800):
        out = args[args.index("-o") + 1]
        calls.append(out)
        Path(out.replace("%(ext)s", "mkv")).write_bytes(b"x")
        return True, ""
    return f


class Register(unittest.TestCase):
    def test_claim_is_exclusive_and_done_is_never_retaken(self):
        self.assertTrue(CC.claim_video("abc"))
        with patch.object(CC.os, "getpid", return_value=os.getpid() + 1), patch.object(CC, "_alive", return_value=True):
            self.assertFalse(CC.claim_video("abc"))      # other live downloader -> no
        CC.finish_video("abc")
        self.assertFalse(CC.claim_video("abc"))          # finished by anyone -> never again

    def test_dead_downloader_claim_is_freed(self):
        with patch.object(CC.os, "getpid", return_value=999999):
            self.assertTrue(CC.claim_video("zzz"))
        with patch.object(CC, "_alive", return_value=False):
            self.assertTrue(CC.claim_video("zzz"))

    def test_fingerprints_are_shared(self):
        CC.name_uploaded("vid1", [1, 2, 3])
        self.assertEqual(CC.shared_fingerprints()["clips"]["vid1"], [1, 2, 3])


class Fetch(unittest.TestCase):
    def setUp(self):
        p = patch.object(B, "video_size", return_value=(1920, 1080))
        p.start()
        self.addCleanup(p.stop)

    def _run(self, box, cands, calls, limit=10):
        with _CLEAN, patch.object(B.S, "list_channel", return_value=[]), \
                patch.object(B.S, "search_youtube", return_value=cands), \
                patch.object(B.S, "ytdlp", side_effect=_fake_ytdlp(calls)), \
                patch.object(B.Box, "manifest", return_value={"clips": []}), \
                patch.object(B, "title_key", return_value=""), \
                patch.object(B, "free_gb", return_value=50.0):
            return box.fetch("movie", limit, use_gemini=False)

    def test_video_taken_by_other_downloader_is_skipped(self):
        cands = [_e(1, "Heat (1995) - Bank Scene | Movieclips"), _e(2, "Collateral (2004) - Club Scene | Movieclips")]
        with patch.object(CC.os, "getpid", return_value=os.getpid() + 7):
            CC.claim_video(cands[0]["id"])                    # another live downloader has it
        calls = []
        with tempfile.TemporaryDirectory() as td, patch.object(CC, "_alive", return_value=True):
            recs = self._run(_box(td), cands, calls)
        self.assertEqual([r["id"] for r in recs], [cands[1]["id"]])
        self.assertEqual(len(calls), 1)

    def test_same_scene_uploaded_by_other_downloader_is_rejected(self):
        h = [11, 22, 33, 44, 55, 66]
        CC.name_uploaded("otherdl0001", h)
        c = _e(3, "Heat (1995) - Bank Scene | Movieclips")
        with tempfile.TemporaryDirectory() as td, \
                patch("pipeline_lib.overlay_check.check_clip", return_value=(True, "clean", {"dhash": h})):
            box = _box(td)
            with patch.object(B.S, "list_channel", return_value=[]), \
                    patch.object(B.S, "search_youtube", return_value=[c]), \
                    patch.object(B.S, "ytdlp", side_effect=_fake_ytdlp([])), \
                    patch.object(B.Box, "manifest", return_value={"clips": []}), \
                    patch.object(B, "title_key", return_value=""), \
                    patch.object(B, "free_gb", return_value=50.0):
                recs = box.fetch("movie", 5, use_gemini=False)
            self.assertEqual(recs, [])
            self.assertIn("same scene as otherdl0001", box.box_rejects[c["id"]]["reason"])

    def test_start_at_rotates_candidates(self):
        cands = [_e(i, f"Film{i} (2001) - Scene | Movieclips") for i in range(1, 5)]
        calls = []
        with tempfile.TemporaryDirectory() as td:
            recs = self._run(_box(td, start_at=2), cands, calls, limit=1)
        self.assertEqual(recs[0]["id"], cands[2]["id"])

    def test_dialogue_gate_rejects_music_bed_clip_at_download(self):
        cands = [_e(1, "Heat (1995) - Bank Scene | Movieclips"), _e(2, "Collateral (2004) - Club Scene | Movieclips")]
        verdict = {cands[0]["id"]: (False, "no real dialogue scene (music bed)"), cands[1]["id"]: (True, "ok")}
        calls = []
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {"BOX_DIALOGUE_GATE": "1"}), \
                patch.object(B, "dialogue_gate", side_effect=lambda f, cat: verdict[Path(f).stem]):
            box = _box(td)
            recs = self._run(box, cands, calls)
            self.assertEqual([r["id"] for r in recs], [cands[1]["id"]])
            self.assertIn("music bed", box.box_rejects[cands[0]["id"]]["reason"])
            self.assertFalse((Path(td) / f"{cands[0]['id']}.mkv").exists())

    def test_dialogue_gate_uses_render_check(self):
        win = {"src": "a.mkv", "s": 1.0, "e": 6.0, "score": 5, "nw": 12, "p": 0.9, "spans": []}
        with patch.dict(os.environ, {"BOX_DIALOGUE_GATE": "1"}), \
                patch("vicestyle.probe_duration", return_value=60.0), \
                patch("vicestyle.transcribe", return_value=[{"w": "hi"}]), \
                patch("pipeline_lib.story_edit.conversation_candidates", return_value=[win]), \
                patch("vicestyle.is_real_dialogue", return_value=False):
            ok, why = B.dialogue_gate(Path("a.mkv"), "movie")
        self.assertIs(ok, False)
        with patch.dict(os.environ, {"BOX_DIALOGUE_GATE": "1"}), \
                patch("vicestyle.probe_duration", return_value=60.0), \
                patch("vicestyle.transcribe", return_value=[{"w": "hi"}]), \
                patch("pipeline_lib.story_edit.conversation_candidates", return_value=[win]), \
                patch("vicestyle.is_real_dialogue", return_value=True):
            ok, _ = B.dialogue_gate(Path("a.mkv"), "movie")
        self.assertIs(ok, True)
        with patch.dict(os.environ, {"BOX_DIALOGUE_GATE": "1"}), \
                patch("vicestyle.probe_duration", side_effect=RuntimeError("no ffprobe")):
            ok, _ = B.dialogue_gate(Path("a.mkv"), "movie")
        self.assertIsNone(ok)                                  # could not run -> clip kept

    def test_extra_downloader_does_not_publish_heartbeat(self):
        with tempfile.TemporaryDirectory() as td:
            box = _box(td, start_at=1)
            box.a.dry_run = False
            with patch.object(B.Box, "upload") as up:
                box.heartbeat({})
            up.assert_not_called()


if __name__ == "__main__":
    unittest.main()
