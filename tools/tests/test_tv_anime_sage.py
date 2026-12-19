"""Offline checks for the upstream SAGE/DirectorSkills bridge."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import tv_anime_sage as sage


class SageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = "# 测试\n\n## EP001-SC001 外 · 站台 · 日\n\n灯亮了。\n\n[OS] 旅客：等一下！\n"
        self.working = self.root / sage.WORKING
        self.working.parent.mkdir(parents=True)
        self.working.write_bytes(b"\xef\xbb\xbf" + self.script.replace("\n", "\r\n").encode())
        self.run_dir = sage.next_run(self.root)
        self.native = self.run_dir / "native"
        self.native.mkdir()
        self.index = [dict(scenario_id=1, label="反应")]
        self.shot = dict(shot_id=1, character="旅客", dialogue_zh="等一下！", dialogue="等一下！",
                         visual="听者驻足", shot_size="近景", camera_angle="平视", camera_movement="固定")
        self.outputs = [dict(group_id=1, shots=[self.shot], adopted_rules=[])]
        self.groups = [dict(group_id=1, summary="停步", script_content=self.script)]
        sage.save(self.native / "routing.json", dict(routing={"1": [1]}))

    def draft(self):
        sage.save(self.native / "attribution.json", self.outputs)
        sage.save(self.native / "groups.json", self.groups)
        text, problems = sage.report(self.native, self.script, self.index)
        sage.write(self.run_dir / "导演建议.md", text)
        sage.save(self.run_dir / "source.json", dict(mode="infer", complete=True,
                  script_sha256=sage.digest(self.script), sha256=sage.digest(text), problems=problems))
        return problems

    def test_reference_and_withdraw_keep_advice(self):
        self.assertEqual(self.draft(), [])
        with redirect_stdout(StringIO()):
            sage.select_run(self.root, "v001")
        path = self.run_dir.parent / "selected.json"
        choice = sage.load(path)
        self.assertEqual(choice["schema"], "sage-selection/1")
        self.assertEqual(choice["folder"], "drafts/sage/v001")
        sage.selection(self.root)
        self.assertFalse(path.exists())
        self.assertEqual(sage.load(next((path.parent/"选择记录").glob("*.json"))), choice)
        self.assertTrue((self.run_dir / "导演建议.md").exists())
        self.assertEqual(sage.read(self.working), self.script)
        self.assertEqual(sage.next_run(self.root).name, "v002")

    def test_cannot_select_bad_or_modified_input(self):
        self.draft()
        sage.write(self.working, self.script + "灯灭了。")
        with self.assertRaisesRegex(ValueError, "变化"):
            sage.select_run(self.root, "v001")
        sage.write(self.working, self.script)
        sage.write(self.run_dir / "导演建议.md", "改写")
        with self.assertRaisesRegex(ValueError, "变化"):
            sage.select_run(self.root, "v001")
        with self.assertRaises(ValueError):
            sage.select_run(self.root, "../v001")
        with self.assertRaises(ValueError):
            sage.local(self.root, "../other")

    def test_empty_shots_wrong_speaker_duplicate_dialogue_and_missing_script(self):
        self.shot["character"] = "站务员"
        self.assertIn("说话人", str(self.draft()))
        self.outputs[0]["shots"].append(self.shot.copy())
        self.assertIn("次数", str(self.draft()))
        self.outputs[0]["shots"] = []
        self.groups[0]["script_content"] = self.script.replace("灯亮了。", "")
        self.assertIn("分组正文", str(self.draft()))
        self.assertIn("为空", str(self.draft()))
        with self.assertRaisesRegex(ValueError, "正文检查"):
            sage.select_run(self.root, "v001")

    def test_beats_cannot_rewrite_script(self):
        args = SimpleNamespace(mode="infer", script=sage.WORKING, beats="分段.md",
                               top_k=3, full=False, scenarios=None)
        annotated = self.root / args.beats
        sage.write(annotated, self.script.replace("灯亮了", "灯灭了"))
        with self.assertRaisesRegex(ValueError, "分段稿"):
            sage.run(self.root, args)
        sage.write(annotated, self.script.replace("灯亮了", "### 节拍 来人\n\n灯亮了"))
        with patch.object(sage, "infer") as infer, redirect_stdout(StringIO()):
            sage.run(self.root, args)
        self.assertEqual(infer.call_args.args[1], [annotated])
        self.assertEqual(infer.call_args.args[-1], self.script)

    def test_local_vocabulary(self):
        tips = sage.vocabulary()
        self.assertIn("Reaction inserts", tips)
        self.assertIn("Two-person dialogue", tips)
        self.assertNotIn("Example A", tips)


if __name__ == "__main__":
    unittest.main()
