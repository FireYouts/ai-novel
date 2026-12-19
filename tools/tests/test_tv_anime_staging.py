"""Exercise shot routing and pilot groups without generating media."""
from copy import deepcopy
import unittest

from tools import tv_anime_staging as staging


def shot(sid, pilot, risk, route="FL2VA", intensity="B", end=42):
    row = dict(id=sid, use=[0, end], action="原稿动作", keys_ok=False)
    d = dict(intensity=intensity, focus="落脚后屈膝", camera_reason="固定看清两脚着地",
             risk=risk, route=route, route_reason="已排好触地和压膝两姿", pilot=pilot)
    if intensity in ("D", "E"):
        d["justification"] = "必须看见落差才能看懂后面的冲击"
    return staging.choose_route(row, d)


class StagingTest(unittest.TestCase):
    def setUp(self):
        self.board = dict(pilot="S50", shots=[
            shot("S01", "S50", "simple", intensity="A"),
            shot("S07", "S07", "effect", "External", end=20),
            shot("S39", "S40", "body", intensity="C"),
            shot("S40", "S40", "body", intensity="D"),
            shot("S41", "S41", "body", "Ref2VA", intensity="C"),
            shot("S50", "S50", "interaction"),
            shot("S51", "S50", "interaction"),
        ])

    def test_only_the_bound_snapshot_can_enable_staging(self):
        self.assertTrue(staging.enabled(dict(natural_direction=dict(schema="tv-natural/1"))))
        for other in ({}, {"schema": "tv-natural/1"}, {"natural_direction": True},
                      {"natural_direction": {"schema": "tv-natural/2"}}):
            self.assertFalse(staging.enabled(other))

    def test_primary_then_independent_pilots_then_their_members(self):
        original = deepcopy(self.board)
        staging.validate(self.board)
        self.assertEqual(staging.pilots(self.board), ["S50", "S07", "S40", "S41"])
        for sid, needed in (("S50", []), ("S01", ["S50"]), ("S07", ["S50"]),
                            ("S40", ["S50"]), ("S41", ["S50"]),
                            ("S39", ["S50", "S40"]), ("S51", ["S50"])):
            with self.subTest(sid=sid):
                self.assertEqual(staging.dependencies(self.board, sid), needed)
        self.assertEqual(self.board, original)
        with self.assertRaises(ValueError):
            staging.dependencies(self.board, "S99")

    def test_route_templates_keep_edits_and_leave_reference_media_to_the_director(self):
        external, fl, ref = (self.board["shots"][i] for i in (1, 3, 4))
        self.assertEqual(external["engine"], {"mode": "External"})
        self.assertEqual(external["frames"], 20)
        self.assertNotIn("first", external)
        self.assertEqual(fl["frames"], 56)
        self.assertEqual(fl["first"], "inputs/S40/00.png")
        self.assertEqual(ref["frames"], 124)
        self.assertFalse({"first", "source", "ref_videos"} & ref.keys())
        self.assertEqual(ref["use"], [0, 42])
        for route, end, frames in (("Ref2VA", 125, 141), ("FL2VA", 362, 362), ("External", 400, 400)):
            self.assertEqual(shot("S01", "S01", "body", route, end=end)["frames"], frames)
        with self.assertRaisesRegex(ValueError, "上限"):
            shot("S01", "S01", "body", end=363)

    def test_existing_shot_is_not_rewritten(self):
        old = dict(id="S01", engine={"mode": "FL2VA"}, use=[8, 54], frames=73,
                   first="inputs/author.png", camera="固定", action="退回一步")
        original = deepcopy(old)
        decision = self.board["shots"][0]["direction"]
        row = staging.choose_route(old, decision)
        self.assertEqual(row, dict(original, direction=decision))
        row["use"][0] = 2
        self.assertEqual(old, original)
        with self.assertRaisesRegex(ValueError, "不同"):
            staging.choose_route(old, dict(decision, route="External"))

    def test_missing_or_placeholder_direction_and_route_mismatch(self):
        first = self.board["shots"][0]
        original = first["direction"]
        for change in (dict(intensity="F"), dict(focus=""), dict(camera_reason="待定"),
                       dict(route_reason="TODO"), dict(route="other"), dict(route="Ref2VA"),
                       dict(risk="unknown"), dict(pilot="S99")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "S01"):
                first["direction"] = dict(original, **change)
                staging.validate(self.board)
        del first["direction"]
        with self.assertRaisesRegex(ValueError, "direction"):
            staging.validate(self.board)

    def test_accents_require_reasons_risk_and_a_representative_of_matching_intensity(self):
        lead = self.board["shots"][3]["direction"]
        for intensity in ("D", "E"):
            lead["intensity"] = intensity
            lead["justification"] = " "
            with self.assertRaisesRegex(ValueError, "justification"):
                staging.validate(self.board)
            lead["justification"] = "突出横刃接住人时的冲击"
            staging.validate(self.board)
            with self.assertRaisesRegex(ValueError, "simple"):
                shot("S40", "S40", "simple", intensity=intensity)
        lead["pilot"] = self.board["shots"][2]["direction"]["pilot"] = "S39"
        with self.assertRaisesRegex(ValueError, "D/E"):
            staging.validate(self.board)

    def test_invalid_pilot_assignments_do_not_create_cycles_or_cross_risks(self):
        for changes in ({1: "S50"}, {4: "S40"}, {1: "S40", 3: "S07", 2: "S07"},
                        {2: "S39"}, {5: "S51", 6: "S51"}, {1: "S99"}):
            board = deepcopy(self.board)
            for index, pilot in changes.items():
                board["shots"][index]["direction"]["pilot"] = pilot
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                staging.validate(board)

    def test_one_explicit_route_is_valid_and_simple_can_use_its_own_representative(self):
        board = dict(pilot="S50", shots=[shot("S01", "S01", "simple"), shot("S02", "S01", "simple"),
                                        shot("S50", "S50", "interaction")])
        staging.validate(board)
        self.assertEqual(staging.dependencies(board, "S02"), ["S50", "S01"])
