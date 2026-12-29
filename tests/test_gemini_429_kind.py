import json, unittest
from pipeline_lib.gemini import Gemini


def body(details):
    return json.dumps({"error": {"code": 429, "message": "You exceeded your current quota, please check your plan and billing details.",
                                 "details": details}}).encode()


class QuotaKind(unittest.TestCase):
    def test_per_minute_is_not_daily(self):
        raw = body([{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                     "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
                    {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"}])
        self.assertEqual(Gemini._quota_kind(raw), "minute")

    def test_per_day(self):
        raw = body([{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                     "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}])
        self.assertEqual(Gemini._quota_kind(raw), "day")

    def test_no_details(self):
        self.assertEqual(Gemini._quota_kind(body([])), "")

    def test_mark_minute_cools_down_only(self):
        g = Gemini.__new__(Gemini)
        g.dead_until, g.invalid, g.cooldown_s, g.log = {}, {}, 600, lambda *a, **k: None
        g._save_quota = lambda: None
        import time
        g._mark("key1", "You exceeded your current quota [limit per minute]", model="m")
        self.assertLess(g.dead_until["key1|m"] - time.time(), 700)


if __name__ == "__main__":
    unittest.main()
