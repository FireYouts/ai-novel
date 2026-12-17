"""Check the CPU-only review sheet with tiny, task-local media."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import tv_anime_consistency as drawings
from tools.tv_anime import READ, WRITE, digest


def example():
    key = dict(file="原画.png", label='旧图 <a> & "b"')
    return dict(groups=[
        dict(title="对比", kind="face", items=[
            key, dict(file="试片.mkv", frame=2, crop=[3, 4, 10, 10])]),
        dict(title="收回", kind="exaggerated", items=[
            dict(file="试片.mkv", frame=i) for i in (0, 2, 3)])])


@unittest.skipUnless(shutil.which("ffmpeg"), "需要 FFmpeg")
class ConsistencyTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = self.root / "plan.json"
        self.target = self.root / drawings.PARENT / "v001"
        self.review = self.target / "review.json"
        self.image = self.root / "原画.png"
        self.movie = self.root / "试片.mkv"
        self.colors = [(240, 0, 0), (0, 0, 240), (0, 240, 0), (220, 100, 50)]
        raw = b"".join(bytes(x) * (32 * 16) for x in self.colors)
        args = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "32x16", "-i", "-"]
        subprocess.run(args + ["-c:v", "ffv1", "-pix_fmt", "bgr0", str(self.movie),
                               "-frames:v", "1", "-update", "1", str(self.image)], input=raw, check=True)
        WRITE(self.plan, example())

    def reviewed(self):
        drawings.build(self.root, self.plan.name)
        record = READ(self.review)
        record["groups"][0].update(verdict="pass", note="眼距相近")
        record["groups"][1].update(verdict="risk", note="F3 饰件遮挡")
        WRITE(self.review, record)
        return record

    def test_latest_does_not_substitute_an_older_review(self):
        self.assertEqual(drawings.latest(self.root)["state"], "unplanned")
        self.reviewed()
        current = drawings.latest(self.root)
        self.assertEqual((current["state"], current["films"], current["passed"]), ("risk", [], 1))
        drawings.build(self.root, self.plan.name)
        newer = drawings.latest(self.root)
        self.assertEqual((newer["version"], newer["state"]), ("v002", "needs_review"))

    def test_exact_frames_order_reuse_and_archive(self):
        before = [digest(p) for p in [self.image, self.movie]]
        self.reviewed()
        images = sorted(self.target.glob("*.png"))
        self.assertEqual(len(images), 4)
        for image, i in zip(images, (0, 0, 2, 3)):
            rgb = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(image),
                                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
            self.assertEqual(rgb, bytes(self.colors[i]) * (32 * 16))
        html = (self.target / "index.html").read_text(encoding="utf-8")
        self.assertIn("&lt;a&gt; &amp; &quot;b&quot;", html)
        self.assertIn('viewBox="3 4 10 10"', html)
        self.assertIn("有意夸张", html)
        previous = digest(self.review)
        out = drawings.build(self.root, self.plan.name)
        self.assertEqual(out["version"], "v002")
        self.assertEqual([digest(p) for p in [self.image, self.movie]], before)
        self.assertEqual(digest(self.review), previous)
        result = drawings.check(self.root, "v001")
        self.assertEqual(result["pass_count"], 1)
        self.assertEqual(result["risk"][0]["note"], "F3 饰件遮挡")
        with self.assertRaisesRegex(ValueError, "待检查"):
            drawings.check(self.root, "v002")
        (self.target.parent / "v002" / "review.json").write_bytes(self.review.read_bytes())
        with self.assertRaisesRegex(ValueError, "版本"):
            drawings.check(self.root, "v002")

    def test_changed_inputs_or_evidence_require_rebuild(self):
        self.reviewed()
        for path in [self.plan, self.target / "index.html", self.target / "manifest.json"]:
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(drawings.check(self.root, "v001")["pass_count"], 1)
        for path in [self.plan, self.image, self.movie, self.target / "index.html",
                     next(self.target.glob("*.png")), self.target / "manifest.json"]:
            with self.subTest(file=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "已变"):
                    drawings.check(self.root, "v001")
                path.write_bytes(original)

    def test_manual_decisions(self):
        record = self.reviewed()
        for update in [dict(note=" "), dict(verdict="ok"), dict(kind="exaggerated")]:
            bad = READ(self.review)
            bad["groups"][0].update(update)
            WRITE(self.review, bad)
            with self.assertRaises(ValueError):
                drawings.check(self.root, "v001")
            WRITE(self.review, record)
        record["groups"][0].update(verdict="retake", note="F2 下巴突缩")
        WRITE(self.review, record)
        with patch.object(drawings.tv, "project", return_value=self.root), \
             patch.object(sys, "argv", ["tool", "task", "--check", "v001"]), \
             redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(drawings.main(), 1)
        self.assertIn("F2 下巴突缩", stream.getvalue())

    def test_invalid_sources_and_bounds(self):
        for change in [dict(file="../外部.png"), dict(file="原画.png"), dict(frame=True), dict(frame=-1),
                       dict(frame=4), dict(crop=[1, 2, 0, 4]), dict(crop=[0, 5, 30, 12])]:
            with self.subTest(change=change):
                plan = example()
                plan["groups"][0]["items"][1].update(change)
                WRITE(self.plan, plan)
                with self.assertRaises(ValueError):
                    drawings.build(self.root, self.plan.name)
                self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
