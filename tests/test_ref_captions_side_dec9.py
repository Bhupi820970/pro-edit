import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline_lib import ref_captions as RC


class SideWhenCentreBlocked(unittest.TestCase):
    def test_two_shot_centre_faces_still_get_caption_beside(self):
        chunks = [("k", [{"raw": "TAGGERS", "s": 0.2, "e": 0.8}, {"raw": "IN", "s": 0.8, "e": 1.0}, {"raw": "POSITION", "s": 1.0, "e": 1.6}], 0.2, 1.8)]
        faces = [(0.42, 0.15, 0.58, 0.70)]
        W, H = 1920, 1080
        ev = RC.plan_events(chunks, lambda a, b: faces, W, H, 30, "t")
        self.assertTrue(ev)
        for e in ev:
            x0, x1 = e["x"], e["x"] + e["img"].size[0]
            self.assertTrue(all(RC._overlap((e["x"], e["y"], e["img"].size[0], e["img"].size[1]), f) == 0 for f in RC._px_faces(faces, W, H)))


if __name__ == "__main__":
    unittest.main()
