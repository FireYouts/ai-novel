"""Exercise real task registration, no-footage mode, render, and a non-destructive revision."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]


class PipelineTest(unittest.TestCase):
    def cli(self, *args, reject=False, entry="zzz_funk"):
        cmd = [sys.executable, f"tools/{entry}.py", *args]
        p = subprocess.run(cmd, cwd=self.repo, capture_output=True, encoding="utf-8")
        if reject:
            self.assertNotEqual(p.returncode, 0)
            return p.stderr
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_new_render_and_revision(self):
        with TemporaryDirectory() as tmp:
            self.repo = Path(tmp)/"测试空间"
            files = [*ROOT.glob("tools/funk_*.py"), ROOT/"tools/novel_tasks.py", ROOT/"tools/zzz_funk.py",
                     ROOT/"scenarios/zzz-funk/workflow.json", ROOT/".agents/skills/zzz-funk-edit/assets/制作记录.md"]
            for f in files:
                dest = self.repo/f.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
            song, clip = Path(tmp)/"原始 音乐.wav", Path(tmp)/"测试卡.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=2", song], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=128x72:duration=1:rate=30", "-c:v", "libx264", clip], check=True)
            started = self.cli("start", "--music", song)
            self.assertEqual(started["videos"], [])
            key = started["task"]
            file = self.repo/started["edit"]
            self.assertTrue((file.parent/"制作记录.md").is_file())
            self.assertIn("尚无镜头", self.cli("check", key, reject=True))
            self.cli("add", key, clip, "--kind", "composite")
            edit = json.loads(file.read_text(encoding="utf-8"))
            edit.update(width=128, height=72, music=[dict(frame=0, song_s=.25)],
                        approved={"v1": dict(style="2d", skin="无角色", ranges=[[0, 29]],
                                             evidence=(file.parents[2]/"brief.md").relative_to(self.repo).as_posix())},
                        shots=[dict(title="测试卡", src="v1", first=0, last=29)])
            file.write_text(json.dumps(edit), encoding="utf-8")
            self.assertEqual(self.cli("check", key)["frames"], 60)
            self.cli("render", key)
            self.cli("verify", key)
            self.assertIn("已有成片", self.cli("render", key, reject=True))
            self.cli("render", key, "--master")
            self.cli("verify", key, "--master")
            self.cli("step", key, "--id", "pilot", "--status", "completed",
                     "--output", "drafts/v001/preview.mp4", entry="novel_tasks")
            before = (file.parent/"preview.mp4").read_bytes()
            new = self.cli("revise", key, "--stage", "pilot", "--reason", "测试缩短镜头")
            state = self.cli("show", key, entry="novel_tasks")
            self.assertEqual(state["steps"]["pilot"]["status"], "needs_review")
            self.assertEqual((self.repo/new["edit"]).read_bytes(), file.read_bytes())
            edit["shots"][0]["last"] = 14
            (self.repo/new["edit"]).write_text(json.dumps(edit), encoding="utf-8")
            self.assertEqual(self.cli("check", key)["frames"], 30)
            self.cli("render", key)
            self.cli("verify", key)
            self.cli("verify", key, "--version", "1")
            self.assertEqual(before, (file.parent/"preview.mp4").read_bytes())
            (file.parent/"frames.csv").write_text("wrong", encoding="utf-8")
            self.assertIn("表头", self.cli("verify", key, "--version", "1", reject=True))
