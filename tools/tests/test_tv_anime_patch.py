"""Tiny CPU-only registration, hold, exposure and mux tests."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools import tv_anime_patch as patch


FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
class PatchTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.base = self.root / "底片.mp4"
        self.dest = self.root / "输出" / "成片.mp4"
        self.sheet = self.root / "画稿.png"
        self.audio = self.root / "声音.mp4"
        # Lossless YUV plate. The upper-left luma records the true frame number.
        self.raw = np.empty((12, 96, 96), np.uint8)
        self.raw[:, :64] = (np.arange(12)[:, None, None]*5 + 20)
        self.raw[:, 64:80] = 100
        self.raw[:, 80:] = 146
        self.raw[:, 64:80, 36:48] = 164
        self.raw[:, 80:, 36:48] = 90
        subprocess.run([*FF, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "96x64", "-r", "24",
                        "-i", "-", "-c:v", "libx264", "-qp", "0", "-vf",
                        "setparams=color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709:range=tv",
                        str(self.base)], input=self.raw.tobytes(), check=True)
        subprocess.run([*FF, "-f", "lavfi", "-i", "sine=440:sample_rate=48000:duration=0.5",
                        "-ac", "2", "-c:a", "aac", str(self.audio)], check=True)

    def decode(self):
        import numpy as np

        data = subprocess.check_output([*FF, "-i", str(self.dest), "-an", "-f", "rawvideo",
                                        "-pix_fmt", "yuv420p", "-"])
        return np.frombuffer(data, np.uint8).reshape(-1, 96, 96).astype(int)

    def test_register_translation_middle_anchor_and_hold(self):
        clip = self.root / "参考.mp4"
        plane = self.raw.copy()
        plane[:, :64] = 30
        shifts = [(0, 0), (-3, 2), (2, 1), (0, 0), (3, -2), (0, 3), (-1, -1)]
        for i, (x, y) in enumerate(shifts):
            plane[i, 24+y:31+y, 38+x:46+x] = 190
            plane[i, 28+y:34+y, 39+x:41+x] = 115
        subprocess.run([*FF, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "96x64", "-r", "24",
                        "-i", "-", "-c:v", "libx264", "-qp", "0", str(clip)],
                       input=plane.tobytes(), check=True)
        groups = [dict(crop=[32, 32, 26, 12], cells=[dict(span=[1, 7], frame=3)], track=4),
                  dict(crop=[20, 20, 0, 0], cells=[dict(span=[0, 3], frame=2)], track=6),
                  dict(crop=[32, 32, 26, 12], cells=[dict(span=[3, 6], frame=5)], track=0)]
        result = patch.register(clip, groups, [2, 5])
        self.assertEqual(result[0], [[-3, 2], [-3, 2], [0, 0], [3, -2], [3, -2], [-1, -1]])
        self.assertEqual(result[1:], [[[0, 0]]*3, [[0, 0]]*3])
        json.dumps(result)

    def test_four_cells_exact_switches_audio_colors_and_repeated_exposure(self):
        import numpy as np
        from PIL import Image

        colors = np.array([[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [255, 255, 255]]], np.uint8)
        Image.fromarray(colors.repeat(20, 0).repeat(24, 1)).save(self.sheet)
        group = dict(crop=[32, 28, 24, 16], track=0, cells=[
            dict(span=[a, a+2], frame=a) for a in (2, 4, 6, 8)])
        holds = [1, 4, 10]
        xy = patch.register(self.base, [group], holds)
        info = patch.compose(self.base, self.audio, self.dest, [group], [self.sheet], xy, holds)
        json.dumps(info)
        self.assertEqual(info["frames"], 12)
        self.assertEqual(info["canvas"], [96, 64])
        self.assertEqual(info["holds"], holds)
        stream, original = patch._video(self.dest), patch._video(self.base)
        for tag in ("color_space", "color_range", "color_transfer", "color_primaries"):
            self.assertEqual(stream[tag], original[tag])
        self.assertEqual(stream["pix_fmt"], "yuv420p")

        def audio(path):
            return subprocess.check_output([*FF, "-i", str(path), "-map", "0:a", "-c:a", "copy",
                                            "-f", "adts", "-"])

        self.assertEqual(audio(self.audio), audio(self.dest))
        pixels = self.decode()
        expected = [20, 20, 63, 63, 63, 173, 32, 32, 235, 235, 235, 75]
        np.testing.assert_allclose(pixels[:, 30, 40], expected, atol=3)
        # F4 crosses the cell change and F10 crosses the end of the whole group.
        origin = [0, 0, 2, 3, 3, 5, 6, 7, 8, 9, 9, 11]
        np.testing.assert_allclose(pixels[:, 4, 4], self.raw[origin, 4, 4], atol=2)
        np.testing.assert_allclose(pixels[:, 16, 24], self.raw[origin, 16, 24], atol=3)
        np.testing.assert_allclose(pixels[0, 64:], self.raw[0, 64:], atol=3)
        before = self.dest.read_bytes()
        with self.assertRaises(FileExistsError):
            patch.compose(self.base, self.audio, self.dest, [group], [self.sheet], xy, holds)
        self.assertEqual(before, self.dest.read_bytes())
        self.assertEqual([self.dest], list(self.dest.parent.iterdir()))

    def test_single_cell_mask_odd_offsets_follow_the_current_frame(self):
        import numpy as np
        from PIL import Image

        Image.new("RGB", (48, 32), "white").save(self.sheet)
        group = dict(crop=[32, 28, 30, 16], mask=[12, 14, 9, 8], track=5,
                     cells=[dict(span=[1, 7], frame=1)])
        xy = [[0, 0], [3, -1], [-3, 3], [1, -3], [5, 0], [0, 0]]
        patch.compose(self.base, self.audio, self.dest, [group], [self.sheet], [xy], [])
        pixels = self.decode()[:, :64]
        for n, (dx, dy) in enumerate(xy, 1):
            ys, xs = np.nonzero(pixels[n] > 150)
            self.assertAlmostEqual(xs.mean(), 41.5+dx, delta=.2)
            self.assertAlmostEqual(ys.mean(), 29.5+dy, delta=.2)
        self.assertLess(pixels[0].max(), 100)
        self.assertLess(pixels[7].max(), 100)

    def test_untagged_plate_outside_patch_preserves_yuv_samples_before_encoding(self):
        import numpy as np
        from PIL import Image

        Image.new("RGB", (8, 8), "white").save(self.sheet)
        plate = np.random.default_rng(17).integers(16, 235, size=(3, 96, 96), dtype=np.uint8)
        group = dict(crop=[8, 8, 36, 24], cells=[dict(span=[1, 2], frame=1)])
        graph = patch._graph([group], [[[0, 0]]], "bt709", "tv")
        data = subprocess.check_output([
            *FF, "-filter_complex_threads", "2", "-f", "rawvideo", "-pix_fmt", "yuv420p",
            "-s", "96x64", "-framerate", "24", "-i", "-", "-i", str(self.sheet),
            "-filter_complex", graph, "-map", "[out]", "-pix_fmt", "yuv420p",
            "-f", "rawvideo", "-"], input=plate.tobytes())
        diff = np.frombuffer(data, np.uint8).reshape(plate.shape) != plate
        self.assertFalse(diff[[0, 2]].any())
        self.assertTrue(diff[1, 24:32, 36:44].any())
        diff[1, 24:32, 36:44] = False
        diff[1, 64:].reshape(2, 32, 48)[:, 12:16, 18:22] = False
        self.assertFalse(diff.any())

    def test_failed_export_does_not_publish_partial_output(self):
        from PIL import Image

        Image.new("RGB", (24, 24), "white").save(self.sheet)
        group = dict(crop=[24, 24, 8, 8], cells=[dict(span=[9, 13], frame=9)])
        with self.assertRaises(ValueError):
            patch.compose(self.base, self.audio, self.dest, [group], [self.sheet], [[[0, 0]]*4], [])
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.dest.parent.iterdir()))
