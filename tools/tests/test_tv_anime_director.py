"""Exercise the director loop using temporary synthetic media, never the user's tasks or GPU."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime as tv, tv_anime_director as director
from tools.tests.test_tv_anime import approve, ffmpeg, render_fixture


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class DirectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "动画 test"
        (self.root / "inputs").mkdir(parents=True)
        self.board = tv.READ(tv.EXAMPLE)
        self.board.update(schema="tv-cel/2", canvas=[96, 64])
        for name, color in zip(("look", "S01", "S02", "S02-end"), ("white", "red", "green", "blue")):
            Image.new("RGB", (96, 64), color).save(self.root / "inputs" / f"{name}.png")
        for s in self.board["shots"]:
            s.update(engine=dict(mode="FL2VA"), keys_ok=True, key_review="synthetic fixture")
        self.shot = self.board["shots"][0]
        mock = patch.object(tv.h3, "render", side_effect=render_fixture)
        self.render = mock.start()
        self.addCleanup(mock.stop)

    def shoot(self):
        return Path(tv.shoot(self.root, self.board, self.shot)["take"])

    def reshoot(self, parent="v001", run=True):
        return director.retake(self.root, self.board, "S01", parent, "测试单变量", "保留镜位", run)

    def states(self):
        return [x["next"] for x in director.next_steps(self.root, self.board)["shots"]]

    def test_no_op_unwatched_and_stale_rejected(self):
        f = self.shoot()
        self.shot["seed"] += 1
        with self.assertRaises(ValueError):
            self.reshoot()
        approve(f)
        data = tv.READ(f / "review.json")
        for change in (dict(use=[1, 99]), dict(evidence=[]), dict(listened=False), dict(verdict="repair")):
            with self.subTest(change=change):
                tv.WRITE(f / "review.json", data | change)
                with self.assertRaises(ValueError):
                    self.reshoot()
        tv.WRITE(f / "review.json", data)
        self.shot["seed"] -= 1
        self.shot["key_review"] = "only a note changed"
        self.shot["use"] = [1, 121]
        with self.assertRaisesRegex(ValueError, "生成输入未变"):
            self.reshoot()
        self.assertEqual(self.render.call_count, 1)
        data["sha256"] = "stale"
        tv.WRITE(f / "review.json", data)
        with self.assertRaises(ValueError):
            director.pack(self.root, "S01", "v001")

    def test_preserves_review_and_stops_after_one_new_take(self):
        # Earlier tasks omitted the FL2VA sampler and shot at six Turbo steps.
        tv.WRITE(self.root / "workflow.snapshot.json", {"version": 3})
        self.assertEqual(self.states(), ["shoot", "wait_pilot"])
        f = self.shoot()
        self.assertEqual(self.states(), ["pack", "wait_pilot"])
        approve(f)
        data = tv.READ(f / "review.json")
        data.update(verdict="repair", repair="动作读成掉落")
        tv.WRITE(f / "review.json", data)
        self.assertEqual(self.states()[0], "retake")
        before = {p.name: tv.digest(p) for p in f.iterdir()}
        self.shot["engine"]["steps"] = 8
        preview = self.reshoot(run=False)
        self.assertEqual(preview["plan"]["changed"], {"steps": {"before": 6, "after": 8}})
        self.assertFalse((self.root / "revisions").exists())
        result = self.reshoot()
        self.assertEqual(Path(result["take"]).name, "v002")
        self.assertEqual(tv.READ(Path(result["plan"]))["parent_review"], data)
        self.assertEqual(self.states()[0], "pack")
        self.assertEqual(before, {p.name: tv.digest(p) for p in f.iterdir()})
        with self.assertRaises(ValueError):
            self.reshoot()
        approve(Path(result["take"]))
        self.shot["engine"]["steps"] = 6
        with self.assertRaisesRegex(ValueError, "v001"):
            self.reshoot("v002")
        self.assertEqual(self.render.call_count, 2)

    def test_pack_and_aligned_comparison_never_approve(self):
        first = self.shoot()
        packet = director.pack(self.root, "S01", "v001", [38, 43])
        self.assertTrue(Path(packet["images"]).is_file())
        self.assertGreater(Path(packet["audio"]).stat().st_size, 48000*4)
        self.assertEqual(tv.READ(Path(packet["packet"]))["use"], [0, 120])
        self.assertFalse(tv.READ(Path(packet["review"]))["watched"])
        approve(first)
        self.shot["last"] = "inputs/S02-end.png"
        second = self.reshoot()
        self.assertEqual(tv.READ(Path(second["plan"]))["purpose"], "alternative")
        with self.assertRaises(ValueError):
            director.compare(self.root, "S01", "v001", "v002", [120, 0])
        result = director.compare(self.root, "S01", "v001", "v002", [40, 32])
        self.assertEqual(result["left"]["shown"], [8, 120])
        self.assertEqual(result["right"]["shown"], [0, 112])
        self.assertEqual(result["media"]["frames"], 112)
        self.assertEqual(result["right"]["diagnostic"]["peaks"][0]["frame"], 4)
        tracks = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a",
                                          "-show_entries", "stream=index", "-of", "csv=p=0", result["video"]])
        self.assertEqual(len(tracks.splitlines()), 2)
        pixels = ffmpeg("-i", result["video"], "-vf", "scale=2:2", "-frames:v", "1",
                        "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        self.assertGreater(pixels[0], pixels[1])  # left starts red
        self.assertGreater(pixels[4], pixels[5])  # right starts with the green handle
        self.assertEqual(self.states()[0], "pack")

    def test_selected_film_and_changed_use(self):
        self.board.update(shots=[self.shot], edit_frames=120)
        f = self.shoot()
        approve(f)
        self.assertEqual(self.states(), ["select"])
        tv.WRITE(f.parent / "selected.json", tv.selection(self.root, self.board, self.shot, "v001"))
        self.assertEqual(self.states(), ["selected"])
        self.assertTrue(director.next_steps(self.root, self.board)["ready_to_cut"])
        dubbed = dict(self.board, dub=[dict(frames=[2, 12], speaker="画外人", text="停！")])
        blocked = director.next_steps(self.root, dubbed)
        self.assertFalse(blocked["ready_to_cut"])
        self.assertIn("mix", blocked["cut_issue"])
        tv.cut(self.root, self.board)
        packet = director.pack(self.root, "film", "v001")
        self.assertEqual(tv.READ(Path(packet["packet"]))["edit"][0]["version"], "v001")
        self.shot["use"] = [0, 110]
        self.board["edit_frames"] = 110
        approval = tv.READ(f / "review.json")
        approval["use"] = self.shot["use"]
        tv.WRITE(f / "review.json", approval)
        tv.WRITE(f.parent / "selected.json", tv.selection(self.root, self.board, self.shot, "v001"))
        tv.cut(self.root, self.board)
        side = director.compare(self.root, "film", "v001", "v002")
        self.assertEqual(side["media"]["frames"], 120)
        self.assertEqual(side["right"]["shown"], [0, 110])
        self.board["edit_frames"] = 120
        self.shot["use"] = [1, 121]
        self.assertEqual(self.states(), ["recheck"])

    def test_worker_failure_keeps_plan_and_parent(self):
        first = self.shoot()
        approve(first)
        self.shot["seed"] += 1
        self.render.side_effect = RuntimeError("synthetic failure")
        with self.assertRaisesRegex(RuntimeError, "synthetic failure"):
            self.reshoot()
        revision = self.root / "revisions/retake/S01/v001"
        self.assertEqual(tv.READ(revision / "plan.json")["parent"], "v001")
        self.assertEqual(tv.READ(revision / "failure.json")["reason"], "synthetic failure")
        self.assertFalse((revision / "result.json").exists())
        self.assertEqual(self.states()[0], "diagnose")
        self.render.side_effect = render_fixture
        self.assertEqual(Path(self.reshoot()["take"]).name, "v003")

    def test_ref_order_drives_render_fields(self):
        original = dict(shot=dict(engine=dict(mode="Ref2VA"), frames=124, seed=1,
                                  ref_images=["a", "b"], ref_audios=["c"]),
                        canvas=[96, 64], prompt="unchanged", sha256={"a": "A", "b": "B", "c": "C"})
        fields = director.render_fields(original)
        self.assertEqual(fields["ref_audios"], ["C"])
        self.assertEqual(fields["sampler"], "standard")
        original["shot"]["ref_images"].reverse()
        self.assertNotEqual(fields, director.render_fields(original))
