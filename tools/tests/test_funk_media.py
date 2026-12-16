"""实际解码短小的临时片，覆盖正常及异常音画时间轴。"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import funk_media


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "需要 FFmpeg")
class MediaTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "验收 sample.mp4"

    def render(self, *options, audio="sine=frequency=440:sample_rate=48000:duration=1"):
        inputs = ["-f", "lavfi", "-i", "color=black:s=160x90:r=25:d=1"]
        if audio:
            inputs += ["-f", "lavfi", "-i", audio, "-c:a", "aac"]
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *inputs,
                        "-c:v", "mpeg4", *options, self.path], check=True)

    def check(self, **changes):
        target = dict(width=160, height=90, fps=25, frames=25)
        result = funk_media.inspect(self.path, **(target | changes))
        json.dumps(result, allow_nan=False)
        return result

    def test_constant_black_not_a_decode_failure(self):
        self.render()
        data = self.check()
        self.assertEqual(data["errors"], [])
        self.assertTrue(data["decoded"])
        self.assertEqual(data["video"]["frames"], 25)
        self.assertLess(abs(data["av_end_ms"]), 25)
        self.assertFalse(data["audio"]["silent"])
        self.assertLess(data["audio"]["integrated_lufs"], -10)
        self.assertLess(data["audio"]["true_peak_dbtp"], -1)

    def test_mismatched_specification(self):
        self.render()
        result = self.check(width=80, height=45, fps=30, frames=26)
        for problem in ("尺寸", "帧率", "帧数"):
            self.assertIn(problem, "".join(result["errors"]))

    def test_fractional_rate_rounding(self):
        stream = dict(codec_type="video", codec_name="h264", width=160, height=90,
                      time_base="1/30000", avg_frame_rate="30000/1001")
        rows = [{"pts": i * 1001, "duration": 1001} for i in range(1050)]
        report = {"errors": []}
        funk_media._timeline(stream, rows, 29.97, report)
        self.assertEqual(report["errors"], [])
        rows[1]["pts"] = 0
        funk_media._timeline(stream, rows, 29.97, report)
        self.assertIn("PTS 未严格递增", "".join(report["errors"]))

    def test_missing_audio(self):
        self.render(audio=None)
        self.assertIn("缺少音频轨", self.check()["errors"])

    def test_drift_can_cancel_before_the_end(self):
        # 首尾对齐，且每步仅偏离一个时间基单位，片中仍可能错位。
        for kind in ("video", "audio"):
            with self.subTest(kind=kind):
                stream = dict(codec_type=kind, codec_name="synthetic", time_base="1/1000",
                              avg_frame_rate="25/1", width=160, height=90, sample_rate=48000, channels=2)
                rows = [dict(pts=i*40 + min(i, 100-i), duration=40, nb_samples=1920) for i in range(101)]
                report = {"errors": [], "warnings": []}
                funk_media._timeline(stream, rows, 25, report)
                self.assertEqual(report[kind]["max_step_error_ms"], 1.0)
                self.assertEqual(report[kind]["max_drift_ms"], 50.0)
                self.assertIn("累计漂移", "".join(report["errors"]))

    def test_same_phase_and_opposite_phase_are_not_interchangeable(self):
        for sign in ("+", "-"):
            with self.subTest(sign=sign):
                self.path = self.path.with_name(f"相位{sign}.mp4")
                tone = "0.2*sin(600*PI*t)"
                self.render("-c:a", "alac", audio=f"aevalsrc={tone}|{sign}{tone}:s=48000:d=1")
                data = self.check()
                self.assertEqual(data["errors"], [])
                audio = data["audio"]
                self.assertFalse(audio["silent"])
                self.assertAlmostEqual(audio["true_peak_dbtp"], -14, delta=.2)
                if sign == "-":
                    self.assertIn("相位抵消", "".join(data["warnings"]))
                    self.assertTrue(audio["mono_silent"] or audio["mono_true_peak_dbtp"] < -60)
                else:
                    self.assertFalse(audio["mono_silent"])
                    self.assertAlmostEqual(audio["mono_lufs"], audio["integrated_lufs"] - 3, delta=.2)
                    self.assertNotIn("相位抵消", "".join(data["warnings"]))

    def test_display_geometry_is_separate_from_encoded_dimensions(self):
        self.render("-vf", "setsar=4/3")
        result = self.check()
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["video"]["sample_aspect_ratio"], "4:3")
        self.assertIn("像素宽高比", "".join(result["warnings"]))
        stream = dict(codec_type="video", codec_name="h264", width=160, height=90,
                      time_base="1/25", avg_frame_rate="25/1", side_data_list=[dict(rotation=-90)])
        funk_media._timeline(stream, [dict(pts=0)], 25, result)
        self.assertEqual(result["video"]["rotation"], -90)
        self.assertIn("旋转", "".join(result["warnings"]))

    def test_digital_silence(self):
        self.render(audio="anullsrc=r=48000:d=1")
        result = self.check()
        self.assertTrue(result["audio"]["silent"])
        self.assertIn("静音", "".join(result["errors"]))

    def test_loud_peak_is_a_warning(self):
        self.render(audio="aevalsrc=1.1*sin(2*PI*300*t):s=48000:d=1")
        result = self.check()
        self.assertEqual(result["errors"], [])
        self.assertIn("真峰值", "".join(result["warnings"]))

    def test_delayed_audio(self):
        self.render("-af", "asetpts=PTS+0.15/TB")
        result = self.check()
        self.assertGreater(result["av_start_ms"], 100)
        self.assertGreater(result["av_end_ms"], 100)
        self.assertIn("起点偏差", "".join(result["errors"]))
        self.assertIn("终点偏差", "".join(result["errors"]))

    def test_missing_video_interval(self):
        self.render("-vf", r"setpts=PTS+2*gte(N\,12)", "-fps_mode", "vfr")
        self.assertIn("画面时间不连续", "".join(self.check()["errors"]))

    def test_missing_audio_interval(self):
        self.render("-af", r"aselect=not(between(t\,0.4\,0.55))")
        self.assertIn("音频时间不连续", "".join(self.check()["errors"]))

    def test_broken_or_missing_file(self):
        self.assertTrue(self.check()["errors"])
        self.path.write_bytes(b"invalid")
        self.assertIn("ffprobe", "".join(self.check()["errors"]))
