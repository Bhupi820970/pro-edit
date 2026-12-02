import json, os, tempfile, unittest
from unittest.mock import patch

os.environ.setdefault("VICE_GEMINI_5XX_WAIT_S", "0")


def _g(tmp):
    from pipeline_lib import gemini
    env = {"GEMINI_API_KEY_1": "a", "GEMINI_API_KEY_2": "b", "VICE_HOME": tmp, "VICE_GEMINI_5XX_WAIT_S": "0"}
    with patch.dict(os.environ, env, clear=False), patch.object(gemini, "home", lambda: __import__("pathlib").Path(tmp)):
        g = gemini.Gemini(models=["m1", "m2"], log=lambda *a: None)
        g._available = set()
        g.list_models = lambda: None
        return g, gemini


class T(unittest.TestCase):
    def test_503_retries_then_next_model_never_parks(self):
        with tempfile.TemporaryDirectory() as tmp:
            g, gem = _g(tmp)
            seen = []
            def req(key, method, url, body=None, headers=None, timeout=0):
                m = url.split("/models/")[1].split(":")[0]; seen.append((key, m))
                if m == "m1":
                    return 503, {}, json.dumps({"error": {"message": "model overloaded, high demand"}}).encode()
                return 200, {}, json.dumps({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}).encode()
            with patch.object(gem, "home", lambda: __import__("pathlib").Path(tmp)):
                g._req = req
                self.assertEqual(g.generate([{"text": "hi"}]), "ok")
            self.assertEqual([m for _, m in seen].count("m1"), 2)   # retried once, not walked over every key
            self.assertEqual(seen[2][1], "m2")
            self.assertEqual(g.dead_until, {})

    def test_429_without_details_is_minute_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            g, gem = _g(tmp)
            with patch.object(gem, "home", lambda: __import__("pathlib").Path(tmp)):
                import time
                for _ in range(5):
                    kind = g._quota_kind(json.dumps({"error": {"message": "You exceeded your current quota"}}).encode()) or "minute"
                    g._mark("key1", "quota [limit per %s]" % kind, model="m1")
                self.assertLess(g.dead_until["key1|m1"], time.time() + 3600)

    def test_429_with_per_day_details_parks_day(self):
        from pipeline_lib.gemini import Gemini
        raw = json.dumps({"error": {"details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}]}}).encode()
        self.assertEqual(Gemini._quota_kind(raw), "day")


if __name__ == "__main__":
    unittest.main()
