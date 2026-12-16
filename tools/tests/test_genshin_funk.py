"""Run the two Funk entry points side by side in an isolated project."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]


class GenshinFunkTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "测试工程"
        files = [*ROOT.glob("tools/funk_*.py"), ROOT / "tools/novel_tasks.py"]
        for game in ("genshin", "zzz"):
            files.extend([ROOT / f"tools/{game}_funk.py", ROOT / f"scenarios/{game}-funk/workflow.json",
                          ROOT / f".agents/skills/{game}-funk-edit/assets/制作记录.md"])
        for source in files:
            dest = self.repo / source.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        self.song = Path(tmp.name) / "配乐.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=2", self.song], check=True)

    def cli(self, *args, entry="genshin_funk", reject=None):
        result = subprocess.run([sys.executable, f"tools/{entry}.py", *args], cwd=self.repo,
                                capture_output=True, encoding="utf-8")
        if reject:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(reject, result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_genshin_preview_and_revision(self):
        clip = self.repo / "测试卡.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=128x72:duration=1:rate=24", "-c:v", "libx264", clip], check=True)
        start = self.cli("start", "--character", "芙宁娜", "--music", self.song, "--video", clip)
        key = start["task"]
        task = self.repo / "任务/genshin-funk" / key
        snapshot = json.loads((task / "workflow.snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["skills"], ["genshin-funk-edit"])
        self.assertEqual([step["id"] for step in snapshot["steps"]],
                         ["intake", "music", "footage", "pilot", "edit", "mix", "review", "package", "delivery"])
        self.assertEqual(self.cli("validate", key, entry="novel_tasks")["work_binding"], "none")
        path = self.repo / start["edit"]
        edit = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual([edit[k] for k in ("width", "height", "fps", "style", "skin")],
                         [1920, 1080, 60, "2d", "原皮"])
        edit.update(width=128, height=72, music=[dict(frame=0, song_s=0)],
                    approved={"v1": dict(style="2d", skin="无角色", ranges=[[0, 23]])},
                    shots=[dict(title="测试卡", src="v1", first=0, last=23)])
        path.write_text(json.dumps(edit), encoding="utf-8")
        self.assertEqual(self.cli("check", key)["frames"], 60)
        self.cli("render", key)
        self.assertEqual(self.cli("verify", key)["duration_s"], 1)
        self.cli("render", key, "--master")
        self.assertEqual(self.cli("verify", key, "--master")["frames"], 60)
        new = self.cli("revise", key, "--reason", "调整动作入点")
        notes = (self.repo / ".agents/skills/genshin-funk-edit/assets/制作记录.md").read_bytes()
        for version in (path, self.repo / new["edit"]):
            self.assertEqual(version.with_name("制作记录.md").read_bytes(), notes)

    def test_add_capture_after_music_only_start(self):
        start = self.cli("start", "--music", self.song, "--style", "3d")
        self.assertEqual(start["videos"], [])
        clip = self.repo / "录屏.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=128x72:duration=1:rate=30", "-c:v", "libx264", clip], check=True)
        video = self.cli("add", start["task"], clip, "--kind", "capture")["v1"]
        self.assertEqual((video["kind"], video["frames"]), ("capture", 30))
        path = self.repo / start["edit"]
        edit = json.loads(path.read_text(encoding="utf-8"))
        edit.update(music=[dict(frame=0, song_s=0)],
                    approved={"v1": dict(style="3d", skin="原皮", ranges=[[0, 29]])},
                    shots=[dict(title="自录实机", src="v1", first=0, last=29)])
        path.write_text(json.dumps(edit), encoding="utf-8")
        self.assertEqual(self.cli("check", start["task"])["frames"], 60)

    def test_cross_scene_writes_rejected(self):
        other = self.cli("new", "--scene", "zzz-funk", "--title", "独立任务", entry="novel_tasks")
        self.cli("start", "--task", other["id"], "--music", self.song, reject="其他场景")
        self.assertFalse((self.repo / other["task_path"] / "inputs").exists())
        key = self.cli("start", "--music", self.song)["task"]
        self.cli("revise", key, "--reason", "误选任务", entry="zzz_funk", reject="其他场景")
        self.assertFalse((self.repo / "任务/genshin-funk" / key / "drafts/v002").exists())

    def test_maintenance_task_cannot_be_initialized(self):
        scene = self.repo / "scenarios/genshin-funk/workflow.json"
        scene.write_text(json.dumps({"id": "genshin-funk", "steps": [{"id": "maintenance"}]}), encoding="utf-8")
        task = self.cli("new", "--scene", "genshin-funk", "--title", "维护", entry="novel_tasks")
        self.cli("start", "--task", task["id"], "--music", self.song, reject="短片剪辑任务")
        self.assertFalse((self.repo / task["task_path"] / "inputs").exists())
