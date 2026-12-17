"""Review output, exposure grouping and real 24 fps frame indexes."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import novel_tasks as tasks, tv_anime_frames as frames, tv_anime_review as review


class ReviewTest(unittest.TestCase):
    def test_ranges_and_consecutive_exposures(self):
        self.assertEqual(review.ranges([9, 0, 2, 1, 9, 5, 6]), ["0-2", "5-6", "9"])
        self.assertEqual(review.ranges([]), [])
        self.assertEqual(frames.spans("aabbaa", 0, 6), [[0, 2], [2, 4], [4, 6]])
        self.assertEqual(frames.spans("aabbaa", 1, 5), [[1, 2], [2, 4], [4, 5]])
        self.assertEqual(frames.spans("aabbaa", 1, 3, full=True), [[1, 2], [2, 3]])
        for start, stop in [(-1, 1), (0, 0), (1, 0), (0, 3)]:
            with self.subTest(start=start, stop=stop), self.assertRaises(ValueError):
                frames.spans("aa", start, stop)

    def test_geometry_aggregates_by_group_reason_and_kind(self):
        group = dict(first=21, end=26, group=1, ok=True,
                     cells=[dict(index=i, ok=True) for i in range(5)],
                     transitions=[dict(cells=[i, i+1], ok=True) for i in range(4)])
        report = dict(ok=True, groups=[group])
        self.assertTrue(review.geometry(report)["machine_ok"])
        for i in (0, 1, 4):
            group["cells"][i].update(ok=False, reasons=["shift"])
        group["transitions"][1].update(ok=False, reasons=["shift", "step"])
        group["details"] = [dict(frame=23, ok=False, reason="eye")]
        result = review.geometry(report)
        self.assertFalse(result["machine_ok"])
        self.assertTrue(result["manual_review_required"])
        self.assertEqual(result["groups_id_start_stop"], [[1, 21, 26]])
        self.assertEqual({(a["kind"], a["reason"]): a["frames_inclusive"] for a in result["alerts"]},
                         {("cell", "shift"): ["21-22", "25"], ("transition", "shift"): ["22-23"],
                          ("transition", "step"): ["22-23"], ("detail", "eye"): ["23"]})

    def test_invalid_geometry_coverage_and_numbering(self):
        group = dict(first=7, end=9, group=2, ok=True, cells=[dict(index=0), dict(index=1)],
                     transitions=[dict(cells=[0, 1])])
        for change in [dict(cells=[]), dict(transitions=[]), dict(details=[dict(frame=9)]),
                       dict(cells=[dict(index=0), dict(index=0)]), dict(transitions=[dict(cells=[1, 0])])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                review.geometry(dict(ok=True, groups=[dict(group, **change)]))

    def test_continuity_binds_movie_and_checks_coverage(self):
        movie = Path(__file__)
        area = dict(mean_profile=1, max_profile=2, max_frame=4, handoff=3, contrast_p97=12,
                    coverage=[1, .9, .4], aligned_abs=[1, 2, 3])
        route = dict(sha256=review.digest(movie), regions={"eye": area},
                     outline=dict(max_abs_profile_error_px=[1]*3, peak_extra_step_px=[1]*3,
                                  extra_handoff_px=[1]*3))
        report = dict(routes={"a": route, "b": {}}, active=[0, 2, 4], profile_pairs=2, handoff=[4, 6])
        result = review.continuity(report, "a", movie)
        self.assertEqual(result["regions"]["eye"][-2:], [.4, 6])
        self.assertTrue(result["manual_review_required"])
        self.assertEqual(review.continuity(report, "a", movie, full=True)["routes"], {"a": route})
        for full in (False, True):
            with self.assertRaises(ValueError):
                review.continuity(report, "a", Path(review.__file__), full=full)
            for change in [dict(coverage=[]), dict(aligned_abs=[2]), dict(coverage=[1, .9, 1.01]),
                           dict(max_frame=2), dict(handoff=8), dict(coverage=[1, float("nan"), .4])]:
                with self.subTest(change=change, full=full), patch.dict(area, change), self.assertRaises(ValueError):
                    review.continuity(report, "a", movie, full=full)
        with patch.dict(report, profile_pairs=3), self.assertRaises(ValueError):
            review.continuity(report, "a", movie)

    def test_new_task_snapshot_preserves_workflow_defaults(self):
        scene = "jp-tv-anime"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root/"scenarios"/scene
            folder.mkdir(parents=True)
            shutil.copyfile(tasks.SCENE_ROOT/scene/"workflow.json", folder/"workflow.json")
            with patch.multiple(tasks, ROOT=root, SCENE_ROOT=root/"scenarios", TASK_ROOT=root/"tasks"), \
                    patch.object(tasks, "emit") as emit:
                tasks.new_task(SimpleNamespace(scene=scene, title="test", goal="test", work_id=None))
            task = emit.call_args.args[0]
            snapshot = review.read(root/task["task_path"]/task["workflow_manifest"])
            self.assertEqual(snapshot["voice"], {"engine": "voxcpm2", "mode": "continuation"})
            self.assertIs(snapshot["finish_geometry"], True)
            self.assertIn("finish", task["steps"])
            self.assertEqual(snapshot["review_output"], "compact")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class FrameIndexTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.movie = self.root/"shot.mp4"

    def encode(self, fps):
        # Two identical pairs separated by another drawing. Use lossless H.264.
        source = b"".join(bytes([v])*32*24 for v in (32, 32, 192, 32, 32))
        sp.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray",
                "-s", "32x24", "-framerate", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "0",
                self.movie], input=source, check=True)

    def test_index_and_full_focus_cli_never_replace_existing_output(self):
        self.encode(24)
        movie_hash = review.digest(self.movie)
        out = self.root/"compact"
        summary = frames.build(self.movie, out)
        self.assertEqual(summary["tiles"], 3)
        index = review.read(out/"index.json")
        self.assertEqual(index["spans"], [[0, 2], [2, 3], [3, 5]])
        self.assertEqual(index["sha256"], movie_hash)
        self.assertEqual(len(index["decoded_sha256"]), 5)
        self.assertTrue(index["pages"])
        with self.assertRaises(FileExistsError):
            frames.build(self.movie, out, full=True)
        self.assertEqual(index, review.read(out/"index.json"))
        for name, digest in index["pages"].items():
            self.assertEqual(review.digest(out/name), digest)
        dest = self.root/"focus"
        argv = ["frames", str(self.movie), "--out", str(dest), "--full", "--focus", "1", "5"]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as stdout:
            frames.main()
        self.assertEqual(json.loads(stdout.getvalue())["tiles"], 4)
        focus = review.read(dest/"index.json")
        self.assertTrue(focus["full"])
        self.assertEqual(focus["range"], [1, 5])
        self.assertEqual(focus["spans"], [[1, 2], [2, 3], [3, 4], [4, 5]])
        self.assertEqual(focus["decoded_sha256"], index["decoded_sha256"])
        self.assertEqual(review.digest(self.movie), movie_hash)

    def test_wrong_timestamps_leave_no_index(self):
        self.encode(25)
        out = self.root/"wrong"
        with self.assertRaises(ValueError):
            frames.build(self.movie, out)
        self.assertFalse(out.exists())
