"""真实 FFmpeg 解码合成音频，整个测试仅写系统临时目录。"""

import json
from pathlib import Path
import tempfile
import unittest
import wave

import numpy as np

from tools import funk_music


class MusicTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "合成 拍点.wav"

    def analyze_audio(self, seconds, clicks):
        sample_rate = 24000
        signal = np.zeros(round(seconds * sample_rate), dtype="<i2")
        for t in clicks:
            offset = round(t * sample_rate)
            signal[offset:offset + 36] = 24000
        with wave.open(str(self.path), "wb") as src:
            src.setparams((1, 2, sample_rate, 0, "NONE", ""))
            src.writeframes(signal.tobytes())
        original = self.path.read_bytes()
        data = funk_music.analyze(self.path)
        self.assertEqual(original, self.path.read_bytes())
        json.dumps(data, allow_nan=False)
        return data

    def test_regular_clicks(self):
        times = np.arange(0.25, 8, 0.5)
        data = self.analyze_audio(8.25, times)
        self.assertAlmostEqual(data["bpm_hint"], 120, delta=0.5)
        self.assertEqual(data["bpm_alternatives"], [60.0, 240.0])
        np.testing.assert_allclose(data["onsets_s"], times, atol=0.02)
        self.assertEqual(data["duration_s"], 8.25)
        self.assertEqual([w["end_s"] for w in data["windows"]], [4, 8, 8.25])
        self.assertTrue(all(len(w["onsets_s"]) <= 3 for w in data["windows"]))
        self.assertIn("120", funk_music.markdown(data))

    def test_silent_excerpt(self):
        data = self.analyze_audio(0.2, [])
        self.assertEqual(data["onsets_s"], [])
        self.assertEqual(data["bpm_alternatives"], [])
        self.assertIsNone(data["bpm_hint"])
        self.assertIsNone(data["windows"][0]["rms_dbfs"])
        self.assertIn("静音", funk_music.markdown(data))

    def test_close_attacks_not_counted_twice(self):
        data = self.analyze_audio(1, [0.2, 0.23, 0.7, 0.75])
        self.assertEqual(len(data["onsets_s"]), 2)
        self.assertIsNone(data["bpm_hint"])

    def test_missing_and_invalid_files(self):
        with self.assertRaisesRegex(ValueError, "找不到"):
            funk_music.analyze(self.path)
        self.path.write_bytes(b"not audio")
        with self.assertRaisesRegex(ValueError, "解码失败"):
            funk_music.analyze(self.path)
