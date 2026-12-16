"""Run the project CLI in a disposable workspace without needing a GPU."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / ".agents/skills"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class ShortsTest(unittest.TestCase):
    def call(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-X", "utf8=0", "tools/zzz_shorts.py", *args],
                              cwd=self.base, capture_output=True, encoding="utf8")
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc.stdout if ok else proc.stderr

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "测试 工程"
        (self.base / "tools").mkdir(parents=True)
        for tool in ["novel_tasks", "zzz_shorts"]:
            shutil.copy(ROOT / "tools" / (tool + ".py"), self.base / "tools")
        shutil.copytree(ROOT / "scenarios/zzz-shorts", self.base / "scenarios/zzz-shorts")
        for skill in ["write-zzz-shorts", "produce-cn-shorts"]:
            shutil.copytree(SKILLS / skill / "scripts", self.base / ".agents/skills" / skill / "scripts",
                            ignore=shutil.ignore_patterns("__pycache__"))
        task = json.loads(self.call("start", "--title", "声音与画面"))
        self.ident = task["id"]
        self.task = self.base / task["task_path"]
        self.project = self.task / "drafts/r01"
        self.data = read(SKILLS / "write-zzz-shorts/assets/handoff.example.json")
        self.data.update(width=320, height=180)
        self.source = self.base / "台本.json"

    def prepare(self, ok=True):
        save(self.source, self.data)
        return self.call("prepare", self.ident, self.source, ok=ok)

    def test_handoff_and_plan(self):
        result = json.loads(self.prepare())
        p = self.project
        self.assertEqual(Path(result["project"]), p)
        self.assertEqual(read(p / "handoff.json"), self.data)
        self.assertEqual(read(p / "pilot-job.json")["shots"][0]["id"], "S02")
        self.assertEqual([s["id"] for s in read(p / "batch-job.json")["shots"]], ["S01"])
        self.assertEqual([s["text"] for s in read(p / "edit.json")["lines"]],
                         [s["text"] for s in self.data["expected_lines"]])
        (p / "keys/S02-a.png").touch()  # --plan only checks existence
        plan = json.loads(self.call("wan", self.ident, "r01", "pilot", "plan"))
        self.assertEqual(plan["shots"][0]["frames"], 69)
        self.prepare(ok=False)
        self.assertEqual(read(p / "handoff.json"), self.data)
        self.data["revision"] = "../r02"
        self.prepare(ok=False)
        self.data["revision"] = "r02"
        self.data["expected_lines"][0]["actor"] = "未登记"
        self.prepare(ok=False)
        self.assertFalse((p.parent / "r02").exists())

    def test_single_shot_without_lines(self):
        self.data.update(shots=self.data["shots"][:1], trial="S01", expected_lines=[])
        self.prepare()
        self.assertFalse((self.project / "batch-job.json").exists())
        self.assertEqual(read(self.project / "voices.json")["actors"], {})
        self.call("wan", self.ident, "r01", "batch", "plan", ok=False)

    def test_batch_cannot_pass_as_trial(self):
        self.prepare()
        p = self.project
        batch = read(p / "batch-job.json")
        batch["stage"] = "trial"
        save(p / "batch-job.json", batch)
        self.assertIn("镜号", self.call("wan", self.ident, "r01", "batch", "plan", ok=False))

    def test_reference_audio_must_be_declared_in_edit(self):
        self.prepare()
        voices = read(self.project / "voices.json")
        voices["actors"]["阿夏"] = dict(mode="indextts2", ref="refs/角色.wav")
        save(self.project / "voices.json", voices)
        self.assertIn("voice_refs", self.call("voice", self.ident, "r01", "check", ok=False))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_wan_exact_mp4_clock(self):
        spec = importlib.util.spec_from_file_location("wan", SKILLS / "produce-cn-shorts/scripts/wan_local.py")
        wan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wan)
        for frames in (9, 65, 69):
            job = dict(width=32, height=32, fps=16, frames=frames)
            video = self.base / f"{frames}.mp4"
            subprocess.run(wan.encoder_args(job, video), input=bytes(32 * 32 * 3 * frames), check=True)
            self.assertEqual(wan.probe(video, job), frames)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_draft_and_review_boundary(self):
        self.prepare()
        p = self.project
        (p / "shots").mkdir()
        edit = read(p / "edit.json")
        for shot in edit["shots"]:
            shot.update(route="supplied", basis="临时测试信号")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=320x180:rate=24:duration=4", "-c:v", "libx264",
                            str(p / shot["file"])], check=True)
        for i, line in enumerate(edit["lines"]):
            edit["cast"][line["actor"]].update(voice="cast", ref="临时测试音")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"sine=frequency={400+i*200}:duration=1", str(p / line["file"])], check=True)
        save(p / "edit.json", edit)
        args = (self.ident, "r01")
        self.call("voice", *args, "check")
        self.call("voice", *args, "inspect")
        self.assertFalse(read(p / "vo/voice-report.json")["errors"])
        self.call("review", *args, "trial-new")
        self.assertFalse(read(p / "trial.json")["passed"])
        self.call("review", *args, "trial-check", ok=False)
        self.assertIn("未通过复核", self.call("wan", *args, "batch", "generate", ok=False))
        self.call("export", *args, ok=False)
        self.call("export", *args, "--draft")
        movie = self.task / "exports/r01/film.draft.mp4"
        self.assertIn("你的肩都湿了", movie.with_suffix(".srt").read_text(encoding="utf8"))
        subprocess.run([sys.executable, SKILLS / "produce-cn-shorts/scripts/check_video.py",
                        movie, "--require-audio", "--expected-seconds", "7.5", "--size", "320x180"],
                       check=True)
        self.call("export", *args, "--draft", ok=False)


if __name__ == "__main__":
    unittest.main()
