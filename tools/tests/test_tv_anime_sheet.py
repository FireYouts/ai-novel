"""Offline review uses checked clips and paths only."""
from pathlib import Path
import shutil
import tempfile
import unittest

from tools import tv_anime as tv
from tools import tv_anime_plan as plan
from tools import tv_anime_sheet as sheet


class SheetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "revisions/plan/v001"
        sample = plan.example()
        self.data, self.board = sample["production"], sample["board"]

    def preview(self, stage):
        report = plan.inspect(self.root, stage, data=self.data, board=self.board)
        return sheet.render(self.root, self.folder, self.data,
                            None if stage in ("script", "story") else self.board, report)

    def test_text_only_does_not_leak_later_stages(self):
        self.data["story"]["text"] = '<script>alert("x")</script>'
        opening = self.preview("story")
        self.assertIn("&lt;script&gt;", opening)
        self.assertNotIn("<script>", opening)
        self.assertNotIn("剧本节拍", opening)
        self.assertNotIn("镜头与姿势", opening)
        self.assertIn("B02", self.preview("script"))
        self.assertFalse(self.folder.exists())

    def test_board_shows_film_and_source_frames_without_draft_images(self):
        self.board["shots"][1]["use"] = [4, 64]
        html = self.preview("board")
        self.assertIn("全片 F84 · 源 F40 · 选段 F36", html)
        self.assertIn("外婆也要玩", html)
        self.assertNotIn("<img ", html)
        self.assertNotIn("inputs/", html)
        self.assertNotIn("https:", html)

    def test_validated_selected_files_are_relative_and_quoted(self):
        self.data["assets"][0]["file"] = "inputs/选图 #01.png"
        for asset in self.data["assets"]:
            name = self.root / asset["file"]
            name.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tv.EXAMPLE_V2.with_name("look.png"), name)
            asset["review"] = "测试缩图"
        html = self.preview("assets")
        self.assertIn('href="../../../inputs/%E9%80%89%E5%9B%BE%20%2301.png"', html)
        self.assertEqual(html.count("<img "), len(self.data["assets"]))
        self.assertNotIn(str(self.root), html)

    def test_pose_slots_come_only_from_checked_files_within_task(self):
        report = plan.inspect(self.root, "board", data=self.data, board=self.board)
        name = "inputs/ok.png"
        (self.root / "inputs").mkdir()
        shutil.copyfile(tv.EXAMPLE_V2.with_name("look.png"), self.root / name)
        allowed = [name, "../elsewhere.png", "https://outside.example/art.png"]
        poses = [dict(frame=i, file=f) for i, f in enumerate(allowed + ["inputs/other.png"])]
        report.update(through="keys", art=dict(files=allowed, files_by_shot={"S01": allowed},
                                              shots={"S01": poses}))
        html = sheet.render(self.root, self.folder, self.data, self.board, report)
        self.assertEqual(html.count("<img "), 1)
        self.assertIn("../../../inputs/ok.png", html)
        self.assertNotIn("outside.example", html)
        self.assertNotIn("other.png", html)
        with self.assertRaises(ValueError):
            sheet.render(self.root, self.root.parent, self.data, self.board, report)


if __name__ == "__main__":
    unittest.main()
