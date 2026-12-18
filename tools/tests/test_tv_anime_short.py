"""Run the animation handoff against the actual project short-fiction skill."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import tv_anime as tv, tv_anime_plan as plan, tv_anime_short as short
from tools.tests.test_tv_anime_short_contract import SETTINGS, OUTLINE, BODY


def source_fixture():
    return dict(
        work="测试用纸船故事", timeline="第一次折船之后", plot="祖孙约好一同折船",
        invention="蓝纸船是新编细节", unresolved=[], plot_sources=["book"],
        sources={"book": dict(kind="author", title="虚构测试底稿", locator="第一节", fact="祖孙常同桌玩纸船")},
        characters={
            name: dict(motivation=want, voice=voice, knowledge=knows, limits=limit,
                       relationship="祖孙", sources=["book"])
            for name, want, voice, knows, limit in [
                ("小雨", "继续玩", "怯生生", "不知道外婆带了船", "藏不住船尖"),
                ("外婆", "陪小雨", "温和", "看到了红角", "不直接揭穿"),
            ]
        })


@unittest.skipUnless(shutil.which("node"), "short fiction checks need Node.js")
class WritingTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        flow = tv.READ(tv.tasks.SCENE_ROOT / tv.SCENE / "workflow.json")
        self.task = dict(scene_id=tv.SCENE, workflow_manifest="workflow.snapshot.json",
                         steps={step["id"]: dict(status="pending") for step in flow["steps"]})
        tv.WRITE(self.root / self.task["workflow_manifest"], flow)
        tv.WRITE(self.root / "task.json", self.task)
        with patch.object(tv.tasks, "ROOT", self.root):
            plan.start(self.root, "idea", kind="fanwork")
        self.data = plan.read_plan(self.root)
        self.sample = plan.example()
        self.data["story"] = dict(self.sample["production"]["story"])
        self.data["story"].pop("text")
        self.folder = self.root / short.FOLDER
        (self.folder / "设定.md").write_text(SETTINGS, encoding="utf-8")
        (self.folder / "小节大纲.md").write_text(OUTLINE, encoding="utf-8")

    def test_original_story_and_stale_design(self):
        self.data["story_kind"] = "original"
        short.design(self.root, self.data)
        (self.folder / short.BODY).write_text(BODY, encoding="utf-8")
        short.finish(self.root, self.data)
        page = plan.sheet(self.root, "story")
        out = Path(page["page"]).parent / short.BODY
        self.assertEqual(BODY, (self.root / out).read_text("utf-8"))
        self.task["steps"]["story"] = dict(status="completed", output=out.as_posix())
        tv.WRITE(self.root / "task.json", self.task)
        tv.tasks.validate_outputs(self.root, self.task)
        self.assertEqual(plan.status(self.root)["next"], "script")
        (self.folder / "小节大纲.md").write_text(OUTLINE + "变更", encoding="utf8")
        self.assertEqual(plan.status(self.root)["next"], "story")
        with self.assertRaisesRegex(ValueError, "design"):
            tv.tasks.validate_outputs(self.root, self.task)

    def test_missing_and_secondary_sources_cannot_pass(self):
        self.assertIn("原作", plan.status(self.root)["action"])
        with self.assertRaisesRegex(ValueError, "原作核对"):
            short.design(self.root, self.data)
        canon = source_fixture()
        canon["sources"]["book"]["kind"] = "secondary"
        tv.WRITE(self.folder / short.CANON, canon)
        with self.assertRaisesRegex(ValueError, "二手"):
            short.design(self.root, self.data)
        canon = source_fixture()
        canon["characters"]["小雨"]["sources"] = ["unknown"]
        tv.WRITE(self.folder / short.CANON, canon)
        with self.assertRaisesRegex(ValueError, "小雨"):
            short.research(self.root, self.data)
        self.data["story_kind"] = "original"
        with self.assertRaisesRegex(ValueError, "分类"):
            short.research(self.root, self.data)

    def test_fanwork_requires_matching_current_evidence(self):
        canon = source_fixture()
        canon["sources"]["other"] = dict(kind="canon", title="旁篇", locator="第一章", fact="旁人出场")
        tv.WRITE(self.folder / short.CANON, canon)
        source = self.root / "底稿.md"
        source.write_text("第一节", encoding="utf-8")
        self.data["source"] = source.name
        short.design(self.root, self.data)
        (self.folder / short.BODY).write_text(BODY, encoding="utf-8")
        _, _, _, version = short.manuscript(self.root, self.data)
        with self.assertRaisesRegex(ValueError, "人物复核"):
            short.finish(self.root, self.data)
        review = dict(version=version, plot="仍在折船后", unresolved=[], characters={})
        path = self.folder / short.REVIEW
        tv.WRITE(path, review)
        with self.assertRaisesRegex(ValueError, "每个角色"):
            short.finish(self.root, self.data)
        review["characters"] = {
            "小雨": dict(excerpt="盖住纸船", reason="还不知道外婆要加入", sources=["book"], verdict="pass"),
            "外婆": dict(excerpt="抿着嘴笑", reason="先陪玩，没戳穿", sources=["book"], verdict="pass")}
        tv.WRITE(path, dict(review, unresolved=["时间点存疑"]))
        with self.assertRaisesRegex(ValueError, "OOC"):
            short.finish(self.root, self.data)
        review["characters"]["外婆"]["sources"] = ["other"]
        tv.WRITE(path, review)
        with self.assertRaisesRegex(ValueError, "外婆.*一手依据"):
            short.finish(self.root, self.data)
        review["characters"]["外婆"]["sources"] = ["book"]
        tv.WRITE(path, review)
        short.finish(self.root, self.data)
        self.assertEqual(plan.inspect(self.root, "story")["short_write"]["version"], version)
        review["characters"]["外婆"]["excerpt"] = "未写入正文的台词"
        tv.WRITE(path, review)
        with self.assertRaisesRegex(ValueError, "摘录"):
            plan.inspect(self.root, "story")
        (self.folder / short.BODY).write_text(BODY + "改", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "当前稿件"):
            plan.inspect(self.root, "story")
        (self.folder / short.BODY).write_text(BODY, encoding="utf-8")
        source.write_text("人物设定已修订", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "design"):
            plan.inspect(self.root, "story")

    def test_unclassified_or_direct_json_cannot_skip_skill(self):
        data = self.sample["production"]
        with self.assertRaisesRegex(ValueError, "story_kind"):
            plan.inspect(self.root, "story", data=data)
        with self.assertRaisesRegex(ValueError, "写前检查"):
            plan.inspect(self.root, "story", data=dict(data, story_kind="original"))
        plan.inspect(self.root, "script", data=dict(data, entry="script"))
        plan.inspect(self.root, "board", data=dict(entry="board"), board=self.sample["board"])
