"""Exercise pre-lock pilots and verified exports without editing real tasks."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools import funk_cli, funk_cut, funk_focus, funk_review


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

    def test_focus_exposures_and_reverse_cut(self):
        plan, edit = self.plan()
        edit["beats"] = [dict(frame=44, song_s=44/60, event="睁眼", action_frame=50)]
        old, old_edit = self.plan()
        first = old["shots"][0]
        old["shots"] = [dict(first, end=46, indices=first["indices"][:46]),
                        dict(first, start=46, id=2, indices=first["indices"][46:])]
        labels, reverse = funk_focus.anchors(plan, edit, old, old_edit)
        self.assertEqual(reverse[0]["frame"], 46)
        self.assertTrue({0, 44, 45, 46, 49, 50, 52, 59, 119}.issubset(labels))
        self.assertNotIn(51, labels)  # Same exposure as f50
        repeated = self.plan(repeat=True)
        _, reverse = funk_focus.anchors(*repeated, old, old_edit)
        self.assertIsNone(reverse[0]["frame"])
        self.assertIn("重复", reverse[0]["reason"])

    def test_blocks_include_tail_without_replaying_overlaps(self):
        plan = dict(fps=60, frames=1869, shots=[dict(start=f) for f in (0, 218, 260, 440, 1740)])
        blocks = funk_focus.blocks(plan)
        self.assertEqual([n for b in blocks for n in range(b["first"], b["stop"])], list(range(1869)))
        self.assertEqual(blocks[0]["stop"], 260)
        self.assertEqual(blocks[-1]["end_s"], 31.15)

    def test_long_selection_includes_each_requested_frame(self):
        count = 253
        with TemporaryDirectory() as folder:
            path = Path(folder)/"灰阶.mkv"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=64x36:rate=60:duration=9", "-c:v", "ffv1", path], check=True)
            frames = list(range(1, 2*count, 2))
            all_frames = list(funk_focus._gray(path, Path(folder)))
            matched = list(funk_focus._gray(path, Path(folder), frames))
            self.assertEqual(len(matched), count)
            self.assertTrue(all((all_frames[n] == f).all() for n, f in zip(frames, matched)))

    def test_source_geometry_is_checked_before_selecting_a_crop(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"宽像素.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=s=128x72:r=25:d=0.2", "-vf", "setsar=4/3", path], check=True)
            with self.assertRaisesRegex(ValueError, "非方形"):
                funk_cli.probe_video(path)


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

    def project(self, game, *, legacy=False, audio="sine=duration=2",
                video="testsrc2=size=128x72:duration=2:rate=30"):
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
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", audio,
                        "-f", "lavfi", "-i", video,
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

    def test_pilot_crosses_cut_without_restarting_frame_cadence_or_music(self):
        # The music enters at .25 s. Its first tone at .75 s should coincide with output f30.
        self.project("zzz", audio="sine=duration=1.25:sample_rate=48000,adelay=750:all=1",
                     video="nullsrc=size=128x72:duration=2:rate=30,geq=lum='24+6*min(N,34)':cb=128:cr=128")
        path = self.repo/self.cli("revise", self.key, "--stage", "pilot", "--reason", "换乐句")["edit"]
        edit = read(path)
        edit["music"][0]["song_s"] = .25
        edit["beats"][0]["song_s"] = .75
        path.write_text(json.dumps(edit), encoding="utf-8")
        out = self.cli("pilot", self.key, "--version", "2", "--from-frame", "27", "--to-frame", "35")
        self.assertEqual((out["start_frame"], out["end_frame"], out["frames"]), (27, 35, 8))
        self.assertEqual(out["audio_start_sample"], 12000 + 27*800)
        movie = self.repo/out["file"]
        self.assertEqual(funk_cli.probe_video(movie), dict(width=64, height=36, fps=60, frames=8))
        decode = ["ffmpeg", "-v", "error", "-i", movie]
        raw = subprocess.check_output([*decode, "-an", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"])
        # f27 is the second exposure of source frame 13. The next shot begins on source frame 30.
        levels = raw[::64*36*3//2]
        self.assertEqual([round((y-24)/6) for y in levels], [13, 14, 14, 30, 30, 31, 31, 32])
        pcm = subprocess.check_output([*decode, "-vn", "-ac", "1", "-f", "u8", "-"])
        self.assertAlmostEqual(next(i for i, sample in enumerate(pcm) if sample > 131), 3*800, delta=120)

    def test_pilot_spliced_music_uses_mix_clock_and_preserves_24fps_exposures(self):
        # Leave enough space between grey levels to survive both lossy encodes.
        self.project("genshin", video="nullsrc=size=128x72:duration=2.5:rate=24,"
                                      "geq=lum='32+20*clip(N-20,0,9)':cb=128:cr=128")
        path = self.repo/self.cli("revise", self.key, "--stage", "pilot", "--reason", "试接两句")["edit"]
        edit = read(path)
        edit.update(shots=[dict(title="连续跟拍", src="v1", first=0, last=47)], mix="配乐.wav",
                    music=[dict(frame=0, song_s=.25), dict(frame=60, song_s=.1)], beats=[])
        path.write_text(json.dumps(edit), encoding="utf-8")
        take = self.cli("pilot", self.key, "--from-frame", "58", "--to-frame", "64")
        self.assertEqual(take["audio_start_sample"], 58*800)
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", self.repo/take["file"],
                                       "-an", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"])
        self.assertEqual([20+round((y-32)/20) for y in raw[::64*36*3//2]], [23, 23, 24, 24, 24, 25])

    def test_pilot_variants_keep_drafts_unlocked_and_previous_takes_intact(self):
        self.project("genshin")
        args = ("pilot", self.key)
        path = self.repo/self.cli("revise", self.key, "--stage", "pilot", "--reason", "换反应镜")["edit"]
        before = read(self.task/"task.json")
        self.cli(*args, "--version", "1", reject=True)
        for a, b in [(-1, 10), (30, 30), (40, 30), (30, 61)]:
            self.cli(*args, "--from-frame", str(a), "--to-frame", str(b), reject=True)
        original = read(path)
        first = self.cli(*args)
        self.assertEqual((first["start_frame"], first["end_frame"], first["frames"]), (0, 60, 60))
        movie = self.repo/first["file"]
        saved = movie.read_bytes()
        self.assertEqual(self.cli(*args)["file"], first["file"])
        edit = read(path)
        edit["shots"][1].update(first=45, last=59)
        path.write_text(json.dumps(edit), encoding="utf-8")
        second = self.cli(*args)
        self.assertNotEqual(first["file"], second["file"])
        self.assertTrue((self.repo/second["file"]).is_file())
        self.assertEqual(movie.read_bytes(), saved)
        self.assertEqual(read(self.repo/first["edit"]), original)
        self.assertEqual(read(self.repo/second["edit"]), edit)
        self.assertEqual(read(path), edit)
        self.assertEqual(read(self.task/"task.json"), before)
        for name in ("cut.json", "frames.csv"):
            self.assertFalse((path.parent/name).exists())
        (self.repo/second["file"]).write_bytes(saved)
        self.cli(*args, reject=True)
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

    def test_focus_reports_gaps_without_claiming_to_have_watched(self):
        self.project("zzz")
        self.cli("render", self.key)
        self.cli("verify", self.key)
        args = ("review", self.key, "--focus")
        out = self.cli(*args)
        pack = self.repo/out["review"]
        data = read(pack)
        frames = [n for page in data["pages"] for n in page["frames"]]
        self.assertEqual(frames, sorted(set(frames)))
        self.assertTrue({0, 14, 29, 30, 44, 59}.issubset(frames))
        self.assertEqual(out["shots"], 2)
        self.assertNotIn("coverage", out)
        self.assertEqual(data["sync"]["reliable_windows"], 0)
        seen = self.task/"实际听看.json"
        evidence = dict(sha256=data["current"]["sha256"], frames=[0], audio_s=[[.3,.6],[0,.4]])
        more = (*args, "--seen", seen)
        seen.write_text(json.dumps(evidence), encoding="utf8")
        gaps = self.cli(*more)["coverage"]
        self.assertEqual(gaps["unseen_shots"], [2])
        self.assertEqual(gaps["audio_gaps_s"], [[.6, 1]])
        self.assertEqual(gaps["markers_outside_joint_s"], [30])
        evidence.update(pages=list(range(1, out["pages"]+1)), joint_s=[[.5,1]],
                        index_sha256=funk_focus._index_hash(data))
        seen.write_text(json.dumps(evidence), encoding="utf8")
        gaps = self.cli(*more)["coverage"]
        for k in ["unseen_shots", "audio_gaps_s", "markers_outside_joint_s", "missing_samples"]:
            self.assertEqual(gaps[k], [])
        for key, wrong in [("pages", [0]), ("frames", [60]), ("sha256", "wrong"),
                           ("audio_s", [[0,10]]), ("index_sha256", "different pack")]:
            seen.write_text(json.dumps(dict(evidence, **{key:wrong})), encoding="utf8")
            self.cli(*more, reject=True)
        self.cli(*args, "--clips", reject=True)
        self.assertEqual(read(self.task/"task.json")["steps"]["review"]["status"], "pending")
        (pack.parent/data["pages"][0]["file"]).write_bytes(b"changed")
        self.cli(*args, reject=True)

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
        focus = read(self.repo/self.cli(*compare, "--focus")["review"])
        self.assertTrue(focus["same_pcm"])
        self.assertEqual(focus["reverse"], [])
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
