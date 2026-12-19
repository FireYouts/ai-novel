"""Photographic timing and editorial timing must remain independently inspectable."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime_dynamics as d


def corrected(sid, entries, parent="v001"):
    return dict(mode="cel_correction", frames=len(entries), parent=f"results/{sid}/{parent}",
                exposures=entries)


def drawings(sid, holds):
    return [f"inputs/keys/v003/{sid}-{i:02}.png" for i, n in enumerate(holds) for _ in range(n)]


class ExposureTests(unittest.TestCase):
    def test_s58_thirteen_drawings_in_fifty_six_take_frames(self):
        keys = drawings("S58", [5, 4, 7, 5, 4, 3, 4, 3, 3, 4, 3, 5, 6])
        delta = [None]+[0]*55
        delta[42] = 29.94
        r = d.exposure_risks(corrected("S58", keys), changes=delta, offset=2457)
        self.assertTrue(r["manual_review_required"])
        self.assertEqual(r["exposure"]["unique"], 56)
        self.assertEqual(r["exposure"]["repeats"], 0)
        self.assertEqual(r["source_exposure"]["unique"], 13)
        self.assertEqual(r["source_exposure"]["repeats"], 43)
        self.assertEqual(r["source_exposure"]["longest_hold"], 7)
        self.assertEqual(r["source_exposure"]["film_range"], [2466, 2473])
        self.assertEqual([(e["frame"], e["kinds"]) for e in r["risks"]], [(2499, ["hold_jump"])])

    def test_s08_mixed_takes_extracts_and_skipped_frames(self):
        keys = list(range(40))
        keys[22:27] = [f"inputs/takes/S08/v001/F{n}.png" for n in (24, 25, 28, 29)] + [34]
        clip = corrected("S08", keys, "v002")
        r = d.exposure_risks(clip, use=[22, 27], offset=262, changes=[None, 1, 29.51, 1, 45.33])
        skip, switch = r["risks"]
        self.assertEqual((skip["frame"], skip["kinds"]), (264, ["source_skip"]))
        self.assertEqual((switch["frame"], switch["take_frame"]), (266, 26))
        self.assertEqual(switch["kinds"], ["source_switch", "possible_cut"])
        self.assertEqual(switch["before"]["source"], "results/S08/v001/take.mp4")
        self.assertEqual(switch["before"]["frame"], 29)
        self.assertEqual(switch["before"]["png"], keys[25])
        self.assertEqual(switch["after"], dict(source="results/S08/v002/take.mp4", frame=34))

    def test_s39_hold_then_jump_needs_review_without_guessing_motion(self):
        shot = corrected("S39", list(range(8))+drawings("S39", [4, 5, 5, 5, 5])+list(range(32, 42)))
        r = d.exposure_risks(shot, use=[8, 32], offset=8)
        self.assertEqual(r["source_exposure"]["repeats"], 19)
        self.assertEqual([e["frame"] for e in r["risks"]], [12, 17, 22, 27])
        self.assertEqual(r["risks"][0]["kinds"], ["long_hold"])
        delta = [None]+[0]*23
        delta[4] = 40.5
        result = d.exposure_risks(shot, use=[8, 32], offset=8, changes=delta)
        self.assertEqual(result["risks"][0]["kinds"], ["hold_jump", "possible_cut"])
        self.assertNotIn("verdict", result)

    def test_s07_intended_inside_shot_cut_is_a_join_not_an_alarm(self):
        shot = corrected("S07", [f"inputs/takes/S07/F{n:02}.png" for n in range(20)])
        delta = [None]+[2]*19
        delta[8] = 95.68
        self.assertEqual(d.exposure_risks(shot, changes=delta)["risks"][0]["kinds"], ["possible_cut"])
        r = d.exposure_risks(shot, offset=220, changes=delta, planned_cuts=[228])
        self.assertEqual(r["planned_cuts"], [228])
        self.assertFalse(r["risks"])
        r = d.analyze(delta, {"S07": (0, 20)}, [0, 8], {"S07": ("take", list(range(20)))},
                      {"S07": shot})
        self.assertTrue(r["joins"][0]["planned_inside_shot"])
        self.assertFalse(r["risks"])
        self.assertEqual(r["exposure_totals"]["source_exposure"]["shots"], 1)
        self.assertFalse(d.exposure_risks(dict(frames=4), changes=[None, 35, 40, 37])["risks"])

    def test_animated_bridges_are_distinct_and_bad_record_is_rejected(self):
        render = dict(corrected("S11", [0, [0, 3, 1, 3], [0, 3, 2, 3], 3]), mode="motion_repair")
        self.assertEqual(d.exposure_risks(render)["source_exposure"]["unique"], 4)
        for invalid in (True, -1, 4, "../other.png", [0, 3, 3, 3]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                d.exposure_risks(dict(render, exposures=[0, invalid, 2, 3]))
        for options in (dict(timing=[0, 4]), dict(timing=[0, True]), dict(changes=[None, 1]),
                        dict(planned_cuts=[4]), dict(use=[-1, 3])):
            with self.subTest(options=options), self.assertRaises(ValueError):
                d.exposure_risks(render, **options)
        with self.assertRaises(ValueError):
            d.exposure_risks(dict(render, exposures=[]))

    def test_archive_composes_cut_plan_or_external_table_with_render_without_live_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exports = root/"exports/v001"
            exports.mkdir(parents=True)
            movie = exports/"film.mp4"
            movie.write_bytes(b"test archive")
            d.tv.WRITE(exports/"media.json", dict(sha256=d.tv.digest(movie), frames=8, fps=24,
                                                  canvas=[64, 32]))
            shots = [dict(id="S01", use=[1, 7], version="v003"), dict(id="S02", use=[0, 2], version="v001")]
            plan = dict(exposures={"S01": [1, 1, 2, 3, 4, 6]})
            d.tv.WRITE(exports/"edit.json", dict(frames=8, shots=shots, master=dict(cut_plan=plan)))
            name = "results/S01/v003/render.json"
            (root/name).parent.mkdir(parents=True)
            d.tv.WRITE(root/name, corrected("S01", [0, 1, 1, 1, 4, 4, 6]))
            table = {"1": dict(source="results/S01/v003/take.mp4", frames=[1, 2, 3, 4, 5, 6])}
            d.tv.WRITE(root/"timing.json", table)
            with patch.object(d.scan, "probe", return_value=(8, 64, 32)), \
                    patch.object(d, "gray_changes", return_value=[None, 0, 0, 0, 15, 12, 90, 1]):
                auto = d.audit(root, "v001")
                explicit = d.audit(root, "v001", "timing.json")
                table["1"]["source"] = "opaque-legacy"
                d.tv.WRITE(root/"timing.json", table)
                old = d.audit(root, "v001", "timing.json")
                d.tv.WRITE((root/name).with_name("input.json"), dict(shot=dict(direction=dict(cuts=[4]))))
                planned = d.audit(root, "v001")
            self.assertIn(name, auto["inputs"])
            self.assertEqual(auto["exposure_totals"]["exposure"]["repeats"], 1)
            self.assertEqual(auto["exposure_totals"]["source_exposure"]["repeats"], 3)
            self.assertEqual(auto["segments"][0]["source_exposure"]["longest_hold"], 4)
            self.assertEqual(auto["exposure_totals"]["source_exposure"]["frames"], 6)
            self.assertNotIn("source_exposure", auto["segments"][1])
            self.assertIn("hold_jump", auto["risks"][0]["kinds"])
            self.assertEqual(explicit["segments"][0]["source_exposure"]["longest_hold"], 3)
            self.assertEqual(explicit["segments"][0]["exposure"]["repeats"], 0)
            self.assertNotIn("source_exposure", old["segments"][0])
            self.assertEqual(old["segments"][0]["exposure"]["source"], "opaque-legacy")
            self.assertEqual(planned["joins"][0]["frame"], 4)
            self.assertTrue(planned["joins"][0]["planned_inside_shot"])
            self.assertFalse(any(e["frame"] == 4 for e in planned["risks"]))


if __name__ == "__main__":
    unittest.main()
