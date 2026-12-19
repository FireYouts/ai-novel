"""Mix a real external render with a synthetic H3 take; no GPU needed."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime as tv, tv_anime_director as director, tv_anime_animatic as animatic
from tools.tests.test_tv_anime import ffmpeg, approve, render_fixture


class V3Tests(unittest.TestCase):
    def test_snapshot_preserves_implicit_older_fl2va_takes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            flow = tv.READ(tv.tasks.SCENE_ROOT / tv.SCENE / "workflow.json")
            self.assertEqual(flow["version"], 3)
            snapshot = root / "workflow.snapshot.json"
            shot = dict(first="a.png", frames=90, seed=42, engine=dict(mode="FL2VA"))
            record = dict(shot=shot, canvas=[1344, 768], prompt="test", sha256={"a.png": "art"})
            for saved, profile in ((dict(version=3), ("turbo", 6)), (flow, ("standard", 20))):
                tv.WRITE(snapshot, saved)
                for values in (tv.inputs(shot, root), director.render_fields(record, root)):
                    self.assertEqual((values["sampler"], values["steps"]), profile)
                self.assertEqual(tv.inputs(dict(first="a.png"), root)["steps"], 6)
                for engine in (dict(mode="FL2VA", sampler="turbo", steps=8), dict(mode="Ref2VA"),
                               dict(mode="FL2VA", sampler="standard")):
                    self.assertEqual(tv.shot_profile(dict(engine=engine), root), tv.h3.profile(**engine))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_c_exercise_covers_canvas_and_passes_key_checks(self):
        flow = tv.READ(tv.tasks.SCENE_ROOT / tv.SCENE / "workflow.json")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tv.WRITE(root / "workflow.snapshot.json", flow)
            tv.sample(root, v2=True)
            board = tv.READ(root / "drafts/board.json")
            self.assertEqual(board["canvas"], [1344, 768])
            if tv.natural(root):
                with self.assertRaisesRegex(ValueError, "direction"):
                    tv.prepare(root, board, dict(board["shots"][0], keys_ok=True, key_review="fixture"))
                for shot in board["shots"]:
                    shot.update(direction=dict(intensity="B", focus="fixture", camera_reason="fixture",
                                               route="FL2VA", route_reason="fixture", risk="simple",
                                               pilot=board["pilot"]),
                                blocking=dict(approved=True, silhouette="fixture", camera_match="fixture"))
            for shot in tv.check(board).values():
                self.assertEqual(shot["engine"], tv.h3.profile())
                self.assertFalse(shot["keys_ok"])
                self.assertTrue(tv.prepare(root, board, dict(shot, keys_ok=True, key_review="fixture"))["sha256"])
            with self.assertRaises(ValueError):
                tv.sample(root, v2=True)

    def test_ref_pose_is_a_generation_input(self):
        shot = dict(engine=dict(mode="Ref2VA"), frames=124, seed=42, ref_images=["a"],
                    guides=[dict(frame=64, file="b")])
        record = dict(shot=shot, canvas=[512, 288], prompt="test", sha256={"a": "art", "b": "pose"})
        a = director.render_fields(record)
        shot["guides"][0]["frame"] = 66
        b = director.render_fields(record)
        self.assertEqual(a["guides"], [[64, "pose"]])
        self.assertEqual(b["guides"], [[66, "pose"]])
        self.assertEqual(a["ref_images"], ["art"])

    def test_flow_snapshots(self):
        for version in (1, 2, 3, 4):
            root = Path("任务/jp-tv-anime/test")
            task = dict(id="test", scene_id=tv.SCENE, steps={"intake": {}})
            with patch.object(tv.tasks, "task_directory", return_value=root), \
                 patch.object(tv, "READ", return_value=task), \
                 patch.object(tv.tasks, "task_workflow", return_value=dict(id=tv.SCENE, version=version)):
                if version < 4:
                    self.assertEqual(root, tv.project("test"))
                else:
                    with self.assertRaises(ValueError):
                        tv.project("test")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class ExternalRenderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "inputs").mkdir()
        self.board = tv.READ(tv.EXAMPLE)
        self.board.update(schema="tv-cel/2", canvas=[96, 64], edit_frames=174)
        shot, last = self.board["shots"]
        for s in self.board["shots"]:
            s.update(keys_ok=True, key_review="fixture", refs={"action": {"use": "movement"}})
        for key in ("first", "last", "seed"):
            shot.pop(key, None)
        shot.update(engine=dict(mode="External"), frames=54, use=[0, 54], description="三维外景",
                    source="inputs/预渲染.mp4", lines=[])
        last.update(engine=dict(mode="FL2VA"))
        for key, color in (("first", "white"), ("last", "blue")):
            Image.new("RGB", (96, 64), color).save(self.root / last[key])
        self.s, self.other = shot, last
        self.clip = self.root / shot["source"]
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=96x64:r=24", "-frames:v", "54",
               "-c:v", "libx264", str(self.clip))

    def test_mixed_pipeline(self):
        board, root = self.board, self.root
        tv.check(board)
        self.assertEqual(animatic.plan(root, board)["shots"][0]["parts"][0]["kind"], "video")
        with patch.object(tv.h3, "render", side_effect=render_fixture) as h3:
            for s in board["shots"]:
                out = Path(tv.shoot(root, board, s)["take"])
                if s is self.s:
                    h3.assert_not_called()
                    self.assertEqual(tv.READ(out / "render.json")["audio"], "silence")
                    with self.assertRaises(ValueError):
                        tv.selection(root, board, s, out.name)
                approve(out)
                tv.WRITE(out.parent / "selected.json", tv.selection(root, board, s, out.name))
            self.assertEqual(h3.call_count, 1)
        result = tv.cut(root, board)
        self.assertEqual(result["media"]["frames"], 174)
        self.clip.unlink()
        render_fixture(first=Path("fixture"), last=None, width=96, height=64, frames=54, output=self.clip)
        self.assertEqual(tv.prepare(root, board, self.s)["source_media"]["audio"], "original")
        with self.assertRaisesRegex(ValueError, "依据"):
            tv.selected(root, board, self.s)
        plan = director.retake(root, board, "S01", "v001", "换渲染", "机位")
        self.assertEqual(list(plan["plan"]["changed"]), ["source"])

    def test_animatic_identity_follows_timing_and_media(self):
        root, board = self.root, self.board
        for key, color in (("first", "white"), ("last", "blue")):
            Image.new("RGB", (96, 64), color).save(root / self.other[key])
        self.assertEqual(animatic.status_for_board(root, board)["state"], "render")
        data = animatic.render(root, board)
        self.s["key_review"] = "updated notes"
        self.assertEqual(animatic.status_for_board(root, board)["state"], "matched")
        self.s["use"] = [1, 54]
        board["edit_frames"] -= 1
        self.assertEqual(animatic.status_for_board(root, board)["state"], "render")
        self.s["use"] = [0, 54]
        board["edit_frames"] += 1
        Path(data["video"]).unlink()
        self.assertEqual(animatic.status_for_board(root, board)["state"], "render")
        self.clip.unlink()
        self.assertEqual(animatic.status_for_board(root, board)["state"], "missing_input")

    def test_wrong_clip_rejected(self):
        for bad in (dict(seed=1), dict(first="x.png"), dict(source="../escape.mp4"),
                    dict(source="executable.py"), dict(engine=dict(mode="External", steps=6))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tv.check(dict(self.board, shots=[self.s | bad, self.other]))
        for size, count in (([96, 64], 53), ([128, 64], 54)):
            with self.assertRaisesRegex(ValueError, "画幅或帧数"):
                tv.external_source(self.clip, size, count)
