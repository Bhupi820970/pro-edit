import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import box_fetch as b


class XLinks(unittest.TestCase):
    def test_public_x_post_allowed(self):
        self.assertTrue(b.safe_url("https://x.com/NetflixIndia/status/2127341306037071992"))
        self.assertTrue(b.safe_url("https://twitter.com/a_b/status/123456789/video/1"))

    def test_bad_x_links_rejected(self):
        for u in ("https://x.com/a/status/12;rm -rf", "https://evil.com/x.com/a/status/1234567",
                  "http://x.com/a/status/1234567", "https://x.com/a/likes", "-https://x.com/a/status/1234567"):
            self.assertIsNone(b.safe_url(u), u)

    def test_youtube_still_allowed(self):
        self.assertTrue(b.safe_url("https://www.youtube.com/watch?v=abcdefghijk"))


if __name__ == "__main__":
    unittest.main()
