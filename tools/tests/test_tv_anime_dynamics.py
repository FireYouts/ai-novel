"""Check edit boundaries, optional upstream exposures and decoded motion independently."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime_dynamics as d


class DynamicsTests(unittest.TestCase):
    def test_trimmed_ranges_and_cut_reset(self):
        edit = dict(frames=8, shots=[dict(id="S01", use=[2, 6]), dict(id="S03", use=[9, 13])])
        spans, cuts = d.layout(edit, 8, [0, 2, 4, 7])
        self.assertEqual(spans, {"S01": (0, 4), "S03": (4, 8)})
        self.assertEqual(cuts, [0, 2, 4, 7])
        r = d.analyze([None, 15, 0, 12, 18, 0, 17, 22], spans, cuts, {})
        self.assertFalse(r["pauses"])
        self.assertEqual([x["review"] for x in r["joins"]], [[0, 4], [2, 7], [4, 8]])
        self.assertIsNone(r["segments"][-1]["peak_frame"])
        self.assertNotIn("exposure", r["segments"][1])
        with self.assertRaises(ValueError):
            d.layout(edit, 8, [0, 2, 2])
        with self.assertRaises(ValueError):
            d.layout(dict(edit, frames=9), 9, None)

    def test_thresholds_strict_and_cumulative(self):
        changes = [None, 20, 0.01, 11, 0, 10, 0.099, 5, 0, 2.5, 0.1, 20]
        r = d.analyze(changes, {"S01": (0, len(changes))}, [0], {})
        self.assertEqual(r["pause_counts"], {"2.5": 3, "5": 2, "10": 1})
        self.assertEqual([x["frame"] for x in r["pauses"]], [2, 4, 6])
        self.assertEqual(r["pauses"][0]["range"], [0, 4])

    def test_trimmed_exposures_with_cutaway(self):
        spans = {"S01": (0, 3), "S02": (3, 6), "S04": (6, 10)}
        mapping = d.read_timing({"1": dict(source="A", frames=[1, 2, 3]),
                                 "S04": dict(source="A", frames=[3, 3, 7, 5])}, spans)
        r = d.analyze([None] + [9]*9, spans, [0, 3, 6], mapping)
        self.assertEqual(r["edge_reuse"], [dict(source="A", key=3, before=2, after=6)])
        x = r["segments"][2]["exposure"]
        self.assertEqual(x["film_range"], [6, 8])
        self.assertEqual(x["skips"], [dict(frame=8, before=3, after=7),
                                      dict(frame=9, before=7, after=5)])
        self.assertFalse(r["pauses"])
        row = dict(source="B", frames=[1, 2, 3])
        for table in ({"S03": row}, {"S01": row, "1": row}, {"S04": row},
                      {"S02": dict(row, frames=[False, 1, 2])}):
            with self.assertRaises(ValueError):
                d.read_timing(table, spans)

    def test_join_windows_clipped_to_one_second_each_side(self):
        r = d.analyze([None] + [0]*89, {"S01": (0, 90)}, [0, 48], {})
        self.assertEqual(r["joins"][0]["review"], [24, 72])

    @unittest.skipUnless(shutil.which("ffprobe") and shutil.which("ffmpeg"), "需要 FFmpeg")
    def test_archive_comparison_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "new"
            folder = root / "exports/v001"
            folder.mkdir(parents=True)
            movie = folder / "film.mp4"
            frames = b"".join(bytes([v])*2048 for v in (0, 255, 255, 0, 255, 255, 0, 0))
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "rawvideo", "-pix_fmt",
                            "gray", "-s", "64x32", "-framerate", "24", "-i", "pipe:0",
                            "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", str(movie)],
                           input=frames, check=True)
            d.tv.WRITE(folder / "media.json", dict(sha256=d.tv.digest(movie), fps=24,
                                                 frames=8, canvas=[64, 32]))
            d.tv.WRITE(folder / "edit.json", dict(frames=8, shots=[
                dict(id="S01", use=[1, 5]), dict(id="S02", use=[0, 4])]))
            old = Path(tmp) / "old"
            shutil.copytree(root, old)
            (root / "cuts.json").write_text("[0,2]", encoding="utf-8")
            d.tv.WRITE(old / "timing.json", {"1": dict(source="A", frames=[2, 4, 4, 5])})
            args = ["new", "v001", "--cuts", "cuts.json", "--baseline", "old", "v001",
                    "--baseline-timing", "timing.json", "--out", "revisions/ab.json"]
            with patch.object(d.tv, "project", side_effect=lambda name: Path(tmp) / name):
                result = d.main(args)
                self.assertEqual(result["current"]["strong_frames"], [])
                self.assertEqual(result["baseline"]["strong_frames"], [2])
                data = d.tv.READ(root / "revisions/ab.json")
                self.assertFalse(data["same_edit_ranges"])
                self.assertTrue(data["manual_review_required"])
                self.assertEqual(data["baseline"]["segments"][0]["exposure"]["repeats"], 1)
                self.assertFalse((old / "revisions").exists())
                with self.assertRaisesRegex(ValueError, "新的 JSON"):
                    d.main(args)
                with self.assertRaises(ValueError):
                    d.main(["new", "v001", "--out", "../outside.json"])
                movie.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "哈希"):
                    d.main(["new", "v001"])


if __name__ == "__main__":
    unittest.main()
