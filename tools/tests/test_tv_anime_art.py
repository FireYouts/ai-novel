"""Native art checks are offline and run only against temporary drawings."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from tools import tv_anime_art as art


class ArtTests(unittest.TestCase):
    def test_jpeg_render_evidence_and_animated_asset(self):
        still = Image.new("RGB", (96, 54), "navy")
        still.save(self.root / "sample.jpg")
        self.boat["file"] = "sample.jpg"
        self.assertIn("sample.jpg", art.check_assets(self.root, self.data)["files"])
        still.save(self.root / "moving.gif", save_all=True,
                   append_images=[Image.new("RGB", still.size, "gold")])
        self.boat["file"] = "moving.gif"
        with self.assertRaisesRegex(ValueError, "需要单张选用图"):
            art.check_assets(self.root, self.data)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.data = art.templates()
        self.poses = self.data["poses"]
        self.poses["review"] = "手腕落桌后才盖住船身。"
        self.keys = self.poses["shots"][0]["keys"]
        self.sleeve, self.boat = self.data["assets"]
        for i, asset in enumerate(self.data["assets"]):
            asset["review"] = "已比对桌沿和腕宽。"
            self.draw(asset["file"], i)
        for key in self.keys:
            self.draw(key["file"], 10 + key["frame"])
        self.shot = dict(id="S01", assets=["sleeve", "boat"], frames=56, use=[0, 48],
                         engine={"mode": "FL2VA"}, keys_ok=True, key_review="袖子盖住船。",
                         refs={"layout": {"use": "桌沿"}}, first=self.keys[0]["file"],
                         guides=[dict(frame=k["frame"], file=k["file"]) for k in self.keys[1:]],
                         poses=[dict(frame=k["frame"], pose="停在桌上") for k in self.keys])
        self.board = dict(schema="tv-cel/2", shots=[self.shot], canvas=[96, 64])

    def draw(self, path, i, **kwargs):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        Image.new(kwargs.get("mode", "RGB"), kwargs.get("size", (96, 64)), i).save(file)
        return path

    def audit(self):
        return art.check_poses(self.root, self.poses, self.data, self.board)

    def test_template_is_unapproved_and_summary_is_local(self):
        with self.assertRaisesRegex(ValueError, "review"):
            art.check_assets(self.root, art.templates())
        snapshot = deepcopy(self.board)
        audit = self.audit()
        self.assertEqual(audit["files"], sorted(k["file"] for k in self.data["assets"] + self.keys))
        self.assertEqual(audit["files_by_shot"]["S01"], audit["files"])
        self.assertEqual(audit["files_by_asset"]["sleeve"], [self.sleeve["file"]])
        self.assertEqual(art.assemble(self.board, self.poses), self.board)
        self.assertEqual(snapshot, self.board)

    def test_views_are_real_and_not_used_as_motion_frames(self):
        del self.sleeve["limited"]
        with self.assertRaisesRegex(ValueError, "三视图"):
            self.audit()
        self.sleeve["views"] = {v: self.sleeve["file"] for v in ("front", "side", "back")}
        self.sleeve["views"]["side"] = "inputs/absent.png"
        with self.assertRaisesRegex(ValueError, "选用图"):
            self.audit()
        self.sleeve["views"]["side"] = self.sleeve["file"]
        self.audit()
        self.shot["first"] = self.keys[0]["file"] = self.sleeve["file"]
        with self.assertRaisesRegex(ValueError, "三视图"):
            self.audit()

    def test_actual_image_measurement_uses_selected_ruler(self):
        path = self.draw("scale.png", 3)
        self.data["scale_board"] = dict(file=path, review="同基线，袖口为基准。",
            unit_px=24, unit_cm=12, marks=[dict(id="boat", axis="x", cm=18, px=[0, 36], tolerance_px=1)])
        report = art.check_assets(self.root, self.data, self.board)
        self.assertEqual(report["scale_error_px"], {"boat": 0.0})
        self.assertIn(path, report["files"])
        self.data["scale_board"]["marks"][0]["px"][1] = 38
        with self.assertRaisesRegex(ValueError, "比例差"):
            self.audit()
        self.data["scale_board"]["marks"][0]["px"][1] = 97
        with self.assertRaisesRegex(ValueError, "起止像素"):
            self.audit()

    def test_paths_and_asset_ids(self):
        self.shot["assets"].append("other")
        with self.assertRaisesRegex(ValueError, "other"):
            self.audit()
        self.shot["assets"].pop()
        self.data["assets"].append(self.sleeve)
        with self.assertRaisesRegex(ValueError, "重复"):
            self.audit()
        self.data["assets"].pop()
        self.boat["file"] = "../outside.png"
        with self.assertRaisesRegex(ValueError, "相对路径"):
            self.audit()
        self.boat["file"] = "bad.png"
        (self.root / "bad.png").write_bytes(b"not an image")
        with self.assertRaisesRegex(ValueError, "无法读取"):
            self.audit()

    def test_input_coverage_and_readback(self):
        self.shot["keys_ok"] = False
        with self.assertRaisesRegex(ValueError, "目检"):
            self.audit()
        self.shot["keys_ok"] = True
        self.keys[-1]["frame"] = 48
        with self.assertRaisesRegex(ValueError, "越界"):
            self.audit()
        self.keys[-1]["frame"] = 47
        self.shot["guides"][1]["file"] = self.shot["first"]
        with self.assertRaisesRegex(ValueError, "接入位置"):
            self.audit()
        self.keys.pop()
        with self.assertRaisesRegex(ValueError, "F47"):
            self.audit()

    def test_candidate_updates_only_intended_bindings(self):
        self.shot["use"] = [4, 52]
        self.keys[0]["slot"] = "guide"
        self.shot.pop("guides")
        adapted = art.assemble(self.board, self.poses)
        out = adapted["shots"][0]
        self.assertEqual([g["frame"] for g in out["guides"]], [4, 22, 51])
        self.assertFalse(out["keys_ok"])
        self.assertNotIn("key_review", out)
        self.assertNotIn("guides", self.shot)
        out.update(keys_ok=True, key_review="实际原画已核。")
        self.assertEqual(art.check_poses(self.root, self.poses, self.data, adapted)
                         ["shots"]["S01"][1]["source_frame"], 22)
        self.keys[-1]["slot"] = "last"
        with self.assertRaisesRegex(ValueError, "源片端点"):
            art.assemble(self.board, self.poses)

    def test_fl2va_last_and_bad_canvas(self):
        self.shot["use"] = [0, 56]
        self.shot["poses"][-1]["frame"] = self.keys[-1]["frame"] = 55
        self.keys[-1]["slot"] = "last"
        self.shot["guides"].pop()
        out = art.assemble(self.board, self.poses)
        self.assertEqual(out["shots"][0]["last"], self.keys[-1]["file"])
        self.shot["last"] = self.keys[-1]["file"]
        self.draw(self.shot["last"], 3, mode="RGBA")
        with self.assertRaisesRegex(ValueError, "RGB PNG"):
            self.audit()

    def test_ref2va_and_external(self):
        self.shot.pop("first")
        self.shot.update(engine={"mode": "Ref2VA"}, frames=124)
        self.keys[0]["slot"] = "ref_image"
        out = art.assemble(self.board, self.poses)
        self.shot["ref_images"] = out["shots"][0]["ref_images"]
        self.assertEqual(self.audit()["shots"]["S01"][0]["slot"], "ref_image")
        self.shot.pop("guides")
        self.shot.pop("ref_images")
        self.shot.update(engine={"mode": "External"}, source="inputs/render.mp4")
        self.keys[0]["slot"] = "refs.layout"
        self.keys[1]["slot"] = self.keys[2]["slot"] = "render"
        out = art.assemble(self.board, self.poses)
        self.shot["refs"] = out["shots"][0]["refs"]
        self.assertEqual(self.audit()["shots"]["S01"][0]["slot"], "refs.layout")
        self.shot["assets"] = self.data["assets"] = []
        self.poses["shots"][0]["keys"] = []
        with self.assertRaisesRegex(ValueError, "预演"):
            self.audit()
        self.poses["shots"][0]["render"] = "预演帧已核对，程序按时间表直出。"
        self.assertEqual(self.audit()["files_by_shot"]["S01"], [])

    def test_ref2va_revision_replaces_the_requested_picture_only(self):
        self.shot.pop("first")
        self.shot.update(engine={"mode": "Ref2VA"}, frames=124,
                         ref_images=[self.sleeve["file"], self.boat["file"]])
        self.keys[0].update(slot="ref_image", picture=2)
        out = art.assemble(self.board, self.poses)
        self.shot["ref_images"] = out["shots"][0]["ref_images"]
        self.assertEqual(self.shot["ref_images"], [self.sleeve["file"], self.keys[0]["file"]])
        self.audit()
        self.keys[0]["picture"] = 1
        with self.assertRaisesRegex(ValueError, "接入位置"):
            self.audit()
        self.keys[0]["picture"] = 4
        with self.assertRaisesRegex(ValueError, "编号"):
            art.assemble(self.board, self.poses)

    def test_stale_guide_and_false_study_are_flagged(self):
        self.shot["guides"].insert(0, dict(frame=6, file=self.keys[0]["file"]))
        with self.assertRaisesRegex(ValueError, "遗留"):
            self.audit()
        self.shot["guides"].pop(0)
        self.keys[1].update(slot="study", reason="预演")
        with self.assertRaisesRegex(ValueError, "预演"):
            self.audit()
        self.shot["guides"].pop(0)
        self.assertEqual(self.audit()["shots"]["S01"][1]["slot"], "study")


if __name__ == "__main__":
    unittest.main()
