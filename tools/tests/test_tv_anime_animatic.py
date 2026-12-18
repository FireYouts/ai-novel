"""Frame-accurate editorial previews without a sampler, GPU or existing tasks."""
from array import array
from pathlib import Path
import shutil
import tempfile
import unittest

from PIL import Image

from tools import tv_anime as tv, tv_anime_animatic as ani
from tools.tests.test_tv_anime import ffmpeg, render_fixture


class PlanTests(unittest.TestCase):
    def test_first_progress_pixel_on_long_timeline(self):
        row = dict(id="S01", method="blocking", edit=[0, 46])
        timeline = dict(frames=3840, shots=[row])
        part = dict(kind="video", source=[0, 1], edit=[0, 1])
        strip = next(ani.slate(1280, timeline, row, part))
        self.assertEqual(strip[-1280*3:][:6], bytes.fromhex("64d5c6 101e30"))

    def test_hold_boundaries_and_explicit_guide_override(self):
        s = dict(id="S01", first="a.png", last="c.png", frames=17, use=[2, 15],
                 guides=[dict(frame=6, file="b.png")])
        self.assertEqual([(p["source"], p["key"]) for p in ani.spans(s)],
                         [([2, 3], 0), ([3, 11], 6), ([11, 15], 16)])
        s.update(engine=dict(mode="External"), source="source.mp4")
        self.assertEqual(ani.spans(s)[0]["file"], "source.mp4")
        s["animatic"] = dict(file="previz.mp4", method="Blender")
        self.assertEqual(ani.spans(s), [dict(file="previz.mp4", kind="video", source=[2, 15])])
        self.assertEqual(ani.timecode(24*3600+24*60+6), "01:01:00:06")

    def test_ref2va_fallback_and_invalid_cues(self):
        s = dict(id="S02", engine=dict(mode="Ref2VA"), frames=124, ref_images=["a.png"],
                 use=[12, 102], ref_videos=["run.mp4"])
        self.assertEqual(ani.spans(s)[0]["file"], "a.png")
        keyed = dict(s, guides=[dict(frame=0, file="open.png"), dict(frame=123, file="end.png")])
        self.assertEqual([p["file"] for p in ani.spans(keyed)], ["open.png", "end.png"])
        del s["ref_images"]
        self.assertEqual(ani.spans(s)[0]["file"], "run.mp4")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            board = tv.READ(tv.EXAMPLE)
            for change in (dict(frames=[3, 3]), dict(frames=[0, 241]), dict(frames=[1.5, 2]),
                           dict(gain_db=float("nan")), dict(gain_db=True)):
                board["animatic_audio"] = [dict(file="temp.wav", frames=[0, 24]) | change]
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "临时声音"):
                    ani.plan(root, board)
            del board["animatic_audio"]
            board["shots"][0]["animatic"] = dict(file="../escape.mp4")
            with self.assertRaisesRegex(ValueError, "相对路径"):
                ani.plan(root, board)
            self.assertFalse((root / "revisions").exists())


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class PreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "预演 test"
        inputs = self.root / "inputs"
        inputs.mkdir(parents=True)
        self.board = tv.READ(tv.EXAMPLE_V2)
        self.board.update(canvas=[96, 64], shots=self.board["shots"][:2], edit_frames=24, dub=[])
        first, second = self.board["shots"]
        first.update(use=[3, 15], animatic=dict(file="inputs/走位.mp4", method="Blender 预演"))
        second.update(use=[21, 33])
        for name, color in ((second["first"], "red"), (second["last"], "white")):
            Image.new("RGB", (96, 64), color).save(self.root / name)
        render_fixture(first=inputs, last=True, width=96, height=64, frames=24,
                       output=inputs / "走位.mp4")

    def audio(self, movie):
        samples = array("h", ffmpeg("-i", movie, "-map", "0:a:0", "-ac", "1", "-f", "s16le", "-"))
        return [max(map(abs, samples[f*2000+300:(f+1)*2000-300])) for f in range(24)]

    def test_frame_mapping_mixing_and_isolation(self):
        first_version = ani.render(self.root, self.board)
        self.assertEqual(max(self.audio(first_version["video"])), 0)  # no embedded sound
        self.board["animatic_audio"] = [
            dict(file="inputs/走位.mp4", frames=[3, 9], gain_db=-6),
            dict(file="inputs/走位.mp4", frames=[17, 22]),
        ]
        initial_hash = tv.signature(self.board)
        result = ani.render(self.root, self.board)
        self.assertEqual(tv.signature(self.board), initial_hash)
        self.assertEqual(tv.digest(Path(first_version["video"])), first_version["media"]["sha256"])
        self.assertEqual(Path(result["video"]).parent.name, "v002")
        self.assertFalse((self.root / "results").exists())
        self.assertFalse((self.root / "exports").exists())
        report = Path(result["review"]).read_text(encoding="utf-8")
        self.assertEqual(report.count("- [ ]"), 10)
        self.assertIn("Blender 预演", report)
        timeline = tv.READ(Path(result["timeline"]))
        self.assertEqual(timeline["media"]["frames"], 24)
        self.assertEqual(timeline["shots"][0]["parts"][0]["source"], [3, 15])
        self.assertEqual([part["edit"] for part in timeline["shots"][1]["parts"]], [[12, 19], [19, 24]])
        colors = ffmpeg("-i", result["video"], "-vf", "crop=48:48:24:24,scale=1:1",
                        "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        self.assertGreater(colors[1], colors[2])  # green at source frame 3
        self.assertGreater(colors[5], colors[4])  # blue at source frame 4
        self.assertGreater(colors[12*3], 220)  # next shot, red
        self.assertLess(colors[18*3+1], 12)
        self.assertGreater(colors[19*3+1], 230)  # switches to white
        levels = self.audio(result["video"])
        self.assertEqual([n for n, level in enumerate(levels) if level > 300],
                         [*range(3, 9), *range(17, 22)])
        self.assertGreater(levels[19], levels[6]*1.7)

    def test_preview_rejects_missing_source_frames_and_wrong_fps(self):
        source = self.root / "inputs/走位.mp4"
        part = dict(kind="video", source=[22, 26])
        with self.assertRaisesRegex(ValueError, "源帧 24"):
            list(ani.picture_frames(source, part, 96, 64))
        other = self.root / "inputs/25.mp4"
        ffmpeg("-i", str(source), "-r", "25", str(other))
        with self.assertRaisesRegex(ValueError, "24 fps"):
            list(ani.picture_frames(other, part, 96, 64))


if __name__ == "__main__":
    unittest.main()
