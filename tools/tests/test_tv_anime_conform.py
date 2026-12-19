"""Keep selection checks in partial edits while preserving the full board."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import tv_anime as tv


class PartialCut(unittest.TestCase):
    def setUp(self):
        self.plan = dict(through="S02", reason="停拍", canvas=[192, 108], crop_xywh=[0, 10, 128, 72])
        self.shots = [dict(id=f"S0{i}", use=[1, 4]) for i in range(1, 4)]
        self.board = dict(schema="tv-cel/2", canvas=[128, 96], edit_frames=9, shots=self.shots,
                          cut_plan=self.plan, mix=dict(mode="replace", source="声音", file="mix.wav"))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/"mix.wav").write_bytes(b"test")

    def edit(self):
        with patch.object(tv, "selected", side_effect=lambda r,b,s: s), patch.object(
                tv.subprocess,"check_output",return_value=b'{"streams":[{"duration":"0.25"}]}'):
            return tv.edl(self.root,self.board)

    def test_range(self):
        edit = self.edit()
        self.assertEqual(edit["frames"],6)
        self.assertEqual(edit["shots"],self.shots[:2])
        self.assertEqual(len(self.board["shots"]),3)
        self.assertEqual(edit["master"]["canvas"],[192,108])
        self.plan["through"] = "S09"
        with self.assertRaises(ValueError):
            self.edit()

    def test_exposures_and_framing(self):
        for mapping in ({"S01":[0,2,3]}, {"S02":[1,2]}, {"S01":[2,1,3]}, {"S03":[1,2,3]}):
            self.plan["exposures"] = mapping
            with self.assertRaises(ValueError):
                self.edit()
        self.plan["exposures"] = {"S02":[1,1,3]}
        self.edit()
        self.plan["crop_xywh"] = [0,26,128,72]
        with self.assertRaises(ValueError):
            self.edit()

    def test_subtitle_invalidates_edit(self):
        self.plan["subtitles"] = "speech.srt"
        file = self.root/"speech.srt"
        file.write_bytes(b"before")
        old = self.edit()
        file.write_bytes(b"after")
        self.assertNotEqual(old,self.edit())
