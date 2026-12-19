"""Native Markdown / director-sheet regression tests, runnable without a model."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import unittest

import native

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/蓝票夹"


class NativeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "项目 空格"
        for name in ("inputs", "drafts"):
            shutil.copytree(EXAMPLE / name, self.root / name)
        self.ep = self.root / native.EPISODE
        self.source = "inputs/剧本.md"
        self.drafts = self.root / "drafts"

    def check(self):
        return native.check(self.root, script_source=self.source, frames=218)

    def test_replay_and_review(self):
        report = self.check()
        self.assertEqual(report["fps"], 24)
        shots = report["shots"]
        self.assertEqual([(s["id"], s["start"], s["end"]) for s in shots],
                         [("S01", 0, 73), ("S02", 73, 118), ("S03", 118, 218)])
        self.assertEqual(report["speech"],
                         [dict(speaker="旅客", tag="OS", text="等一下！", shot="S01")])
        self.assertEqual(native.outline(self.root)["shots"][-1]["frames"], 100)
        self.assertIn("S03", native.notes(report))
        self.assertIn("【BLOCKING】", native.critic(report, self.root))
        self.assertEqual(native.review(self.drafts)["decision"], "APPROVE_WITH_NOTES")

    def test_stale_directing(self):
        original = self.check()["directing"]
        path = self.drafts / "directing.json"
        for patch in [dict(id="S02"), dict(frames=74), dict(beats=[[0, "初态"], [73, "迟到"]]),
                      dict(fixed=["同一只手"], moving=["同一只手"])]:
            modified = json.loads(json.dumps(original))
            modified["shots"][0].update(patch)
            path.write_text(json.dumps(modified), encoding="utf8")
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.check()

    def test_invalid_voice_and_reference(self):
        path = self.ep / "分镜.md"
        text = path.read_text(encoding="utf8")
        cue = "[OS] 旅客：等一下！"
        for altered in ["旅客：等一下！", "[VO] 旅客：等一下！", cue + cue,
                        cue + " [OS] 旅客：谢谢！", cue + "站务员：再见。"]:
            path.write_text(text.replace(cue, altered), encoding="utf8")
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                self.check()
        path.write_text(text.replace("「站务员的视线先转，脸随后转向画右」", "「站务员转身走了」"),
                        encoding="utf8")
        with self.assertRaisesRegex(ValueError, "引文"):
            self.check()

    def test_wrong_authority_and_length(self):
        with self.assertRaises(ValueError):
            native.check(self.root, frames=219)
        with self.assertRaises(ValueError):
            native.check(self.root, script_source="../剧本.md")
        path = self.root / self.source
        orig = path.read_text(encoding="utf8")
        path.write_text(orig.replace("等一下！", "停下！"), encoding="utf8")
        with self.assertRaises(ValueError):
            self.check()

    def test_missed_ordinary_cues_and_offscreen(self):
        script = "人物：父亲\n\n## EP001-SC001 内 · 家里 · 日\n\n父亲：开门。\n"
        (self.root / self.source).write_text(script, encoding="utf8")
        for spoken, scene in [("父亲：开门。", "EP001-SC002"), ("[OS] 父亲：开门。", "EP001-SC001"),
                              ("父亲：开门。父亲：听见了吗？", "EP001-SC001")]:
            with self.subTest(spoken=spoken, scene=scene), self.assertRaises(ValueError):
                native._speech(self.root, {"script_source": self.source}, script,
                               [{"id": "S01", "source": scene, "sound": spoken}], [], {})

    def test_unreviewed(self):
        path = self.drafts / "critic.json"
        data = json.loads(path.read_text(encoding="utf8"))
        data["Reasoning"].pop("Content Completeness")
        path.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Content Completeness"):
            native.review(self.drafts)


if __name__ == "__main__":
    unittest.main()
