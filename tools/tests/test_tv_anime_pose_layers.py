"""Synthetic geometry and transparent test plates only. Never modify a production task."""
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from PIL import Image

from tools import tv_anime as tv, tv_anime_layers as layers, tv_anime_pose as pose


MEDIA = unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "需要 FFmpeg")


def blocking():
    return dict(schema="tv-pose/1", canvas=[320, 192], frames=12,
                camera=[[0, 0, 0], [11, 11, 0]],
                events=[[0, "接触"], [5, "缓冲"], [11, "回稳"]],
                supports=dict(deck=[[0, 0, 160], [11, 22, 149]]),
                actors=[dict(id="A", bones=[45, 43], hip=[[0, 128, 74], [5, 138, 88], [11, 150, 64]],
                             legs=[dict(id=name, knee="right", ankle=[[0, x, 150]], sole=[0, 10],
                                        locks=[dict(support="deck", range=[0, 12])])
                                   for name, x in (("front", 145), ("rear", 110))])])


class PoseTests(unittest.TestCase):
    def test_moving_support_fixed_lengths_and_camera(self):
        spec = blocking()
        result = pose.analyze(spec)
        fixed = pose.analyze(spec, fixed=True)
        self.assertEqual(result["issues"], [])
        self.assertEqual(fixed["camera"][-1], [0, 0])
        self.assertEqual(result["camera"][-1], [11, 0])
        self.assertEqual(result["actors"], fixed["actors"])
        actor = result["actors"]["A"]
        self.assertEqual(actor["center_source"], "hip_proxy")
        self.assertEqual(actor["lowest_center"], 5)
        self.assertEqual(actor["deepest"]["front"]["frame"], 5)
        for i, row in enumerate(actor["timeline"]):
            self.assertEqual(row["support_span_x"], [110+2*i, 145+2*i])
            self.assertEqual(row["center_gap_x"], 0)
            for leg in row["legs"].values():
                self.assertAlmostEqual(math.dist(leg["hip"], leg["knee"]), 45)
                self.assertAlmostEqual(math.dist(leg["knee"], leg["ankle"]), 43)
                self.assertEqual(leg["sole"][1], 160-i)

    def test_bend_side_independent_center_and_liftoff(self):
        left, angle = pose.solve([10, 0], [10, 8], (5, 5), "left")
        right, other = pose.solve([10, 0], [10, 8], (5, 5), "right")
        self.assertEqual((left, right), ([7, 4], [13, 4]))
        self.assertEqual(angle, other)
        spec = blocking()
        actor = spec["actors"][0]
        actor["center"] = [[0, 104, 65], [11, 126, 54]]
        for leg in actor["legs"]:
            leg["locks"][0]["range"][1] = 8
            leg["ankle"].append([11, leg["ankle"][0][1]+22, 124])
        result = pose.analyze(spec)["actors"]["A"]
        self.assertEqual(result["center_source"], "provided")
        self.assertEqual(result["timeline"][7]["center_gap_x"], -6)
        self.assertIsNone(result["timeline"][8]["support_span_x"])
        self.assertEqual(result["timeline"][8]["legs"]["front"]["ankle"], [161, 138.25])
        self.assertIsNone(result["timeline"][8]["center_gap_x"])

    def test_inconsistent_keys_and_unreachable_geometry_are_visible(self):
        spec = blocking()
        actor = spec["actors"][0]
        actor["legs"][0]["ankle"].append([5, 150, 145])
        actor["hip"][0][2] = 20
        report = pose.analyze(spec)
        problems = {(r["frame"], r["kind"]) for r in report["issues"]}
        self.assertIn((5, "lock_mismatch"), problems)
        self.assertIn((0, "unsolved"), problems)
        rows = report["actors"]["A"]["timeline"]
        self.assertIsNone(rows[0]["legs"]["front"]["knee"])
        self.assertEqual(rows[5]["legs"]["front"]["ankle"], [155, 145])
        self.assertEqual(len(list(pose.skeleton(report))), 12)
        self.assertEqual(pose.solve([0, 0], [0, 1], (5, 2), "left"), (None, None))

    def test_reject_bad_events_tracks_and_lock_ranges(self):
        for field in (dict(events=[[12, "出画"]]), dict(camera=[[1, 1, 2], [1, 1, 4]]),
                      dict(camera=[[0, 0, float("inf")]]), dict(supports={}), dict(frames=True)):
            with self.assertRaises(ValueError):
                pose.analyze(dict(blocking(), **field))
        spec = blocking()
        spec["actors"][0]["legs"][0]["locks"].append(dict(support="deck", range=[11, 12]))
        with self.assertRaises(ValueError):
            pose.analyze(spec)

    @MEDIA
    def test_optional_debug_movie(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tv.WRITE(root / "pose.json", blocking())
            result = pose.run(root, "pose.json", report="review/check.json", preview="review/pose.mp4")
            self.assertEqual(result, tv.READ(root / "review/check.json"))
            self.assertEqual(result["preview"]["sha256"], tv.digest(root / "review/pose.mp4"))
            with self.assertRaises(ValueError):
                pose.run(root, "pose.json", report="review/check.json")


class LayerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        background = Image.new("RGB", (80, 64), "white")
        background.putpixel((32, 0), (128, 128, 128))
        background.save(self.root / "bg.png")
        for name, color in (("a", "red"), ("b", "blue"), ("deck", "black")):
            plate = Image.new("RGBA", (16, 16), color)
            plate.putpixel((0, 0), (0, 0, 0, 0))
            plate.save(self.root / (name + ".png"))
        self.sheet = dict(schema="tv-layers/1", canvas=[64, 64], frames=6, camera=[[0, 0, 0], [5, 5, 0]],
                          layers=[dict(id="bg", role="background", cells=[["bg.png", 6]],
                                       track=[[0, 0, 0], [5, -5, 0]]),
                                  dict(id="actor", role="character", cells=[["a.png", 3], ["b.png", 3]],
                                       track=[[0, 20, 8], [5, 25, 8]]),
                                  dict(id="deck", role="prop", cells=[["deck.png", 6]],
                                       track=[[0, 4, 24], [5, 19, 24]])])
        tv.WRITE(self.root / "sheet.json", self.sheet)

    def test_native_exposure_independent_tracks_and_transparency(self):
        record = layers.plan(self.root, "sheet.json", self.sheet)
        frames = list(layers.composite(self.root, record))
        self.assertEqual(len(frames), 6)
        for f, image in enumerate(frames):
            self.assertEqual(image.getpixel((32-2*f, 0))[:3], (128, 128, 128))
            self.assertEqual(image.getpixel((20, 8))[:3], (255, 255, 255))
            self.assertEqual(image.getpixel((21, 8))[:3], (255, 0, 0) if f < 3 else (0, 0, 255))
            self.assertEqual(image.getpixel((5+2*f, 24))[:3], (0, 0, 0))
            self.assertEqual(image.getpixel((4+2*f, 24))[:3], (255, 255, 255))

    def test_bad_exposures_paths_unknown_transforms_and_uncovered_edges(self):
        actor = self.sheet["layers"][1]
        for cells in ([["a.png", 7]], [["a.png", 5]], [["../outside.png", 6]], [["a.png", True]]):
            actor["cells"] = cells
            with self.assertRaises(ValueError):
                layers.plan(self.root, "sheet.json", self.sheet)
        actor["cells"] = [["a.png", 6]]
        actor["scale"] = 1.2
        with self.assertRaises(ValueError):
            layers.plan(self.root, "sheet.json", self.sheet)
        del actor["scale"]
        self.sheet["layers"][0]["track"] = [[0, 1, 0]]
        with self.assertRaisesRegex(ValueError, "F0"):
            list(layers.composite(self.root, layers.plan(self.root, "sheet.json", self.sheet)))

    @MEDIA
    def test_external_import_provenance_and_tamper(self):
        source = "inputs/render/v001.mp4"
        info = layers.render(self.root, "sheet.json", source)
        self.assertEqual(info, layers.render(self.root, "sheet.json", source, verify=True))
        self.assertEqual(info["media"], dict(codec="h264", audio="silence"))
        shot = dict(id="S01", source=source, engine=dict(mode="External"), refs={},
                    key_review="临时测试片", keys_ok=True, frames=6)
        ready = tv.prepare(self.root, dict(canvas=[64, 64], style=tv.STYLE, look={}), shot)
        self.assertEqual(ready["sha256"][source], info["sha256"])
        tv.import_render(self.root, ready, self.root / "take.mp4")
        tv.probe(self.root / "take.mp4", [64, 64], 6)
        # A V3.15 shot binds the sidecar and rechecks the original plates.
        shot.update(use=[0, 6], direction=dict(route="External", risk="body", intensity="C"),
                    blocking=dict(approved=True, silhouette="轮廓可见", camera_match="平移",
                                  joints="测试关节", support="平台", recovery="收势",
                                  previz_match="测试时点", art_prompt="透明色块",
                                  events=[dict(frame=f, action="位移", file=source) for f in (0, 3, 5)]))
        tv.direction().blocking(self.root, shot, ready["sha256"])
        self.assertIn("inputs/render/v001.layers.json", ready["sha256"])
        with self.assertRaises(ValueError):
            layers.render(self.root, "sheet.json", source)
        Image.new("RGBA", (16, 16), "green").save(self.root / "b.png")
        with self.assertRaisesRegex(ValueError, "变更"):
            tv.direction().blocking(self.root, shot, ready["sha256"])
        with self.assertRaisesRegex(ValueError, "透明"):
            layers.render(self.root, "sheet.json", "inputs/render/v002.mp4")
        self.assertFalse((self.root / "inputs/render/v002.mp4").exists())
        self.assertFalse((self.root / "inputs/render/v002.layers.json").exists())


if __name__ == "__main__":
    unittest.main()
