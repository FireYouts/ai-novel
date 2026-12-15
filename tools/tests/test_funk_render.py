"""用逐帧变亮的灰度标记检查非整数帧时基、取帧顺序与片尾。"""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import wave

from tools.funk_render import render


class RenderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.target = self.root / "样片 01.mp4"
        self.shot = dict(path="原片.mp4", source_fps=30, rect=[3, 1, 57, 57])
        self.plan = dict(
            width=128, height=72, fps=30, frames=8, audio="配乐.wav", audio_in_s=0.5,
            shots=[dict(self.shot, indices=[31, 31, 32, 34, 39, 40]), dict(self.shot, indices=[4, 5])],
        )
        with wave.open(str(self.root / self.plan["audio"]), "wb") as music:
            music.setparams((1, 2, 48000, 0, "NONE", ""))
            # 前半秒静音，之后 500 Hz 方波。末尾比输出短 800 个样本。
            tone = (bytes([0, 8]) * 48 + bytes([0, 248]) * 48) * 125
            music.writeframes(bytes(24000 * 2) + tone)

    def make_video(self):
        frames = b"".join(bytes([32 + 4 * i]) * 4096 + bytes([128]) * 2048 for i in range(48))
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "rawvideo", "-s", "64x64", "-pix_fmt", "yuv420p",
            "-framerate", "30", "-i", "-", "-c:v", "libx264", "-crf", "0", "-g", "12",
            "-video_track_timescale", "16000", self.root / self.shot["path"],
        ], input=frames, check=True)

    def test_frame_order_audio_and_sizes(self):
        self.make_video()
        for preview, width, height in [(True, 64, 36), (False, 128, 72)]:
            output = self.root / f"成片 {preview}.mp4"
            render(self.plan, self.root, output, preview=preview)
            probe = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", output])
            video, audio = json.loads(probe)["streams"]
            self.assertEqual((video["width"], video["height"], video["nb_frames"]), (width, height, "8"))
            self.assertEqual((audio["codec_name"], audio["sample_rate"], audio["channels"]), ("aac", "48000", 2))
            self.assertAlmostEqual(float(audio["duration"]), 8 / 30, delta=0.002)
            decoded = subprocess.check_output([
                "ffmpeg", "-v", "error", "-i", output, "-an", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-",
            ])
            for i, frame_no in enumerate([31, 31, 32, 34, 39, 40, 4, 5]):
                row = (i * width * height * 3 // 2) + height // 2 * width
                self.assertAlmostEqual(decoded[row + width // 2], 32 + 4 * frame_no, delta=2)
                self.assertAlmostEqual(decoded[row + 1], 16, delta=2)
                self.assertAlmostEqual(decoded[row + width - 2], 16, delta=2)
            pcm = subprocess.check_output([
                "ffmpeg", "-v", "error", "-i", output, "-vn", "-ac", "1", "-f", "u8", "-",
            ])
            self.assertGreater(max(pcm[2000:3000]), 130)

    def test_short_audio_or_truncated_source_does_not_publish(self):
        self.plan["audio_in_s"] = 0.6
        with self.assertRaisesRegex(ValueError, "音轨长度"):
            render(self.plan, self.root, self.target, preview=True)
        self.make_video()
        self.plan["audio_in_s"] = 0.5
        self.plan["shots"][-1]["indices"] = [47, 48]
        with self.assertRaisesRegex(ValueError, "源帧 48"):
            render(self.plan, self.root, self.target, preview=True)
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.root.glob(".funk-*")))

    def test_existing_target_untouched(self):
        self.target.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            render(self.plan, self.root, self.target, preview=True)
        self.assertEqual(self.target.read_bytes(), b"original")
