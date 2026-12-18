"""The animation board keeps a single timeline through design and production."""
from copy import deepcopy
import unittest

from tools import tv_anime as tv
from tools import tv_anime_shot_bridge as design
from tools import tv_anime_story as story


class ShotDesignTests(unittest.TestCase):
    def setUp(self):
        self.board = tv.READ(tv.EXAMPLE_V2)
        self.board.update(shots=self.board["shots"][:2], edit_frames=72, dub=[])
        self.first, self.second = self.board["shots"]
        self.first.update(design.template_shot(), use=[3, 51])
        self.second.update(beat_id="B02", use=[8, 32], assets=[], camera="空镜，固定机位。")
        self.script = story.templates()["script"]
        self.script["beats"] = self.script["beats"][:2]
        self.b1, self.b2 = self.script["beats"]
        self.b2.update(frames=24, hold=0)

    def test_native_board_keeps_source_coordinates_and_does_not_approve(self):
        before = deepcopy(self.board)
        tv.check(self.board)
        plan = design.check_board(self.board, self.script)
        self.assertEqual(self.board, before)
        self.assertFalse(self.first["keys_ok"])
        self.assertEqual((plan["fps"], plan["frames"]), (24, 72))
        one, two = plan["shots"]
        self.assertEqual([one["start"], one["end"], two["start"], two["end"]], [0, 48, 48, 72])
        self.assertEqual(one["assets"], ["sleeve", "boat"])
        self.assertEqual(one["entry"], self.first["start"])
        self.assertEqual(one["exit"], self.first["end"])
        self.assertEqual(one["poses"][1]["edit_frame"], 18)
        self.assertEqual(one["poses"][1]["source_frame"], 21)
        self.assertEqual(two["poses"], [])
        self.assertEqual(plan, design.check_board(self.board, story.check_script(self.script)))

    def test_picture_only_accepts_design_without_retroactive_script(self):
        self.first.pop("beat_id")
        self.second.pop("beat_id")
        result = design.check_board(self.board)
        self.assertEqual(result["shots"][1]["assets"], [])
        with self.assertRaisesRegex(ValueError, "S01.*beat_id"):
            design.check_board(self.board, self.script)

    def test_cut_spans_a_beat_boundary_and_another_beat_continues(self):
        self.b1.update(frames=32)
        self.b2.update(frames=40)
        self.first.update(beat_id=["B01", "B02"])
        self.second.update(poses=[dict(frame=2, pose="眼神移向桌面。")])
        plan = design.check_board(self.board, self.script)
        self.assertEqual(plan["shots"][1]["poses"][0]["edit_frame"], 50)
        self.assertEqual(plan["shots"][1]["poses"][0]["source_frame"], 10)
        for ids in ("B02", ["B02", "B01"], ["B01", "B01"], "B03"):
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, "S01.*beat_id"):
                self.first["beat_id"] = ids
                design.check_board(self.board, self.script)

    def test_frames_must_match_without_rescaling_or_reordering(self):
        self.b1["frames"] = 47
        with self.assertRaisesRegex(ValueError, "71.*72"):
            design.check_board(self.board, self.script)
        self.second["use"] = [8, 31]
        with self.assertRaisesRegex(ValueError, "71.*72"):
            design.check_board(self.board)

    def test_pose_and_asset_diagnostics_name_the_offending_shot(self):
        for field, bad in [("camera", ""), ("assets", ["boat", "boat"]), ("assets", "boat"),
                           ("poses", [dict(frame=0, pose="抓住折边。", phase="contact")]),
                           ("poses", [dict(frame=2, pose="抬手。"), dict(frame=1, pose="手落下。")]),
                           ("poses", [dict(frame=True, pose="闭眼。")]),
                           ("poses", [dict(frame=48, pose="切出。")])]:
            with self.subTest(field=field, value=bad), self.assertRaisesRegex(ValueError, "S01"):
                board = deepcopy(self.board)
                board["shots"][0][field] = bad
                design.check_board(board, self.script)

    def test_dub_can_cross_a_cut_and_keep_the_line_within_its_beat(self):
        self.first["beat_id"] = ["B01", "B02"]
        self.b1["frames"] = 32
        self.b2["frames"] = 40
        self.b1["lines"] = [dict(speaker="小雨", text="没什么。", frames=12, reading="轻声急收")]
        self.b2["lines"] = [dict(speaker="外婆", text="是吗？", frames=16, reading="压着笑")]
        self.first["lines"] = [dict(speaker="小雨", text="没什么。", frames=[7, 17])]
        self.board["dub"] = [dict(speaker="外婆", text="是吗？", frames=[40, 58])]
        a, b = design.check_board(self.board, self.script)["speech"]
        self.assertEqual((a["start"], a["end"], a["planned_frames"]), (4, 14, 12))
        self.assertEqual((b["start"], b["end"], b["beat_id"]), (40, 58, "B02"))
        for replacement in [dict(text="是吧？"), dict(speaker="小雨"), dict(frames=[30, 40])]:
            with self.subTest(change=replacement), self.assertRaisesRegex(ValueError, "B02"):
                board = deepcopy(self.board)
                board["dub"][0].update(replacement)
                design.check_board(board, self.script)
        self.board["dub"] = []
        with self.assertRaisesRegex(ValueError, "漏句"):
            design.check_board(self.board, self.script)

    def test_source_cue_cannot_start_before_trim(self):
        self.first["lines"] = [dict(speaker="小雨", text="没什么。", frames=[2, 17])]
        with self.assertRaisesRegex(ValueError, "S01.*截断"):
            design.check_board(self.board)

    def test_actual_lines_preserve_script_hold_and_do_not_overlap(self):
        self.b2.update(hold=4, lines=[
            dict(speaker="小雨", text="嗯？", frames=6, reading="轻声"),
            dict(speaker="外婆", text="看。", frames=6, reading="轻声")])
        self.board["dub"] = [dict(speaker="小雨", text="嗯？", frames=[48, 55]),
                             dict(speaker="外婆", text="看。", frames=[60, 68])]
        design.check_board(self.board, self.script)
        for span, trouble in [([60, 69], "留白"), ([54, 62], "重叠")]:
            with self.subTest(interval=span), self.assertRaisesRegex(ValueError, trouble):
                self.board["dub"][1]["frames"] = span
                design.check_board(self.board, self.script)


if __name__ == "__main__":
    unittest.main()
