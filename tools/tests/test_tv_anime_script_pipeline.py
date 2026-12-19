"""Rehearse all V3.16 stages in a disposable task, from the 蓝票夹 script.

The script, storyboard and text critique are real fixtures. Colour plates,
test tones and review records only exercise the contract. No inference,
production sign-offs or user media are involved.
"""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime as tv, tv_anime_acting as acting, tv_anime_animatic as animatic
from tools import tv_anime_plan as plan, tv_anime_staging as staging
from tools.tests.test_tv_anime import ffmpeg
from tools.tests.test_tv_anime_storyboard import EPISODE, FIXTURE


def stand_in(*, first, output, frames, **kwargs):
    """Use the fixture clip instead of running the FL2VA worker."""
    shutil.copyfile(first.with_name("test.mp4"), output)
    return dict(mode="FL2VA", frames=frames, fixture=True)


def review_fixture(folder, span, evidence):
    path = folder / "review.json"
    record = tv.READ(path)
    record.update(watched=True, listened=True, verdict="pass",
                  checks=dict.fromkeys(record["checks"], "fixture"),
                  playback=dict(speed=1, continuous=True, range=span, method="fixture", observation="testsrc2"),
                  evidence=[dict(frame=f, seen="testsrc2", heard="test tone") for f in evidence])
    if "supervision" in record:
        record["supervision"] = dict.fromkeys(record["supervision"], "fixture")
    else:
        record.update(joins_seen=record["joins"], sequence_review="fixture")
    tv.WRITE(path, record)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class ScriptPipelineTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        scene = home / "scenarios" / tv.SCENE
        scene.mkdir(parents=True)
        shutil.copyfile(tv.tasks.SCENE_ROOT / tv.SCENE / "workflow.json", scene / "workflow.json")
        swap = patch.multiple(tv.tasks, ROOT=home, TASK_ROOT=home / "任务", SCENE_ROOT=scene.parent)
        swap.start()
        self.addCleanup(swap.stop)
        with redirect_stdout(io.StringIO()) as stdout:
            tv.tasks.new_task(SimpleNamespace(scene=tv.SCENE, title="蓝票夹流程测试", goal="", work_id=None))
        self.task = json.loads(stdout.getvalue())["id"]
        self.root = tv.project(self.task)
        self.assertTrue(tv.natural(self.root))

    def register(self, step, output, note=None):
        with redirect_stdout(io.StringIO()):
            tv.tasks.update_step(SimpleNamespace(task=self.task, id=step, status="completed",
                                                 output=output, note=note))

    def script_and_assets(self):
        root = self.root
        shutil.copytree(FIXTURE / "inputs", root / "inputs")
        plan.start(root, "script", script="inputs/漫剧剧本.md", novel="inputs/小说.md")
        self.register("intake", "inputs/漫剧剧本.md")
        shutil.copytree(FIXTURE / EPISODE, root / EPISODE)
        with self.assertRaisesRegex(ValueError, "directing.json"):
            plan.sheet(root, "storyboard")
        example = Path(__file__).resolve().parents[2] / ".agents/skills/jp-tv-anime/references/directing-example.json"
        shutil.copyfile(example, root / "drafts/directing.json")
        exported = plan.sheet(root, "storyboard")["plan"]
        folder = (root / exported).parent
        self.assertIn("米白袖", (folder / "导演分镜.md").read_text(encoding="utf8"))
        self.assertIn("空手停九格", (folder / "评审提示.txt").read_text(encoding="utf8"))
        for name in ("critic.json", "审查.md"):
            shutil.copyfile(FIXTURE / "results/站台交接" / name, folder / name)
        human = folder / "导演分镜.md"
        original = human.read_bytes()
        human.write_text("stale", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "导演分镜"):
            self.register("storyboard", exported)
        human.write_bytes(original)
        self.register("storyboard", exported)
        data = plan.read_plan(root)
        data["assets"] = tv.READ(root / exported)["assets"]
        for i, asset in enumerate(data["assets"]):
            file = f"inputs/art-{i}.png"
            Image.new("RGB", (32, 32), (i * 40, 15, 70)).save(root / file)
            asset.update(file=file, scale="fixture", review="fixture")
            if asset["id"] == "人物·站务员":
                asset["views"] = dict(front=file, side=file, back=file)
            if asset["id"] == "人物·旅客":
                asset["limited"] = "手腕与袖口"
        tv.WRITE(root / plan.DOC, data)
        self.register("assets", Path(plan.sheet(root, "assets")["page"]).with_name("plan.json").as_posix())
        return tv.READ(folder / "board.draft.json")

    def route_shots(self, board):
        root = self.root
        sound = "inputs/tone.wav"
        frames = board["edit_frames"]
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
               "-af", f"atrim=end_sample={frames * acting.SPF}", str(root / sound))
        board.update(canvas=[96, 64], pilot="S03", look=plan.example()["board"]["look"],
                     dub=[dict(speaker="旅客", text="等一下！", frames=[8, 24])],
                     animatic_audio=[dict(file=sound, frames=[0, frames])],
                     mix=dict(mode="replace", file=sound, source="test tone"))
        data = plan.read_plan(root)
        data["poses"] = dict(pilot=board["pilot"], review="fixture", shots=[])
        for i, draft in enumerate(board["shots"]):
            hands = i >= 2
            d = dict(intensity="A" if i == 1 else "B", focus=draft["action"],
                     camera_reason="固定看手指的握点" if hands else "留出视线转向的空间",
                     route="External" if hands else "FL2VA", route_reason="票夹与双手同步" if hands else "小幅转面",
                     risk="interaction" if hands else "simple", pilot="S03" if hands else "S01")
            if not hands:
                d["lock_test"] = "fixture: compare the platform and hands to locked plate"
            shot = staging.choose_route(draft, d)
            sid = shot["id"]
            (root / "inputs" / sid).mkdir()
            clip = shot.get("source", f"inputs/{sid}/test.mp4")
            ffmpeg("-f", "lavfi", "-i", "testsrc2=s=96x64:r=24",
                   "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                   "-t", str(shot["frames"] / tv.FPS), "-c:v", "libx264", "-c:a", "aac", str(root / clip))
            png = f"inputs/{sid}/00.png"
            ffmpeg("-i", str(root / clip), "-frames:v", "1", str(root / png))
            key = dict(frame=0, file=png, slot="render" if hands else "first")
            data["poses"]["shots"].append(dict(id=sid, keys=[key]))
            proof = dict(silhouette="fixture", camera_match="fixture", style_match="fixture", approved=False)
            if hands:
                proof.update(joints="fixture", support="fixture", recovery="fixture",
                             previz_match="fixture", art_prompt="fixture",
                             events=[dict(frame=f, file=clip, action=action) for f, action in
                                     ((0, "起势"), (20, "共持"), (shot["frames"]-1, "回稳"))])
            else:
                shot.update(seed=i, animatic=dict(file=clip, method="fixture"))
            shot.update(description="Japanese 2D cel-shaded test shot.", blocking=proof)
            board["shots"][i] = shot
        tv.WRITE(root / plan.DOC, data)
        tv.WRITE(root / plan.BOARD, board)
        self.assertEqual(plan.inspect(root, "board")["frames"], 218)
        self.assertEqual(staging.pilots(board), ["S03", "S01"])

    def rehearsal(self, board):
        root = self.root
        cues = dict(dialogue=board["mix"]["file"],
                    speech=[dict(range=[8, 24], text="等一下！", intent="画右画外声")],
                    gaze=[dict(range=[8, 14], intent="先看向画右")],
                    turn=[dict(range=[14, 38], intent="头随后转向来人")])
        tv.WRITE(root / "drafts/acting.json", cues)
        (root / "results").mkdir(exist_ok=True)
        tv.WRITE(root / "results/acting.json", acting.audit(root, board, cues))
        self.register("acting", "results/acting.json")
        preview = animatic.render(root, board)
        self.assertEqual(preview["media"]["frames"], 218)
        self.assertEqual(preview["audio_cues"], 1)
        self.assertEqual(animatic.status_for_board(root, board)["state"], "matched")
        self.register("animatic", Path(preview["timeline"]).relative_to(root).as_posix())
        for shot in board["shots"]:
            shot.update(keys_ok=True, key_review="fixture")
            shot["blocking"]["approved"] = True
        tv.WRITE(root / plan.BOARD, board)
        self.assertEqual(acting.status_for_board(root, board)["status"], "current")
        original = board["shots"][0]["action"]
        board["shots"][0]["action"] = "不同的回应节拍"
        self.assertEqual(acting.status_for_board(root, board)["status"], "stale")
        board["shots"][0]["action"] = original
        self.assertEqual(acting.status_for_board(root, board)["status"], "current")
        keys = Path(plan.sheet(root, "keys")["page"]).with_name("plan.json")
        self.register("keys", keys.as_posix())
        self.assertEqual(plan.status(root)["next"], "pilot")

    @patch.object(tv.h3, "render", side_effect=stand_in)
    def test_script_to_delivery(self, render):
        root = self.root
        board = self.script_and_assets()
        self.route_shots(board)
        self.rehearsal(board)
        shots = tv.check(board)
        ready = tv.prepare(root, board, shots["S03"])
        self.assertIn("drafts/directing.json", ready["sha256"])
        del shots["S03"]["blocking"]["style_match"]
        with self.assertRaisesRegex(ValueError, "style_match"):
            tv.prepare(root, board, shots["S03"])
        shots["S03"]["blocking"]["style_match"] = "fixture"
        choices = tv.READ(root / "drafts/directing.json")
        original = choices["shots"][0]["cut"]
        choices["shots"][0]["cut"] = "未审过的新切点"
        tv.WRITE(root / "drafts/directing.json", choices)
        with self.assertRaisesRegex(ValueError, "重新导出"):
            tv.prepare(root, board, shots["S03"])
        choices["shots"][0]["cut"] = original
        tv.WRITE(root / "drafts/directing.json", choices)
        self.assertEqual(len(ready["blocking"]["events"]), 3)
        for sid in ("S03", "S01", "S04", "S02"):
            shot = shots[sid]
            take = Path(tv.shoot(root, board, shot)["take"])
            events = [e["frame"] for e in shot["blocking"].get("events", [])]
            review_fixture(take, shot["use"], events or [0])
            tv.WRITE(take.parent / "selected.json", tv.selection(root, board, shot, take.name))
            if sid == "S03":
                with self.assertRaisesRegex(ValueError, "S01"):
                    self.register("pilot", "results/S03/selected.json")
                with self.assertRaisesRegex(ValueError, "S01"):
                    tv.shoot(root, board, shots["S02"])
                render.assert_not_called()
            elif sid == "S01":
                self.register("pilot", "results/S03/selected.json")
        self.assertEqual(render.call_count, 2)
        self.register("takes", "results/S02/selected.json")
        cut = Path(tv.cut(root, board)["candidate"]).parent
        version = cut.relative_to(root).as_posix()
        self.register("cut", f"{version}/edit.json")
        review_fixture(cut, [0, 218], [0, 72, 73, 117, 118, 164, 165, 217])
        self.register("finish", f"{version}/film.mp4", note="流程测试沿用原版")
        receipt = tv.verify(root, board, cut.name)
        self.assertEqual(receipt["media"]["frames"], 218)
        self.register("delivery", f"{version}/delivery.json")
        task = tv.READ(root / "task.json")
        self.assertEqual(len(task["steps"]), 11)
        self.assertTrue(all(s["status"] == "completed" for s in task["steps"].values()))
