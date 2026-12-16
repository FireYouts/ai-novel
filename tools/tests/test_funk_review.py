"""Exercise V2 review on isolated, verified exports without editing real tasks."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools import funk_cut, funk_review


ROOT = Path(__file__).resolve().parents[2]
STEPS = ["intake", "music", "footage", "pilot", "edit", "mix", "review", "package", "delivery"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class TimingTest(unittest.TestCase):
    def plan(self, fps=60, start=0, repeat=False):
        music = [dict(frame=0, song_s=start)]
        if repeat:
            music.append(dict(frame=fps, song_s=start))
        edit = dict(width=128, height=72, fps=fps, style="2d", skin="原皮", music=music,
                    shots=[dict(src="v1", title="测试", first=0, last=59)],
                    approved={"v1": dict(style="2d", skin="原皮", ranges=[[0, 59]])},
                    beats=[], mix="mix.wav" if repeat else None)
        media = dict(song=dict(duration_s=6, path="song.wav"),
                     videos={"v1": dict(kind="official", frames=60, fps=30, width=128,
                                         height=72, path="clip.mp4")})
        return funk_cut.compile_cut(edit, media), edit

    def test_match_by_song_across_frame_rates_and_offsets(self):
        plan, edit = self.plan(start=.25)
        edit["beats"] = [dict(frame=30, song_s=.75, event="低鼓", action_frame=27)]
        items = funk_review.windows(plan, edit, *self.plan(fps=24))
        beat = next(w for w in items if w["frame"] == 30)
        self.assertEqual(beat["source_frame"], 15)
        self.assertEqual(beat["beats"][0]["offset_ms"], -50)
        self.assertEqual(beat["baseline"]["frame"], 18)
        self.assertEqual(beat["clip_anchor_s"], .5)
        self.assertEqual(beat["baseline"]["clip_anchor_s"], .5)
        self.assertIsNone(items[-1]["baseline"])

    def test_repeated_segment_never_picks_an_arbitrary_occurrence(self):
        for current, old in [(self.plan(), self.plan(repeat=True)), (self.plan(repeat=True), self.plan())]:
            point = funk_review.windows(*current, *old)[0]
            self.assertIsNone(point["baseline"])
            self.assertIn("重复", point["unmatched"])


class ReviewTest(unittest.TestCase):
    def cli(self, *args, reject=False):
        result = subprocess.run([sys.executable, self.entry, *args], cwd=self.repo,
                                capture_output=True, encoding="utf-8")
        if reject:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def project(self, game, *, legacy=False):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.entry = f"tools/{game}_funk.py"
        workflow = f"scenarios/{game}-funk/workflow.json"
        for src in [*ROOT.glob("tools/funk_*.py"), ROOT/"tools/novel_tasks.py", ROOT/self.entry,
                    ROOT/workflow, ROOT/f".agents/skills/{game}-funk-edit/assets/制作记录.md"]:
            dest = self.repo/src.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        manifest = self.repo/workflow
        definition = read(manifest)
        self.assertEqual(definition["version"], 2)
        self.assertEqual([step["id"] for step in definition["steps"]], STEPS)
        if legacy:
            manifest.write_text(json.dumps(dict(definition, version=1)), encoding="utf-8")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=2",
                        "-f", "lavfi", "-i", "testsrc2=size=128x72:duration=2:rate=30",
                        "-map", "0:a", "配乐.wav", "-map", "1:v", "-c:v", "libx264", "测试卡.mp4"],
                       cwd=self.repo, check=True)
        started = self.cli("start", "--music", "配乐.wav", "--video", "测试卡.mp4")
        shutil.copyfile(ROOT/workflow, manifest)
        self.key = started["task"]
        path = self.repo/started["edit"]
        self.task = path.parents[2]
        edit = read(path)
        edit.update(width=128, height=72, music=[dict(frame=0, song_s=0)],
                    approved={"v1": dict(style="2d", skin="无角色", ranges=[[0, 59]])},
                    beats=[dict(frame=30, song_s=.5, event="落点")],
                    shots=[dict(title="起势", src="v1", first=0, last=14),
                           dict(title="反应", src="v1", first=30, last=44)])
        path.write_text(json.dumps(edit), encoding="utf-8")
        self.cli("check", self.key)

    def test_master_review_keeps_v1_snapshot_and_task_state(self):
        self.project("zzz", legacy=True)
        snapshot = self.task/"workflow.snapshot.json"
        self.assertEqual(read(snapshot)["version"], 1)
        original = snapshot.read_bytes()
        self.cli("render", self.key, "--master")
        self.cli("review", self.key, "--master", reject=True)
        self.cli("verify", self.key, "--master")
        pack = read(self.repo/self.cli("review", self.key, "--master")["review"])
        self.assertIsNone(pack["baseline"])
        self.assertTrue({0, 30, 59}.issubset({w["frame"] for w in pack["windows"]}))
        for window in pack["windows"]:
            self.assertTrue(0 <= window["start_frame"] <= window["frame"] < window["end_frame"] <= 60)
            self.assertTrue(window["labels"])
            self.assertIsNone(window["baseline"])
        self.assertEqual(self.repo/pack["current"]["file"], self.task/"exports/v001/master.mp4")
        self.assertEqual(snapshot.read_bytes(), original)
        self.assertEqual(read(self.task/"task.json")["steps"]["review"]["status"], "pending")
        self.cli("verify", self.key, "--master", "--movie", pack["current"]["file"])
        self.cli("review", self.key, "--master", "--external")
        self.cli("review", self.key, "--external", reject=True)
        folder = self.task/"drafts/v001"
        shutil.copyfile(folder/"external-master-qc.json", folder/"external-preview-qc.json")
        self.cli("review", self.key, "--external", reject=True)

    def test_audition_original_time_and_bounds(self):
        self.project("genshin")
        args = ("audition", self.key, "--from-s", ".25", "--to-s", "1.25")
        clip = self.repo/self.cli(*args)["file"]
        pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", clip, "-f", "s24le", "-"])
        self.assertEqual(len(pcm), 48000 * 3)
        self.cli("audition", self.key, "--from-s", "1", "--to-s", "2.1", reject=True)
        self.cli(*args)
        clip.write_bytes(b"changed")
        self.cli(*args, reject=True)
        self.assertEqual(clip.read_bytes(), b"changed")

    def test_preview_comparison_requires_two_distinct_verified_versions(self):
        self.project("genshin")
        self.assertEqual(read(self.task/"workflow.snapshot.json")["version"], 2)
        self.cli("render", self.key)
        path = self.repo/self.cli("revise", self.key, "--stage", "pilot", "--reason", "换反应镜")["edit"]
        edit = read(path)
        edit["shots"][1].update(first=45, last=59)
        path.write_text(json.dumps(edit), encoding="utf-8")
        self.cli("check", self.key)
        self.cli("render", self.key)
        self.cli("verify", self.key)
        compare = ("review", self.key, "--version", "2", "--against", "1")
        self.cli(*compare, reject=True)
        self.cli("verify", self.key, "--version", "1")
        self.cli("review", self.key, "--against", "2", reject=True)
        pack = read(self.repo/self.cli(*compare)["review"])
        for role, name in (("current", "v002"), ("baseline", "v001")):
            movie = self.task/"drafts"/name/"preview.mp4"
            self.assertEqual(pack[role]["version"], name)
            self.assertEqual(self.repo/pack[role]["file"], movie)
            self.assertEqual(pack[role]["sha256"], hashlib.sha256(movie.read_bytes()).hexdigest())
        beat = next(w for w in pack["windows"] if w["frame"] == 30)
        self.assertAlmostEqual(beat["song_s"], .5)
        self.assertEqual(beat["baseline"]["frame"], 30)
        export = self.cli(*compare, "--clips")
        index = self.repo/export["review"]
        event = next(w for w in read(index)["windows"] if w["frame"] == 30)
        for point in (event, event["baseline"]):
            report = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                             "stream=codec_type,nb_frames", "-of", "json",
                                             index.parent/point["clip"]])
            streams = {s["codec_type"]: s for s in json.loads(report)["streams"]}
            self.assertIn("audio", streams)
            self.assertEqual(int(streams["video"]["nb_frames"]), 60)
        self.cli(*compare, "--clips")
        (index.parent/event["clip"]).write_bytes(b"changed")
        self.cli(*compare, "--clips", reject=True)
        self.assertEqual(read(self.task/"task.json")["steps"]["review"]["status"], "pending")
        shutil.copyfile(path.parent/"preview.mp4", self.task/"drafts/v001/preview.mp4")
        self.cli("review", self.key, "--version", "1", reject=True)
        self.cli(*compare, reject=True)
