"""Replay the independently drafted 蓝票夹 scene, without generating any media."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
from tools import tv_anime as tv, tv_anime_plan as plan, tv_anime_director as director
from tools import tv_anime_directing as directing, tv_anime_staging as staging


FIXTURE = tv.tasks.TASK_ROOT / tv.SCENE / "t-20261218-120956-7204097c"
EPISODE = Path("drafts/剧集/EP001")


class StoryboardTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        scene = home / "scenarios" / tv.SCENE
        scene.mkdir(parents=True)
        # Preserve the pre-directing V3.15 script fixtures, including exact historical plan equality.
        flow = tv.READ(tv.tasks.SCENE_ROOT / tv.SCENE / "workflow.json")
        flow["natural_direction"].pop("directing")
        tv.WRITE(scene / "workflow.json", flow)
        swap = patch.multiple(tv.tasks, ROOT=home, TASK_ROOT=home / "任务", SCENE_ROOT=scene.parent)
        swap.start()
        self.addCleanup(swap.stop)
        with redirect_stdout(io.StringIO()) as stdout:
            tv.tasks.new_task(SimpleNamespace(scene=tv.SCENE, title="蓝票夹试拆", goal="", work_id=None))
        self.id = json.loads(stdout.getvalue())["id"]
        self.root = tv.project(self.id)
        self.packet = dict(script="inputs/漫剧剧本.md", novel="inputs/小说.md")
        (self.root / "inputs").mkdir()
        for name in self.packet.values():
            shutil.copyfile(FIXTURE / name, self.root / name)
        self.episode = self.root / EPISODE

    def register(self, step, output):
        args = SimpleNamespace(task=self.id, id=step, output=output, status="completed", note=None)
        with redirect_stdout(io.StringIO()):
            tv.tasks.update_step(args)

    def begin(self):
        result = plan.start(self.root, "script", **self.packet)
        self.assertEqual(result["next"], "storyboard")
        self.register("intake", "brief.md")
        self.episode.mkdir(parents=True, exist_ok=True)
        for name in ("剧本.md", "视觉设定.md", "分镜.md"):
            shutil.copyfile(FIXTURE / EPISODE / name, self.episode / name)

    def test_script_required_and_no_overwrite(self):
        for args in ({}, {"script": "inputs/missing.md"}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan.start(self.root, "script", novel=self.packet["novel"], **args)
            self.assertFalse((self.root / plan.DOC).exists())
        self.begin()
        production = (self.root / plan.DOC).read_bytes()
        with self.assertRaises(ValueError):
            plan.start(self.root, "script", **self.packet)
        self.assertEqual((self.root / plan.DOC).read_bytes(), production)

    def test_author_board_only_snapshot_rejects_script(self):
        # The V3.13 production contract stays bound to the task even after a template upgrade.
        snapshot = self.root / tv.READ(self.root / "task.json")["workflow_manifest"]
        flow = tv.READ(snapshot)
        flow["production"] = dict(supplied_board=True, entry=["board", "keys"], fps=24)
        flow["steps"] = [s for s in flow["steps"] if s["id"] != "storyboard"]
        tv.WRITE(snapshot, flow)
        with self.assertRaises(ValueError):
            plan.start(self.root, "script", **self.packet)
        self.assertFalse((self.root / plan.DOC).exists())

    def next(self):
        return director.dispatch(self.root, SimpleNamespace(action="next"))["production"]["next"]

    def configure_directing(self, **options):
        path = self.root / "workflow.snapshot.json"
        flow = tv.READ(path)
        flow["natural_direction"]["directing"] = dict(schema=directing.SCHEMA, **options)
        tv.WRITE(path, flow)

    def sage_fixture(self):
        self.begin()
        table = directing.outline(plan.inspect(self.root, "storyboard")["shots"])
        table["look"].update(line="细线", light="侧光", simplify="略去远景文字")
        table["scenes"][0].update(change="失物归还", omit="省略脚步", color="蓝灰")
        for row in table["shots"]:
            row.update(fixed=["站台"], method="hold", focus="蓝票夹", sound="站台声",
                       cut="视线落定", beats=[[0, "停留"]])
        tv.WRITE(self.root / directing.FILE, table)
        self.configure_directing(sage=True)
        folder = "drafts/sage/试读-v001"
        (self.root / folder).mkdir(parents=True)
        self.selection = self.root / "drafts/sage/selected.json"
        self.advice = self.root / folder / "导演建议.md"
        self.text = "# 供比较\n将四镜合为一镜，删去对白。\n"
        self.advice.write_bytes(self.text.replace("\n", "\r\n").encode("utf-8-sig"))
        script = self.episode / "剧本.md"
        normalized = script.read_text(encoding="utf-8-sig")
        script.write_bytes(normalized.replace("\n", "\r\n").encode("utf-8-sig"))
        self.choice = dict(schema="sage-selection/1", folder=folder,
                           script_sha256=sha256(normalized.encode()).hexdigest(),
                           sha256=sha256(self.text.encode()).hexdigest())

    def test_sage_advice_is_optional_and_does_not_edit_or_approve(self):
        self.sage_fixture()
        original = plan.inspect(self.root, "storyboard")
        self.assertNotIn("sage", original)
        self.configure_directing()
        tv.WRITE(self.selection, {"schema": "ignored-in-older-snapshot"})
        self.assertEqual(plan.inspect(self.root, "storyboard"), original)
        self.configure_directing(sage=True)
        tv.WRITE(self.selection, self.choice)
        exported = plan.sheet(self.root, "storyboard")["plan"]
        folder = (self.root / exported).parent
        report = tv.READ(self.root / exported)
        self.assertEqual(report["sage"], dict(self.choice, advice=self.text))
        self.assertEqual(report["sources"]["sage"]["file"], self.choice["folder"] + "/导演建议.md")
        self.assertEqual(report["sources"]["sage_selection"]["signature"], tv.signature(self.choice))
        for key in ("shots", "frames", "speech", "directing"):
            self.assertEqual(report[key], original[key])
        self.assertEqual(tv.READ(folder / "board.draft.json"), plan.storyboard.draft(original, natural=True))
        self.assertNotIn("将四镜合为一镜", (folder / "评审提示.txt").read_text(encoding="utf-8"))
        advice = folder / "导演建议.md"
        self.assertEqual(advice.read_text(encoding="utf-8"), self.text)
        with self.assertRaisesRegex(ValueError, "审查.md"):
            self.register("storyboard", exported)
        for name in ("critic.json", "审查.md"):
            shutil.copyfile(FIXTURE / "results/站台交接" / name, folder / name)
        advice.write_text("改写副本", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "导演建议"):
            self.register("storyboard", exported)
        advice.write_text(self.text, encoding="utf-8")
        self.register("storyboard", exported)
        self.assertEqual(self.next(), "assets")
        self.selection.unlink()
        self.assertEqual(self.next(), "storyboard")

    def test_sage_rejects_unbound_or_changed_sources(self):
        self.sage_fixture()
        for folder in ("drafts/sage/..", "drafts/sage/.", "drafts/sage/x/y", "drafts/sage/x\\y",
                       "drafts/sage/v001:stream", "inputs/v001", "/drafts/sage/v001"):
            tv.WRITE(self.selection, dict(self.choice, folder=folder))
            with self.subTest(folder=folder), self.assertRaisesRegex(ValueError, "单一版本"):
                plan.inspect(self.root, "storyboard")
        tv.WRITE(self.selection, dict(self.choice, schema="unknown"))
        with self.assertRaisesRegex(ValueError, "选用版本"):
            plan.inspect(self.root, "storyboard")
        tv.WRITE(self.selection, self.choice)
        self.advice.write_text("修改后", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "导演建议已变"):
            plan.inspect(self.root, "storyboard")
        self.advice.write_text(self.text, encoding="utf-8")
        with (self.episode / "剧本.md").open("a", encoding="utf-8") as script:
            script.write("\n")
        with self.assertRaisesRegex(ValueError, "工作剧本不符"):
            plan.inspect(self.root, "storyboard")

    def test_sage_ignores_selection_for_supplied_board(self):
        self.configure_directing(sage=True)
        (self.root / "drafts/sage").mkdir(parents=True)
        tv.WRITE(self.root / "drafts/sage/selected.json", {"schema": "ignored-for-author-board"})
        original = "inputs/镜头表.csv"
        (self.root / original).write_text("镜号,机位\nS01,固定", encoding="utf-8")
        plan.start(self.root, source=original, **self.packet)
        self.register("intake", "brief.md")
        self.register("storyboard", original)
        self.assertEqual(self.next(), "assets")
        self.assertFalse(self.episode.exists())

    def test_supplied_board_wins_and_does_not_generate(self):
        original = "inputs/镜头表.csv"
        (self.root / original).write_text("镜号,机位\nS01,固定", encoding="utf-8")
        self.assertEqual(plan.start(self.root, source=original, **self.packet)["entry"], "board")
        self.register("intake", "brief.md")
        self.assertEqual(self.next(), "storyboard")
        with self.assertRaises(ValueError):
            self.register("storyboard", self.packet["script"])
        self.register("storyboard", original)
        self.assertEqual(self.next(), "assets")
        self.assertFalse(self.episode.exists())

    def test_preexisting_keys_use_native_board(self):
        (self.root / "drafts").mkdir()
        board = plan.example()["board"]
        for shot in board["shots"]:
            shot["assets"] = []
        tv.WRITE(self.root / plan.BOARD, board)
        plan.start(self.root, "keys")
        self.register("intake", "brief.md")
        self.register("storyboard", plan.BOARD)
        self.assertEqual(plan.status(self.root)["next"], "keys")
        self.assertEqual(tv.READ(self.root / plan.BOARD), board)

    def test_through_pilot_preparation(self):
        # Replay the V3.14 snapshot and its original FL2VA draft unchanged.
        snapshot = self.root / tv.READ(self.root / "task.json")["workflow_manifest"]
        flow = tv.READ(snapshot)
        flow.pop("natural_direction", None)
        tv.WRITE(snapshot, flow)
        self.begin()
        self.assertEqual(self.next(), "storyboard")
        exported = plan.sheet(self.root, "storyboard")["plan"]
        folder = (self.root / exported).parent
        reference = FIXTURE / "results/站台交接"
        for name in ("critic.json", "审查.md"):
            shutil.copyfile(reference / name, folder / name)
        text = (folder / "审查.md").read_text(encoding="utf-8")
        (folder / "审查.md").write_text(text.replace("APPROVE_WITH_NOTES", "REVISE"), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.register("storyboard", exported)
        (folder / "审查.md").write_text(text, encoding="utf-8")
        self.register("storyboard", exported)
        self.assertEqual(self.next(), "assets")
        data = plan.read_plan(self.root)
        report = tv.READ(self.root / exported)
        self.assertEqual(report, tv.READ(reference / "plan.json"))
        self.assertEqual([s["end"] for s in report["shots"]], [73, 118, 165, 218])
        self.assertEqual(report["shots"][1]["assets"], ["人物·站务员"])
        with self.assertRaisesRegex(ValueError, "缺少分镜素材"):
            plan.inspect(self.root, "assets", data=dict(data, assets=[], assets_note="略"))
        # Disposable structural fixtures only. No real image, acting or approval claim.
        data["assets"] = report["assets"]
        for i, asset in enumerate(data["assets"]):
            path = f"inputs/{i}.png"
            Image.new("RGB", (32, 32), (15 * i, 70, 70)).save(self.root / path)
            asset.update(file=path, scale="测试", review="测试")
            if asset["id"] == "人物·站务员":
                asset["views"] = dict(front=path, side=path, back=path)
            if asset["id"] == "人物·旅客":
                asset["limited"] = "手腕与袖口"
        tv.WRITE(self.root / plan.DOC, data)
        art = Path(plan.sheet(self.root, "assets")["page"]).with_name("plan.json")
        self.assertNotEqual(art.parent, Path(exported).parent)
        self.register("assets", art.as_posix())
        self.assertEqual(self.next(), "acting")
        board = tv.READ(folder / "board.draft.json")
        self.assertEqual(board, tv.READ(reference / "board.draft.json"))
        self.assertTrue(all(not s["keys_ok"] for s in board["shots"]))
        board.update(pilot="S03", look=plan.example()["board"]["look"],
                     dub=[dict(speaker="旅客", text="等一下！", frames=[8, 24])])
        for i, shot in enumerate(board["shots"]):
            shot.update(seed=i, description="Japanese 2D cel-shaded test shot.")
        tv.WRITE(self.root / plan.BOARD, board)
        self.assertEqual(plan.inspect(self.root, "board")["frames"], 218)
        for target, key, value in [(board["shots"][2], "assets", []),
                                   (board["shots"][0], "storyboard_id", "SHOT-999"),
                                   (board["dub"][0], "speaker", "站务员"),
                                   (board["dub"][0], "frames", [79, 93]),
                                   (board["dub"][0], "text", "等我！")]:
            old, target[key] = target[key], value
            with self.assertRaises(ValueError):
                plan.inspect(self.root, "board", board=board)
            target[key] = old
        self.register("acting", "brief.md")
        self.register("animatic", "brief.md")
        self.assertEqual(self.next(), "keys")
        for i, shot in enumerate(board["shots"]):
            shot.update(keys_ok=True, key_review="测试")
            file = self.root / shot["first"]
            file.parent.mkdir(exist_ok=True)
            Image.new("RGB", board["canvas"], (35, i, 66)).save(file)
        tv.WRITE(self.root / plan.BOARD, board)
        self.assertEqual(plan.status(self.root)["next"], "pilot")
        plan.sheet(self.root, "keys")
        self.assertIn("inputs/S03/00.png", tv.prepare(self.root, board, board["shots"][2])["sha256"])
        tv.tasks.validate_outputs(self.root, tv.READ(self.root / "task.json"))
        (self.root / self.packet["novel"]).write_text("修订", encoding="utf-8")
        self.assertEqual(self.next(), "storyboard")
        with self.assertRaises(ValueError):
            tv.prepare(self.root, board, board["shots"][2])
        with self.assertRaises(ValueError):
            tv.tasks.validate_outputs(self.root, tv.READ(self.root / "task.json"))

    def test_natural_transfer_preserves_script_and_requires_deliberate_routes(self):
        self.begin()
        exported = plan.sheet(self.root, "storyboard")["plan"]
        folder = (self.root / exported).parent
        reference = FIXTURE / "results/站台交接"
        for name in ("critic.json", "审查.md"):
            shutil.copyfile(reference / name, folder / name)
        self.register("storyboard", exported)
        report = tv.READ(self.root / exported)
        self.assertEqual(report, tv.READ(reference / "plan.json"))
        board = tv.READ(folder / "board.draft.json")
        board.update(pilot="S03", look=plan.example()["board"]["look"],
                     dub=[dict(speaker="旅客", text="等一下！", frames=[8, 24])])
        with self.assertRaisesRegex(ValueError, "direction"):
            staging.validate(board)
        for i, shot in enumerate(board["shots"]):
            self.assertEqual(shot["direction"], staging.pending())
            self.assertFalse({"engine", "frames", "first", "source"} & shot.keys())
            hands = i >= 2
            direction = dict(intensity="A" if i == 1 else "B", focus=shot["action"],
                             camera_reason="固定看清握点" if hands else "保持视线方向",
                             route="External" if hands else "FL2VA",
                             route_reason="手和票夹必须同步" if hands else "单人小幅转面",
                             risk="interaction" if hands else "simple", pilot="S03")
            row = staging.choose_route(shot, direction)
            row["description"] = "Japanese 2D cel-shaded test shot."
            if not hands:
                row["seed"] = i
            board["shots"][i] = row
        staging.validate(board)
        tv.check(board)
        self.assertEqual([s["frames"] for s in board["shots"]], [73, 56, 47, 53])
        plan.storyboard.check_board(board, plan.timing.check_board(board), report)
        board["shots"][2]["camera"] = "绕手一周"
        with self.assertRaisesRegex(ValueError, "机位"):
            plan.storyboard.check_board(board, plan.timing.check_board(board), report)

    def test_sheet_requires_review_and_preserves_originals(self):
        self.begin()
        report = plan.inspect(self.root, "storyboard")
        self.assertEqual(report["frames"], 218)
        self.assertEqual(len(report["shots"]), 4)
        assets = report["assets"]
        self.assertEqual(len({a["id"] for a in assets}), 4)
        self.assertTrue(all(a["kind"] and a["usage"] for a in assets))
        self.assertEqual([(s["speaker"], s["text"]) for s in report["speech"]], [("旅客", "等一下！")])
        exported = plan.sheet(self.root, "storyboard")["plan"]
        self.assertRegex(Path(exported).as_posix(), r"^revisions/plan/v\d{3}/plan\.json$")
        folder = (self.root / exported).parent
        for name in ("plan.json", "评审提示.txt", "分镜.md", "board.draft.json"):
            self.assertGreater((folder / name).stat().st_size, 0)
        self.assertFalse((self.root / plan.BOARD).exists())
        with self.assertRaises(ValueError):
            self.register("storyboard", exported)
        self.assertEqual(tv.READ(self.root / "task.json")["steps"]["storyboard"]["status"], "pending")
        for name in self.packet.values():
            self.assertEqual((self.root / name).read_bytes(), (FIXTURE / name).read_bytes())

    def test_missing_board_cannot_be_registered(self):
        self.begin()
        (self.episode / "分镜.md").unlink()
        with self.assertRaises(ValueError):
            plan.inspect(self.root, "storyboard")
        with self.assertRaises(ValueError):
            self.register("storyboard", "brief.md")

    def test_corrupt_handoff_rejected_before_export(self):
        self.begin()
        plan.inspect(self.root, "storyboard")
        for name, before, after in (
            ("分镜.md", "[OS] 旅客：等一下！", ""),
            ("分镜.md", "[OS] 旅客：等一下！", "[OS] 旅客：等一下！[OS] 旅客：等一下！"),
            ("分镜.md", "等一下！", "等等我！"),
            ("分镜.md", "SHOT-EP001-002", "SHOT-EP001-001"),
            ("分镜.md", "### 首帧提示词", "### 备注"),
            ("视觉设定.md", "## 道具 · 蓝票夹", "## 道具 · 红钱包"),
            ("剧本.md", "她嘴角弯起", "她转身离去"),
            (self.root / self.packet["script"], "等一下！", "等等我！"),
        ):
            with self.subTest(file=name, change=(before, after)):
                path = self.episode / name
                original = path.read_bytes()
                self.assertIn(before.encode(), original)
                try:
                    path.write_bytes(original.replace(before.encode(), after.encode(), 1))
                    with self.assertRaises(ValueError):
                        plan.inspect(self.root, "storyboard")
                finally:
                    path.write_bytes(original)

    def test_dropped_voice_in_both_working_files(self):
        self.begin()
        for name in ("剧本.md", "分镜.md"):
            p = self.episode / name
            p.write_text(p.read_text(encoding="utf8").replace("[OS] 旅客：等一下！", ""), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "OS/VO"):
            plan.inspect(self.root, "storyboard")

    def test_second_scene_with_repeated_line_and_narration(self):
        self.begin()
        p = self.episode / "剧本.md"
        script = p.read_text(encoding="utf8") + """

## EP001-SC002 内 · 候车室 · 日

站务员：再见。

旅客：再见。

[VO] 站务员：他把车票拿走了。
"""
        for path in (p, self.root / self.packet["script"]):
            path.write_text(script, encoding="utf8")
        p = self.episode / "分镜.md"
        with self.assertRaisesRegex(ValueError, "SC002"):
            plan.inspect(self.root, "storyboard")
        with p.open("a", encoding="utf8") as f:
            f.write("""

## SHOT-EP001-012 · 告别

- 来源：EP001-SC002
- 目的：两人告别。
- 时长：6s
- 景别/机位：双人中景，平视。
- 运镜：固定
- 起点：候车室内两人相对。
- 动作：两人道别，旅客转身。
- 终点：站务员独自目送。
- 声音：站务员：再见。旅客：再见。随后 [VO] 站务员：他把车票拿走了。
- 出场设定：《视觉设定.md》·人物「站务员」（控制：制服）；人物「旅客」（控制：袖口）
- 输入参考图：无（待补参考图：两人）

### 首帧提示词

> 横屏，平视中景，站务员与旅客面对面。
""")
        with self.assertRaisesRegex(ValueError, "站务员.*声线"):
            plan.inspect(self.root, "storyboard")
        visual = self.episode / "视觉设定.md"
        visual.write_text(visual.read_text(encoding="utf8").replace(
            "## 人物 · 站务员", "## 人物 · 站务员\n\n- 角色声线：中音，轻缓。"), encoding="utf8")
        result = plan.inspect(self.root, "storyboard")
        self.assertEqual([v["tag"] for v in result["speech"]], ["OS", "", "", "VO"])
        self.assertEqual([s["shot"] for s in result["speech"]], ["S01", "S12", "S12", "S12"])
        draft = plan.storyboard.draft(result)["shots"]
        self.assertEqual(draft[-1]["start"], draft[-2]["end"])
        self.assertIn("候车室", draft[-1]["start"])
