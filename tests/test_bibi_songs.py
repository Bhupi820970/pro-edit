#!/usr/bin/env python3
"""BiBi's own song list (Dec 9): only BiBi's songs are picked; old songs stay in the release, unused."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from pipeline_lib import songs as S  # noqa: E402
from pipeline_lib import song_official as SO  # noqa: E402

CFG = json.loads((HERE / "config" / "pipeline.json").read_text())


class St:
    def __init__(self, recent, used=None):
        self.r, self.d = recent, {"songs": used or []}

    def recent_songs(self, days):
        return list(self.r)


class BiBiOnly(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        sd = self.tmp / "songs"
        sd.mkdir()
        recs = []
        rows = [("Old Love", "Art", "romance", False), ("Old Love 2", "Art", "romance", False),
                ("Bibi Love", "Cigarettes After Sex", "romance", True),
                ("Bibi Love 2", "Arctic Monkeys", "romance", True),
                ("FUNK POWER (Slowed)", "SUKA.", "gaming", True)]
        for i, (t, a, g, b) in enumerate(rows):
            (sd / f"id{i}.wav").write_bytes(b"0" * 2000)
            r = {"id": f"id{i}", "file": f"id{i}.wav", "title": t, "artist": a, "genres": [g],
                 "channel": "SUKA." if b else "Art"}
            if b:
                r["bibi"] = True
            recs.append(r)
        (sd / "manifest.json").write_text(json.dumps({"songs": recs}))
        self.p = patch.object(S, "home", lambda: self.tmp)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_only_bibi_songs_for_the_genre(self):
        for _ in range(6):
            r = S.pick_song(None, St([]), "romance", [], CFG, set())
            self.assertIn(r["title"], ("Bibi Love", "Bibi Love 2"))

    def test_cooldown_then_least_recently_used_bibi_song(self):
        used = [{"title": "Bibi Love 2", "artist": "Arctic Monkeys"}, {"title": "Bibi Love", "artist": "Cigarettes After Sex"}]
        r = S.pick_song(None, St(["Bibi Love - Cigarettes After Sex", "Bibi Love 2 - Arctic Monkeys"], used),
                        "romance", [], CFG, set())
        self.assertEqual(r["title"], "Bibi Love 2")

    def test_genre_without_bibi_song_uses_any_bibi_song_and_never_fetches(self):
        with patch.object(S, "download_official", side_effect=AssertionError("no fetch in BiBi mode")):
            r = S.pick_song(None, St([]), "anime", [], CFG, set())
        self.assertTrue(r["title"].startswith(("Bibi", "FUNK")))

    def test_switch_off_goes_back_to_old_stock(self):
        with patch.dict("os.environ", {"PE_BIBI_SONGS_ONLY": "0"}):
            titles = {S.pick_song(None, St([]), "romance", [], CFG, set())["title"] for _ in range(12)}
        self.assertTrue(titles & {"Old Love", "Old Love 2"})

    def test_bibi_upload_passes_official_check(self):
        self.assertTrue(SO.check({"bibi": True, "channel": "slowed reverb x", "source": "youtube"}, "x", "y")[0])
