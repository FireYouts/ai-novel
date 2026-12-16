"""临时生成 WAV 和含 AAC 的 MP4，不改现有剪辑项目。"""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import wave

import numpy as np

from tools import funk_sync


RATE = funk_sync.RATE


@unittest.skipUnless(shutil.which("ffmpeg"), "需要 FFmpeg")
class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.movie = self.root / "导出.mp4"
        self.plan = dict(frames=60, fps=60, audio="原音.wav", audio_in_s=0)
        self.rng = np.random.default_rng(20261216)

    def noise(self, size):
        return self.rng.integers(-12000, 12000, size=size, dtype="<i2")

    def measure(self, original, rendered):
        with wave.open(str(self.root / self.plan["audio"]), "wb") as src:
            src.setparams((1, 2, RATE, 0, "NONE", ""))
            src.writeframes(original.astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-n",
                        "-f", "lavfi", "-i", "color=black:s=32x32:r=60",
                        "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
                        "-c:v", "mpeg4", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", self.movie], input=rendered.astype("<i2").tobytes(), check=True)
        output = funk_sync.measure(self.root, self.movie, self.plan)
        json.dumps(output, allow_nan=False)
        return output

    def test_original_inpoint_and_partial_tail(self):
        self.plan.update(audio_in_s=.25, frames=247)
        audio = self.noise(247 * 800)
        data = self.measure(np.concatenate([self.noise(RATE // 4), audio]), audio)
        windows = data["windows"]
        self.assertEqual(data["reliable_windows"], 3)
        self.assertEqual(data["max_abs_lag_ms"], 0)
        self.assertEqual(windows[0]["start_s"], 0)
        self.assertAlmostEqual(windows[-1]["end_s"], 247 / 60)
        for a, b in zip(windows, windows[1:]):
            self.assertEqual(a["end_s"], b["start_s"])

    def test_local_shift_both_directions_same_total_duration(self):
        self.plan.update(frames=360)
        original = self.noise(6 * RATE)
        early, aligned, late = np.split(original, 3)
        rendered = np.concatenate([early[800:], np.zeros(800), aligned,
                                   np.zeros(1440), late[:-1440]])
        data = self.measure(original, rendered)
        self.assertEqual([w["lag_samples"] for w in data["windows"]], [-800, 0, 1440])
        self.assertEqual(data["max_abs_lag_ms"], 30)

    def test_repeated_sine_silence_and_unrelated_audio(self):
        self.plan.update(frames=360)
        sine = 10000 * np.sin(np.arange(2 * RATE) * 440 * (2*np.pi/RATE))
        prefix = np.concatenate([sine, np.zeros(2 * RATE)])
        data = self.measure(np.concatenate([prefix, self.noise(2 * RATE)]),
                            np.concatenate([prefix, self.noise(2 * RATE)]))
        self.assertEqual(data["reliable_windows"], 0)
        self.assertIsNone(data["max_abs_lag_ms"])
        for w, reason in zip(data["windows"], ("重复", "静音", "相关性不足"), strict=True):
            self.assertIn(reason, w["reason"])
            self.assertIsNone(w["lag_samples"])
            self.assertIsNone(w["lag_ms"])

    def test_missing_tail_not_treated_as_aligned(self):
        self.plan.update(frames=240)
        audio = self.noise(4 * RATE)
        data = self.measure(audio, audio[:2 * RATE])
        self.assertEqual(data["reliable_windows"], 1)
        self.assertIn("采样不足", data["windows"][-1]["reason"])
        self.assertIsNone(data["windows"][-1]["lag_ms"])
