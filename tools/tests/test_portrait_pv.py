import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import portrait_pv as pv


class PortraitPVTest(unittest.TestCase):
    def setUp(self):
        self.bank = dict(images={"I001": {}, "I002": {}}, music=dict(seconds=3))
        self.shot = dict(image="I001", frames=30, intent="开场",
                         keys=[[0, .5, .5, 1], [1, .4, .5, 1.2]])
        self.plan = dict(width=1080, height=1920, fps=30, color="#123456",
                         fade=0, audio=None, shots=[self.shot])

    def test_transition_uses_handles_not_extra_time(self):
        self.plan["shots"].append(dict(self.shot, image="I002", enter="iris", transition=8))
        timeline = pv.timeline(self.plan, self.bank)
        self.assertEqual(timeline["frames"], 60)
        self.assertEqual(timeline["shots"][0]["duration"], 38)
        self.assertEqual(timeline["shots"][1]["start"], 30)
        self.assertNotIn("duration", self.shot)

    def test_invalid_cuts(self):
        for change in (dict(enter="wipe", transition=6), dict(image="I000"),
                       dict(keys=[[0, .3, .5, 1], [1, .5, 1.1, 1]]),
                       dict(fx=["unknown"]), dict(layers=[dict(self.shot, image="I005")])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                pv.timeline(dict(self.plan, shots=[dict(self.shot, **change)]), self.bank)

    def test_music_bounds(self):
        self.plan["audio"] = dict(start=2, gain=.6)
        self.assertEqual(pv.timeline(self.plan, self.bank)["frames"], 30)
        self.plan["audio"]["start"] = 2.1
        with self.assertRaises(ValueError):
            pv.timeline(self.plan, self.bank)

    def test_review_invalidated(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "preview.mp4"
            video.write_bytes(b"initial")
            pv.write_json(root/"check.json", dict(signature="plan1", sha256=pv.sha(video),
                                                 file=video.name))
            pv.match(root, "plan1")
            with self.assertRaises(ValueError):
                pv.match(root, "plan2")
            video.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                pv.match(root, "plan1")


if __name__ == "__main__":
    unittest.main()
