"""V3.13 starts with supplied documents. All art here is disposable test data."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime as tv, tv_anime_director as director, tv_anime_plan as plan


class SuppliedTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        scene = home / "scenarios" / tv.SCENE
        scene.mkdir(parents=True)
        # Exercise existing V3.13 snapshots independently of the new script option.
        flow = tv.READ(tv.tasks.SCENE_ROOT / tv.SCENE / "workflow.json")
        flow["production"].pop("ai_storyboard", None)
        flow.pop("natural_direction", None)
        flow["production"]["entry"] = ["board", "keys"]
        flow["steps"] = [s for s in flow["steps"] if s["id"] != "storyboard"]
        flow["steps"][1]["dependencies"] = ["intake"]
        tv.WRITE(scene / "workflow.json", flow)
        for key, value in (("ROOT", home), ("TASK_ROOT", home / "任务"), ("SCENE_ROOT", scene.parent)):
            swap = patch.object(tv.tasks, key, value)
            swap.start()
            self.addCleanup(swap.stop)
        with redirect_stdout(io.StringIO()) as stdout:
            tv.tasks.new_task(SimpleNamespace(scene=tv.SCENE, title="临时测试", goal="", work_id=None))
        self.id = json.loads(stdout.getvalue())["id"]
        self.root = tv.project(self.id)
        self.files = self.root / "inputs"
        self.files.mkdir()
        self.packet = dict(source="inputs/原分镜.csv", novel="inputs/小说.md", script="inputs/原剧本.txt")
        for k, p in self.packet.items():
            (self.root / p).write_text(f"原稿 {k}\n保留原名与顺序。", encoding="utf-8")

    def register(self, step, output):
        args = SimpleNamespace(task=self.id, id=step, output=output, status="completed", note=None)
        with redirect_stdout(io.StringIO()):
            tv.tasks.update_step(args)

    def next(self):
        return director.dispatch(self.root, SimpleNamespace(action="next"))["production"]["next"]

    def save_art(self):
        data = plan.read_plan(self.root)
        data.update(assets=plan.supplied.example()["production"]["assets"])
        for i, row in enumerate(data["assets"]):
            row["review"] = "测试样本"
            Image.new("RGB", (24, 12), (20 * i, 75, 99)).save(self.root / row["file"])
        tv.WRITE(self.root / plan.DOC, data)
        return data

    def test_new_manifest_and_cli(self):
        task = tv.READ(self.root / "task.json")
        snapshot = tv.tasks.task_workflow(self.root, task)
        stages = "intake assets acting animatic keys pilot takes cut finish delivery".split()
        self.assertEqual(snapshot["skills"], ["jp-tv-anime"])
        self.assertEqual(list(task["steps"]), stages)
        self.assertEqual([s["dependencies"] for s in snapshot["steps"]], [[]] + [[s] for s in stages[:-1]])
        self.assertFalse(plan.uses_short_skill(self.root))
        self.assertEqual(self.next(), "intake")
        args = ["plan", "init", self.id, "--entry", "board", "--source", self.packet["source"],
                "--novel", self.packet["novel"], "--script", self.packet["script"]]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as out:
            plan.main()
        self.assertEqual(json.loads(out.getvalue())["next"], "assets")
        self.assertFalse((self.root / "drafts/short").exists())
        self.assertEqual(self.next(), "assets")
        with self.assertRaisesRegex(ValueError, "覆盖"):
            plan.start(self.root, **self.packet)

    def test_cannot_enter_old_writing_steps_or_lose_inputs(self):
        for entry in ("idea", "novel", "script"):
            with self.assertRaisesRegex(ValueError, "作者分镜"):
                plan.start(self.root, entry)
        with self.assertRaisesRegex(ValueError, "分镜"):
            plan.start(self.root, "board")
        for bad in ("../outside.txt", "inputs/missing.txt"):
            with self.assertRaises(ValueError):
                plan.start(self.root, source=self.packet["source"], script=bad)
        plan.start(self.root, source=self.packet["source"])
        for stage in ("story", "script"):
            with self.assertRaisesRegex(ValueError, "作者原稿"):
                plan.sheet(self.root, stage)
        with self.assertRaisesRegex(ValueError, "素材"):
            self.register("assets", "brief.md")
        self.assertFalse((self.root / "revisions/plan").exists())

    def test_review_art_before_camera_and_recheck_changes(self):
        original = {p: (self.root / p).read_bytes() for p in self.packet.values()}
        plan.start(self.root, **self.packet)
        self.register("intake", "brief.md")
        data = self.save_art()
        report = plan.inspect(self.root, "assets")
        self.assertEqual(set(report["sources"]), {"board", "novel", "script"})
        self.assertEqual(len(report["files"]), 3)
        page = plan.sheet(self.root, "assets")["page"]
        html = (self.root / page).read_text(encoding="utf-8")
        for value in ("正面", "侧面", "背面", "S02 交接", "原剧本.txt", "原分镜.csv", "3 项素材"):
            self.assertIn(value, html)
        self.assertNotIn("0 镜", html)
        self.assertFalse((self.root / plan.BOARD).exists())
        self.assertEqual({p.name for p in (self.root / page).parent.iterdir()}, {"plan.json", "index.html"})
        self.assertEqual(self.next(), "assets")
        self.register("assets", Path(page).with_name("plan.json").as_posix())
        self.assertEqual(self.next(), "acting")
        tv.tasks.validate_outputs(self.root, tv.READ(self.root / "task.json"))
        self.assertEqual(original, {p: (self.root / p).read_bytes() for p in original})
        script = self.root / self.packet["script"]
        script.write_bytes("变更后的台词".encode())
        self.assertEqual(self.next(), "assets")
        with self.assertRaisesRegex(ValueError, "重新导出"):
            tv.tasks.validate_outputs(self.root, tv.READ(self.root / "task.json"))
        script.write_bytes(original[self.packet["script"]])
        data["poses"] = {}
        tv.WRITE(self.root / plan.DOC, data)
        self.assertEqual(self.next(), "acting")
        Image.new("RGB", (24, 12), "yellow").save(self.root / data["assets"][0]["file"])
        self.assertEqual(self.next(), "assets")

    def test_combined_file_and_missing_views(self):
        source = self.packet["source"]
        plan.start(self.root, source=source, novel=source, script=source)
        data = self.save_art()
        del data["assets"][0]["views"]["side"]
        with self.assertRaisesRegex(ValueError, "正侧背"):
            plan.inspect(self.root, "assets", data=data)
        with self.assertRaisesRegex(ValueError, "素材"):
            plan.inspect(self.root, "assets", data=dict(data, assets=[]))
        no_art = dict(data, assets=[], assets_note="本镜全程程序绘制")
        self.assertEqual(plan.inspect(self.root, "assets", data=no_art)["files"], {})

    def test_transfer_uses_existing_pipeline_without_beats(self):
        plan.start(self.root, "board", **self.packet)
        self.register("intake", "brief.md")
        self.save_art()
        page = plan.sheet(self.root, "assets")["page"]
        self.register("assets", Path(page).with_name("plan.json").as_posix())
        board = plan.example()["board"]
        for shot in board["shots"]:
            shot.pop("beat_id")
            shot["assets"] = ["clerk", "station", "ticket"]
        tv.WRITE(self.root / plan.BOARD, board)
        self.assertEqual(plan.inspect(self.root, "board")["frames"], 168)
        self.assertEqual(self.next(), "acting")
        self.assertFalse(director.dispatch(self.root, SimpleNamespace(action="next"))["shots"])
        self.register("acting", "brief.md")
        self.assertEqual(self.next(), "animatic")
        self.register("animatic", "brief.md")
        self.assertEqual(self.next(), "keys")
        self.assertEqual(tv.READ(self.root / plan.BOARD), board)
        plan.sheet(self.root, "board")
        # Continue from the same selections to a camera-ready pilot, without inference.
        data = plan.read_plan(self.root)
        data["poses"] = plan.example()["production"]["poses"]
        data["poses"]["review"] = "测试样本"
        board["canvas"] = [96, 64]
        for shot, pose in zip(board["shots"], data["poses"]["shots"], strict=True):
            shot.update(keys_ok=True, key_review="测试样本")
            for i, key in enumerate(pose["keys"]):
                path = self.root / key["file"]
                path.parent.mkdir(exist_ok=True)
                Image.new("RGB", (96, 64), (25 * i, 33, 47)).save(path)
        tv.WRITE(self.root / plan.DOC, data)
        tv.WRITE(self.root / plan.BOARD, board)
        self.assertEqual(plan.status(self.root)["next"], "pilot")
        plan.sheet(self.root, "keys")
        tv.prepare(self.root, board, board["shots"][0])
        tv.tasks.validate_outputs(self.root, tv.READ(self.root / "task.json"))
        board["shots"][0]["assets"].append("unknown")
        with self.assertRaisesRegex(ValueError, "unknown"):
            plan.inspect(self.root, "board", board=board)

    def test_preexisting_native_board_and_keys(self):
        board = plan.example()["board"]
        for shot in board["shots"]:
            shot["assets"] = []
        (self.root / "drafts").mkdir()
        tv.WRITE(self.root / plan.BOARD, board)
        self.assertEqual(len(director.dispatch(self.root, SimpleNamespace(action="next"))["shots"]), 3)
        self.assertEqual(plan.start(self.root, "keys")["next"], "keys")
        self.assertEqual(plan.status(self.root)["next"], "keys")
        self.assertEqual(tv.READ(self.root / plan.BOARD), board)
