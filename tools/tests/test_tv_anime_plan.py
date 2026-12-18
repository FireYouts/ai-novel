"""Cross-stage checks using native camera operations. No actual model or API call."""
from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
from tools import tv_anime as tv, tv_anime_plan as p, tv_anime_director as director
from tools.tests.test_tv_anime import approve, ffmpeg


def legacy_story_workflow(minor):
    """Keep the V3.10–12 planning fields independent of the template for new films."""
    production = dict(entry=["idea", "novel", "script", "board", "keys"], idea_story_mode="novel")
    if minor >= 11:
        production["short_write"] = dict(skill="story-short-write", directory="drafts/short",
                                         kinds=["original", "fanwork"])
        if minor == 12:
            production["short_write"]["reader_review"] = True
    stages = "intake story script direction board acting animatic assets keys pilot takes cut finish delivery"
    return dict(id=tv.SCENE, version=3, production=production, steps=[dict(id=s) for s in stages.split()])


class ProductionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "drafts").mkdir()
        (self.root / "inputs").mkdir()
        ex = p.example()
        self.info, self.board = ex["production"], ex["board"]
        self.board["canvas"] = [96, 64]

    def save(self):
        tv.WRITE(self.root / p.DOC, self.info)
        tv.WRITE(self.root / p.BOARD, self.board)

    def fixtures(self, first_only=False):
        # Deliberately unrepresentative test art, never used in a production task.
        assets = self.info["assets"]
        for i, row in enumerate(assets[:2] if first_only else assets):
            Image.new("RGB", (96, 64), (220, 30*i, 35)).save(self.root / row["file"])
            row["review"] = "test"
        self.info["poses"]["review"] = "test"
        for row, shot in zip(self.info["poses"]["shots"], self.board["shots"]):
            for i, k in enumerate(row["keys"]):
                f = self.root / k["file"]
                f.parent.mkdir(exist_ok=True)
                Image.new("RGB", (96, 64), (25*i, 33, 47)).save(f)
            shot.update(keys_ok=True, key_review="test")
            if first_only:
                break
        self.save()

    def test_story_only_and_next_without_board(self):
        with patch.object(tv.tasks, "ROOT", self.root):
            p.start(self.root, "idea", 168)
            with self.assertRaisesRegex(ValueError, "覆盖"):
                p.start(self.root, "script")
        state = director.dispatch(self.root, SimpleNamespace(action="next"))
        self.assertEqual("story", state["production"]["next"])
        self.info["story"]["mode"] = "novel"
        tv.WRITE(self.root / p.DOC, self.info)
        page = p.sheet(self.root, "story")
        where = (self.root / page["page"]).parent
        self.assertEqual((where/"正文.md").read_text("utf8"), self.info["story"]["text"])
        self.assertFalse((where/"动画剧本.md").exists())
        self.assertEqual("board", p.status(self.root)["next"])

    def test_v310_delivers_novel_then_script_then_board(self):
        flow = legacy_story_workflow(10)
        task = dict(scene_id=tv.SCENE, workflow_manifest="workflow.snapshot.json",
                    steps={s["id"]: dict(status="pending") for s in flow["steps"]})
        tv.WRITE(self.root / task["workflow_manifest"], flow)
        tv.WRITE(self.root / "task.json", task)
        self.assertEqual(director.dispatch(self.root, SimpleNamespace(action="next"))["production"]["next"], "story")
        self.info["story"]["mode"] = "story"
        self.save()
        with self.assertRaisesRegex(ValueError, "小说正文"):
            p.inspect(self.root, "story")
        self.info["story"]["mode"] = "novel"
        self.save()
        (self.root / "brief.md").write_text("仅登记人物", encoding="utf8")
        task["steps"]["story"] = dict(status="completed", output="brief.md")
        with self.assertRaisesRegex(ValueError, "正文.md"):
            tv.tasks.validate_animation_step(self.root, task, "story")
        for step, after, name in (("story", "script", "正文.md"), ("script", "board", "动画剧本.md")):
            where = Path(p.sheet(self.root, step)["page"]).parent
            self.assertEqual(step, p.status(self.root)["next"])
            with self.assertRaisesRegex(ValueError, name):
                p.inspect(self.root, after)
            task["steps"][step] = dict(status="completed", output=(where / name).as_posix())
            tv.tasks.validate_animation_step(self.root, task, step)
            tv.WRITE(self.root / "task.json", task)
        self.assertEqual(p.inspect(self.root, "board")["frames"], 168)
        self.info["story"]["text"] += "后记"
        self.save()
        with self.assertRaisesRegex(ValueError, "正文.md"):
            tv.tasks.validate_outputs(self.root, task)
        self.assertEqual("story", p.status(self.root)["next"])

    def test_old_snapshot_allows_story_mode(self):
        tv.WRITE(self.root / "task.json", dict(scene_id=tv.SCENE, workflow_manifest="workflow.snapshot.json"))
        tv.WRITE(self.root / "workflow.snapshot.json", dict(production={}))
        self.info["story"]["mode"] = "story"
        self.save()
        self.assertEqual(p.inspect(self.root, "board")["frames"], 168)

    def test_existing_script_does_not_need_story_or_allow_changed_dialogue(self):
        (self.root/"inputs/定稿.md").write_text("她说，快回来。", encoding="utf8")
        script = self.info["script"]
        script["beats"][0]["lines"] = [dict(speaker="她", reading="急促", text="快回来。", frames=22)]
        self.info = dict(entry="script", source="inputs/定稿.md", script=script)
        self.save()
        self.assertEqual(p.inspect(self.root, "script")["frames"], 168)
        script["beats"][0]["lines"][0]["text"] = "快回去。"
        self.save()
        with self.assertRaisesRegex(ValueError, "原文"):
            p.inspect(self.root, "script")

    def test_time_budget_and_reuse_entry(self):
        self.save()
        self.assertEqual(p.inspect(self.root, "board")["frames"], 168)
        self.info.update(frames=167)
        self.save()
        with self.assertRaisesRegex(ValueError, "167"):
            p.inspect(self.root, "board")
        self.info = {"entry":"board"}
        for s in self.board["shots"]:
            s.pop("beat_id")
        self.save()
        self.assertEqual(3, len(p.inspect(self.root, "board")["shots"]))

    def test_already_reviewed_keys_no_double_entry(self):
        self.fixtures()
        self.info = dict(entry="keys")
        for s in self.board["shots"]:
            for field in ("assets", "poses", "camera", "beat_id"):
                del s[field]
        self.save()
        report = p.inspect(self.root, "keys")
        self.assertEqual(report["art"]["shots"]["S01"][1]["source_frame"], 18)
        self.assertTrue((self.root / p.sheet(self.root, "keys")["page"]).exists())
        self.assertEqual(tv.READ(self.root / p.BOARD), self.board)
        self.board["shots"][0]["keys_ok"] = False
        self.save()
        with self.assertRaisesRegex(ValueError, "核准"):
            p.inspect(self.root, "keys")

    def test_pilot_does_not_need_future_drawings(self):
        self.fixtures(first_only=True)
        shot = self.board["shots"][0]
        ready = tv.prepare(self.root, self.board, shot)
        self.assertIn("inputs/boat.png", ready["sha256"])
        self.assertNotIn("inputs/blue.png", ready["sha256"])
        with self.assertRaises((ValueError, OSError)):
            p.inspect(self.root, "keys")
        trial = deepcopy(shot)
        trial["id"] = "S99"
        standalone = dict(self.board, shots=[trial], pilot="S99", edit_frames=48)
        self.assertTrue(tv.prepare(self.root, standalone, trial)["sha256"])

    def test_art_hash_composition_and_review(self):
        self.fixtures()
        root, board = self.root, self.board
        first = board["shots"][0]
        before = tv.prepare(root, board, first)
        self.assertEqual(p.status(root)["next"], "pilot")
        Image.new("RGB", (96,64), "yellow").save(root/"inputs/boat.png")
        self.assertNotEqual(before, tv.prepare(root, board, first))
        where = (root/p.sheet(root, "keys")["page"]).parent
        jobs = tv.READ(where/"drawing.json")
        self.assertEqual(jobs["assets"][0]["shots"], ["S01","S02","S03"])
        self.assertIn("袖缘", jobs["shots"][0]["stills"][1]["prompt"])
        self.assertIn("蓝船", (where/"动画剧本.md").read_text("utf8"))
        self.assertEqual((where/"正文.md").read_text("utf8"), self.info["story"]["text"])
        self.info["poses"]["shots"][0]["keys"][0]["file"] = "inputs/revised.png"
        self.save()
        new = tv.READ(root/p.assemble(root)["candidate"])
        self.assertFalse(new["shots"][0]["keys_ok"])
        self.assertEqual(tv.READ(root/p.BOARD), board)
        with self.assertRaisesRegex(ValueError, "接入|冲突"):
            tv.prepare(root, board, first)

    def test_trimmed_anchor_is_not_on_screen(self):
        shot = self.board["shots"][0]
        shot["last"] = "inputs/offcut.png"
        self.save()
        self.assertEqual(p.inspect(self.root, "board")["outside_cut"],
                         [dict(id="S01", source_frame=55, file=shot["last"])])
        second = self.board["shots"][1]
        second.update(first=shot["last"], use=[2,62])
        self.save()
        issue, = p.inspect(self.root, "board")["cut_review"]
        self.assertEqual((issue["left_frame"], issue["right_frame"]), (47, 2))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_native_external_take_cut_verify_and_changed_source(self):
        root, board = self.root, self.board
        s = board["shots"][0]
        for key in ("first","guides","seed"):
            s.pop(key)
        s.update(engine=dict(mode="External"), source="inputs/test.mp4", frames=48,
                 assets=[], keys_ok=True, key_review="fixture")
        board.update(shots=[s], edit_frames=48)
        self.info.update(frames=48, assets=[], script=dict(beats=self.info["script"]["beats"][:1]),
                         poses=dict(pilot="S01", review="fixture",
                                    shots=[dict(id="S01", keys=[], render="程序镜试验")]))
        self.save()
        ffmpeg("-f","lavfi","-i","testsrc2=s=96x64:r=24","-frames:v","48",
               "-c:v","libx264",str(root/s["source"]))
        take = Path(tv.shoot(root, board, s)["take"])
        approve(take)
        tv.WRITE(take.parent/"selected.json", tv.selection(root, board, s, take.name))
        cut = Path(tv.cut(root, board)["candidate"]).parent
        approve(cut)
        receipt = tv.verify(root, board, cut.name)
        self.assertIn("production_hash", receipt["edit"])
        self.info["story"]["text"] += "远处一声汽笛。"
        self.save()
        with self.assertRaisesRegex(ValueError, "依据"):
            tv.verify(root, board, cut.name)


if __name__ == "__main__":
    unittest.main()
