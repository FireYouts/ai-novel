"""Shotcut timebase and independent readback guards, no local install needed."""
import unittest
from pathlib import Path

from tools.genshin_shotcut import mlt_in, operations, reconcile


class ShotcutTest(unittest.TestCase):
    def test_30fps_at_60_never_exposes_following_shot(self):
        for first, last in [(5727, 5787), (5839, 5904), (6029, 6084)]:
            start = mlt_in(first, 30, 60)
            self.assertEqual((start+1)//2, first)
            self.assertEqual((start+2*(last-first+1))//2, last)
        self.assertEqual(mlt_in(0, 30, 60), 0)

    def test_24fps_uses_leading_exposure(self):
        self.assertEqual(mlt_in(3780, 24, 60), 9449)
        self.assertEqual(mlt_in(3842, 24, 60), 9604)
        self.assertEqual(mlt_in(44, 60, 60), 44)

    def setUp(self):
        self.plan = dict(width=1920, height=1080, fps=60, frames=10)
        self.clips = []
        self.state = dict(profile=self.plan, shotcut_editable=True, missing_resources=[],
                          duration_frames=10, tracks=[], filters=[], links=[], subtitles=[], markers=[])
        for name, offset, hide in [("V1", 119, "2"), ("A1", 0, "1")]:
            path = str(Path(name).resolve())
            self.clips.append(dict(track=name, path=path, caption=name, length=10, offset=offset, start=0))
            item = dict(type="clip", resource=path, start_frame=0, duration_frames=10, in_frame=offset,
                        out_frame=offset+9, filters=[])
            self.state["tracks"].append(dict(name=name, filters=[], properties=dict(hide=hide), items=[item]))

    def test_inclusive_out_and_mute(self):
        ops = operations(self.clips, [])
        self.assertTrue(ops[0]["muted"])
        self.assertEqual(ops[1]["out_frame"], 128)
        self.assertEqual(ops[2]["out_frame"], 9)
        reconcile(self.state, self.plan, self.clips, [])

    def test_changed_clip_rejected(self):
        self.state["tracks"][0]["items"][0]["out_frame"] += 1
        with self.assertRaises(ValueError):
            reconcile(self.state, self.plan, self.clips, [])

    def test_extra_audio_rejected(self):
        self.state["tracks"][0]["properties"]["hide"] = "0"
        with self.assertRaises(ValueError):
            reconcile(self.state, self.plan, self.clips, [])

    def test_missing_crop_or_marker_rejected(self):
        with self.assertRaises(ValueError):
            reconcile(self.state, self.plan, self.clips, [(5, "重拍")])
        self.clips[0]["crop"] = {"left": 12}
        with self.assertRaises(ValueError):
            reconcile(self.state, self.plan, self.clips, [])
