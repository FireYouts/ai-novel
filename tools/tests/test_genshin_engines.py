"""Exercise both standalone routes with synthetic media and isolated engine contracts."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import genshin_direct_claw as direct

ROOT = Path(__file__).resolve().parents[2]
PR = "genshin-motionui"
DC = "genshin-direct-claw"


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def write(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


class Engines(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "隔离测试"
        files = [*ROOT.glob("tools/funk_*.py"), ROOT / "tools/novel_tasks.py",
                 ROOT / "tools/direct_capture.py"]
        for scene in (PR, DC, "genshin-funk", "zzz-funk"):
            files += [ROOT / "tools" / (scene.replace("-", "_") + ".py"),
                      ROOT / f"scenarios/{scene}/workflow.json",
                      ROOT / f".agents/skills/{scene}-edit/assets/制作记录.md"]
        for src in files:
            target = self.repo / src.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
        for source, filename in (("sine=duration=3", "音乐.wav"),
                                 ("testsrc2=size=128x72:duration=2:rate=30", "片源.mp4")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, filename],
                           cwd=self.repo, check=True)

    def cli(self, engine, *args, error=None):
        entry = engine.replace("-", "_")
        result = subprocess.run([sys.executable, f"tools/{entry}.py", *args],
                                cwd=self.repo, capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def start(self, scene):
        r = self.cli(scene, "start", "--music", "音乐.wav", "--video", "片源.mp4")
        path = self.repo / r["edit"]
        self.task = path.parents[2]
        self.folder = path.parent
        flow = read(self.task / "workflow.snapshot.json")
        self.assertEqual(flow["id"], scene)
        self.assertEqual(flow["skills"], [f"{scene}-edit"])
        for j, step in enumerate(flow["steps"]):
            self.assertEqual(step["dependencies"], [flow["steps"][j-1]["id"]] if j else [])
        edit = read(path)
        edit.update(width=128, height=72, music=[dict(frame=0, song_s=.25)],
                    approved={"v1": dict(style="2d", skin="原皮", ranges=[[10, 39]])},
                    beats=[dict(frame=15, song_s=.5, action_frame=17, event="试拍")])
        if scene == PR:
            edit["shots"] = [dict(src="v1", first=10, last=39, title="测试卡")]
        write(path, edit)
        return r["task"]

    def test_premiere_readback_and_external_review(self):
        key = self.start(PR)
        self.cli(DC, "prepare", key, "--from-s", "0", "--to-s", "1", "--prompt", "试",
                 error="其他场景")
        self.assertEqual(self.cli(PR, "handoff", key)["phase"], "pilot")
        self.assertEqual(self.cli(PR, "check", key)["frames"], 60)
        self.cli(PR, "render", key, "--master", error="Premiere")
        out = self.cli(PR, "handoff", key)
        self.assertEqual(out["phase"], "final")
        sheet = read(self.repo / out["file"])["timeline"]
        self.assertEqual(sheet["marks"][0]["action_frame"], 17)
        project = self.folder / "fixture.prproj"
        project.write_bytes(b"test project")
        data = dict(project=project.relative_to(self.repo).as_posix(), sequence=out["sequence"],
                    fps=60, width=128, height=72, clips=[dict(path="片源.mp4", source_fps=30,
                    source_in=10, source_out=39, start=0, end=60, rect=[0, 0, 128, 72], speed=1)],
                    audio=dict(path="音乐.wav", start=0, end=60, in_sample_48000=12000))
        path = self.folder / "readback.json"
        write(path, data)
        self.cli(PR, "reconcile", key, "--readback", path, error="source_out")
        data["clips"][0]["source_out"] = 40
        write(path, data)
        self.cli(PR, "reconcile", key, "--readback", path)
        # Simulated external output. This does not start Premiere.
        master = self.task / "exports/v001/master.mp4"
        master.parent.mkdir(parents=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=128x72:duration=1:rate=60", "-i", self.repo / "音乐.wav",
                        "-t", "1", "-ac", "2", "-ar", "48000", "-c:v", "libx264", "-c:a", "aac",
                        master], check=True)
        self.cli(PR, "accept", key, "--movie", master)
        self.cli(PR, "review", key, "--master", "--external", "--focus")
        project.write_bytes(b"project changed")
        self.cli(PR, "accept", key, "--movie", master, error="其他回读")
        self.cli(PR, "revise", key, "--stage", "assembly", "--reason", "重排")
        self.assertTrue((self.folder / "motionui-match.json").exists())
        self.assertFalse((self.folder.parent / "v002/motionui-match.json").exists())

    def test_direct_approved_ranges_and_upstream_contract(self):
        key = self.start(DC)
        self.cli(PR, "handoff", key, error="其他场景")
        self.cli(DC, "check", key, error="run-direct")
        self.cli(DC, "prepare", key, "--from-s", ".25", "--to-s", "1.25", "--prompt", "测试")
        bundle = self.folder / "direct-input"
        self.assertEqual(read(bundle / "task.yaml")["video_csv"], "ranges.csv")
        manifest = read(bundle / "ranges.json")
        ref = manifest["ranges"]["range00001"]
        self.assertEqual(direct.mapping(ref, 60), [n for n in range(10, 40) for _ in range(2)])
        self.assertEqual(manifest["from_sample"], 12000)
        # Simulate the upstream entry points in a separate interpreter, with real proxy media.
        repo = self.repo / "upstream"
        (repo / "src").mkdir(parents=True)
        (repo / "configs").mkdir()
        (repo / "U-2-Net/model").mkdir(parents=True)
        weights = repo / "U-2-Net/saved_models/u2net/u2net.pth"
        weights.parent.mkdir(parents=True)
        weights.write_bytes(b"fixture")
        (repo / "src/preprocess").mkdir()
        (repo / "src/preprocess/shot_detect.py").write_text(
            "detect(str(video_path), AdaptiveDetector())", encoding="utf-8")
        (repo / "src/agent").mkdir()
        (repo / "src/agent/planner_summary.py").write_text(
            "    reduced = umap_model.fit_transform(embeddings)\n    labels = clusterer.fit_predict(reduced)",
            encoding="utf-8")
        (repo / "configs/cfg.yaml").write_text("{}", encoding="utf-8")
        (repo / "src/__init__.py").touch()
        (repo / "src/main_preprocess.py").write_text(
            "import sys, pathlib\nassert pathlib.Path(sys.argv[2]).is_file()\n"
            "assert pathlib.Path('U-2-Net/saved_models/u2net/u2net.pth').is_file()\n"
            "assert 'start_in_scene=True' in pathlib.Path('src/preprocess/shot_detect.py').read_text()\n",
            encoding="utf-8")
        (repo / "src/main_agent.py").write_text("""
import shutil, sys
from pathlib import Path
from dataclasses import dataclass
@dataclass
class EditResult:
    video_candidates: list
    total_frames: int
    def generate_video(self, video_paths, output_path, fps=24):
        shutil.copyfile('data/range00001.mp4', output_path)
def main_agent():
    # "file://" + str(candidate_path.absolute())
    assert Path(sys.argv[2]).is_file()
    Path('output').mkdir()
    Path('output/out.log').write_text('Validation disabled or max attempts reached')
    result = EditResult([dict(video_id='range00001', start_frame=0, end_frame=59)], 60)
    result.generate_video({}, Path('tmp.mp4'), fps=60)
    shutil.copyfile('tmp.mp4', sys.argv[4])
""", encoding="utf-8")
        dest = self.folder / "direct-result"
        dest.mkdir()
        args = SimpleNamespace(repo=repo, python=Path(sys.executable))
        with patch.object(direct.subprocess, "check_output", return_value=direct.REV):
            direct.run_direct(args, bundle, dest)
        proposal = read(dest / "proposal.json")
        self.assertEqual(read(dest / "run.json")["validation_fallbacks"], 1)
        shot = proposal["shots"][0]
        self.assertEqual((shot["first"], shot["last"], shot["length_delta"]), (10, 39, 0))
        path = self.folder / "edit.json"
        edit = read(path)
        edit["shots"] = [dict(src=shot["src"], first=shot["first"], last=shot["last"], title="原画")]
        write(path, edit)
        self.cli(DC, "pilot", key)
        self.cli(DC, "check", key)
        self.cli(DC, "render", key, "--master")
        self.cli(DC, "verify", key, "--master")
        self.cli(DC, "review", key, "--master", "--focus")
        self.cli("novel_tasks", "validate", key)
        self.cli(DC, "prepare", key, "--from-s", "0", "--to-s", "1", "--prompt", "试", error="已锁定")
        rev = self.cli(DC, "revise", key, "--stage", "mix", "--reason", "只改听感")
        path = self.repo / rev["edit"]
        write(path, dict(read(path), direct_version=1))
        self.cli(DC, "check", key)
        (dest / "rough.mp4").write_bytes(b"replaced")
        self.cli(DC, "check", key, error="凭证已变化")

    def test_cross_scene_guard(self):
        for old in ("genshin-funk", "zzz-funk"):
            key = self.cli(old, "start", "--music", "音乐.wav")["task"]
            for scene in (PR, DC):
                self.cli(scene, "revise", key, "--reason", "不允许", error="其他场景")


class Conform(unittest.TestCase):
    def test_black_and_partial_exposure(self):
        m = dict(fps=60, from_sample=0, to_sample=48000,
                 ranges={"s": dict(src="v2", first=20, last=49, rate=30)})
        clips = [dict(video_id="BLACK_SCREEN", start_frame=0, end_frame=-1),
                 dict(video_id="BLACK_SCREEN", start_frame=0, end_frame=2),
                 dict(video_id="s", start_frame=1, end_frame=57)]
        result = direct.conform(m, dict(video_candidates=clips, total_frames=60))
        self.assertEqual(result["missing_ranges"], [[0, 3]])
        self.assertEqual(result["shots"][0]["length_delta"], 1)
        self.assertTrue(result["shots"][0]["cadence_changed"])
        clips[-1]["end_frame"] = 60
        with self.assertRaisesRegex(ValueError, "超出核准"):
            direct.conform(m, dict(video_candidates=clips, total_frames=63))
