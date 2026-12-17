"""Local, CPU-only checks for the plate workflow. No inference or downloads."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime_enhance as up


class EnhanceTest(unittest.TestCase):
    def test_doctor_rejects_wrong_weights_and_missing_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "realesr-animevideov3.pth").write_bytes(b"bad checkpoint")
            with patch.dict(os.environ, TV_ANIME_UPSCALE_CACHE=tmp,
                            TV_ANIME_COMFY_PYTHON=str(root / "missing.exe")):
                info = up.doctor()
            self.assertFalse(info["ok"])
            self.assertIn("SHA256", str(info["missing"]))
            self.assertIn("missing.exe", str(info["missing"]))
            self.assertIn("download=0", up.ARTEMIS)
            with self.assertRaises(ValueError):
                up.doctor("unknown")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_both_encoders_keep_frames_and_audio(self):
        def aac(path):
            return sp.check_output(["ffmpeg", *up.FF, "-i", path, "-map", "0:a:0",
                                    "-c:a", "copy", "-f", "adts", "-"])

        with tempfile.TemporaryDirectory() as tmp:
            source, plate, rgb = [Path(tmp) / name for name in ("底片.mp4", "参考.mp4", "增强.mp4")]
            sp.run(["ffmpeg", *up.FF, "-f", "lavfi", "-i", "testsrc2=s=48x80:r=24:d=0.2",
                    "-f", "lavfi", "-i", "sine=sample_rate=48000:duration=0.2", "-ac", "2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", source], check=True)
            fake = dict(kind="topaz", model="test", version="test", reference_app="test",
                        native_scale=2, scale=2, ok=True, meta=tmp, data=tmp, executable="ffmpeg")
            with patch.object(up, "doctor", return_value=fake), patch.object(up, "ARTEMIS", "scale=iw*2:ih*2"):
                report = up.enhance(source, plate, "topaz")
                self.assertEqual(json.loads(json.dumps(report))["width"], 96)
                with self.assertRaises(FileExistsError):
                    up.enhance(source, plate, "topaz")
            sp.run(up._encoder(source, rgb, 48, 80, "rgb48le"), input=bytes(96*160*6*5), check=True)
            for path in (plate, rgb):
                probe = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                         "-show_streams", "-of", "json", path])
                video = json.loads(probe)["streams"][0]
                self.assertEqual((video["width"], video["height"], video["nb_frames"]), (96, 160, "5"))
                self.assertEqual(video["color_transfer"], "iec61966-2-1")
                self.assertEqual(aac(path), aac(source))
