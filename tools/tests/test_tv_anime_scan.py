"""Synthetic 24 fps sources. No task media or external models required."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from tools import tv_anime_scan as scan


def pattern():
    y, x = np.indices((64, 96))
    checker = ((x//4 + y//4) % 2)*96 + 70
    return np.stack([checker, np.full_like(x, 128), np.full_like(y, 128)]).astype(np.uint8)


class DetectionTest(unittest.TestCase):
    def test_mp4_edit_list_clock_requires_exact_samples_and_track(self):
        frames = [dict(width=64, height=64, duration=512, best_effort_timestamp=512*i)
                  for i in range(56)]
        track = dict(time_base="1/12288", nb_frames="56", duration_ts=28672)

        def probe(ticks=28668, raw=track):
            normal = dict(frames=frames, streams=[dict(track, duration_ts=ticks)])
            replies = [sp.CompletedProcess([], 0, stdout=json.dumps(r).encode(), stderr=b"")
                       for r in (normal, dict(streams=[raw]))]
            with patch.object(sp, "run", side_effect=replies):
                return scan.probe(Path("sample.mp4"))

        self.assertEqual(probe(), (56, 64, 64))
        with self.assertRaises(ValueError):
            probe(ticks=28667)
        with self.assertRaises(ValueError):
            probe(raw=dict(track, duration_ts=28668))
        frames[-1]["duration"] = 508
        with self.assertRaises(ValueError):
            probe()
        frames[-1]["duration"] = 512
        frames[10]["best_effort_timestamp"] += 512
        with self.assertRaises(ValueError):
            probe()

    def test_declared_length_and_timeline_must_match(self):
        frames = [dict(width=64, height=64, pix_fmt="yuv444p", best_effort_timestamp=i)
                  for i in range(3)]
        for changes in [{"nb_frames": 4}, {"duration_ts": 4}, {"duration_ts": 2}]:
            stream = dict(time_base="1/24", **changes)
            data = json.dumps(dict(frames=frames, streams=[stream])).encode()
            probe = sp.CompletedProcess([], 0, stdout=data, stderr=b"")
            with patch.object(sp, "run", return_value=probe), self.assertRaises(ValueError):
                scan.probe(Path("sample.mp4"))

    def test_cuts_must_be_ordered_zero_based_integers(self):
        for cuts in [None, [], [1], [0, True], [0, 2, 2], [0, 2, 1], [0, 3], [0, 1.0]]:
            with self.subTest(cuts=cuts), self.assertRaises(ValueError):
                scan.validate_cuts(cuts, 3)

    def test_cuts_isolate_every_metric_and_window(self):
        a = pattern()
        b = np.full_like(a, 24)
        cuts = [0, 2, 4, 5]
        rows = scan.measure([a, a, b, b, a, b, b], cuts)
        self.assertEqual(scan.locate(rows, cuts), [[0, 2], [2, 4], [5, 7]])
        for i, row in enumerate(rows):
            self.assertEqual(row["flags"], [] if i in cuts else ["hold"])
            self.assertIsNone(row["pulse"])
            if i in cuts:
                self.assertIsNone(row["change"])

    def test_small_outline_excursion_and_continuing_motion(self):
        def line(x):
            picture = np.full_like(pattern(), 128)
            picture[0, 18:32, x:x+2] = 12
            return picture
        rows = scan.measure([line(x) for x in [64, 66, 68, 66, 64]], [0])
        scan.locate(rows, [0])
        self.assertEqual([r["frame"] for r in rows if "local_pulse" in r["flags"]], [2])
        self.assertEqual(rows[2]["pulse_xy"], [64, 16])

    def test_continuous_texture_pan_is_not_a_flash(self):
        # At 12 px/frame the 8 px checker repeats every other frame, so a
        # three-frame return alone would flag every interior frame.
        rng = np.random.default_rng(37)
        random_texture = rng.integers(0, 256, pattern().shape, dtype=np.uint8)
        for texture, speed in [(pattern(), 12), (random_texture, 19)]:
            with self.subTest(speed=speed):
                frames = [np.roll(texture, i*speed, axis=2) for i in range(11)]
                rows = scan.measure(frames, [0])
                self.assertEqual(scan.locate(rows, [0]), [])
                if speed == 12:
                    self.assertGreater(rows[5]["pulse_raw"], 8)
                    self.assertEqual(rows[5]["pulse"], 0)

    def test_fast_object_passing_through_tile(self):
        # One tile briefly changes and returns, but the adjacent tiles show
        # continuous movement through the shot.
        frames = []
        for x in range(0, 96, 16):
            picture = np.full_like(pattern(), 128)
            picture[0, 16:32, x:x+16] = 24
            frames.append(picture)
        rows = scan.measure(frames, [0])
        self.assertFalse(any(r["pulse"] for r in rows))

    def test_transition_spike_is_located_at_new_frame(self):
        a, b = pattern(), np.full_like(pattern(), 230)
        rows = scan.measure([a]*4 + [b]*4, [0])
        scan.locate(rows, [0])
        self.assertEqual([r["frame"] for r in rows if "jump" in r["flags"]], [4])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
class MovieTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.movie = Path(folder.name)/"片源.mkv"
        self.out = Path(folder.name)/"scan.json"
        self.cuts = Path(folder.name)/"cuts.json"

    def render(self, frames, *options):
        sp.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-s", "96x64", "-pix_fmt", "yuv444p",
                "-framerate", "24", "-i", "-", *options, "-fps_mode", "passthrough", "-c:v", "ffv1",
                str(self.movie)], input=np.stack(frames).tobytes(), check=True)

    def test_cli_blur_local_chroma_flash_and_full_report(self):
        a = pattern()
        blurred = a.copy()
        blurred[0] = sum(np.roll(a[0].astype(float), i, axis=1) for i in range(-2, 3)) / 5
        flash = a.copy()
        flash[1, 48:56, 80:88] = 244
        self.render([a, a, blurred, a, a, flash, a, a, np.full_like(a, 128)])
        self.cuts.write_text("[0, 8]", encoding="utf-8-sig")
        summary = json.loads(sp.check_output([sys.executable, "-X", "utf8", scan.__file__,
                              str(self.movie), "--out", str(self.out), "--cuts", str(self.cuts)]))
        self.assertNotIn("rows", summary)
        self.assertTrue(summary["manual_review_required"])
        report = json.loads(self.out.read_text(encoding="utf8"))
        self.assertEqual(report["sha256"], hashlib.sha256(self.movie.read_bytes()).hexdigest())
        rows = report["rows"]
        self.assertEqual([r["frame"] for r in rows], list(range(9)))
        self.assertEqual(summary["frames"], len(rows))
        self.assertEqual(summary["risk_frames"], sum(bool(r["flags"]) for r in rows))
        self.assertIn("focus_drop", rows[2]["flags"])
        self.assertIn("local_pulse", rows[5]["flags"])
        self.assertEqual(rows[5]["pulse_xy"], [80, 48])
        self.assertEqual(rows[8]["flags"], [])
        with self.assertRaises(FileExistsError):
            scan.scan(self.movie, self.out)

    def test_summary_preserves_total_for_many_windows(self):
        self.render([pattern()]*36)
        self.cuts.write_text(json.dumps(list(range(0, 36, 2))), encoding="utf8")
        summary = scan.scan(self.movie, self.out, self.cuts)
        self.assertEqual(summary["types"], {"hold": 18})
        self.assertEqual(summary["risk_frames"], 18)
        self.assertEqual(summary["window_count"], 18)
        self.assertEqual(len(summary["windows"]), 12)
        self.assertEqual(len(json.loads(self.out.read_text())["windows"]), 18)

    def test_missing_timestamp_leaves_no_report(self):
        self.render([pattern()]*6, "-vf", "select=not(eq(n\\,2))")
        with self.assertRaises(ValueError):
            scan.scan(self.movie, self.out)
        self.assertFalse(self.out.exists())

    def test_truncated_extra_or_changed_source_leaves_no_report(self):
        self.render([pattern()]*3)
        for count in (2, 4):
            with patch.object(scan, "probe", return_value=(count, 96, 64)), self.assertRaises(ValueError):
                scan.scan(self.movie, self.out)
            self.assertFalse(self.out.exists())
        with patch.object(scan, "digest", side_effect=["A", "B"]), self.assertRaises(ValueError):
            scan.scan(self.movie, self.out)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
