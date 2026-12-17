"""Read-only acting cue validation and sample-accurate dry-dialogue checks."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

from tools import tv_anime as tv, tv_anime_acting as acting


class ActingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.board = tv.READ(tv.EXAMPLE_V2)
        self.board.update(shots=self.board["shots"][:2], edit_frames=24, dub=[])
        self.board["shots"][0]["use"] = [3, 15]
        self.board["shots"][1]["use"] = [21, 33]
        self.voice = dict(dialogue="声音.wav", speech=[
            dict(range=[10, 12], text="你来啦。", intent="惊喜"),
            dict(range=[12, 13], text="嗯。", intent="松口气")])

    def write_audio(self, data, channels=1, width=2, rate=48000):
        path = self.root / self.voice["dialogue"]
        with wave.open(str(path), "wb") as f:
            f.setparams((channels, width, rate, 0, "NONE", ""))
            f.writeframes(data)
        return path

    def test_trimmed_cross_cut_and_overlapping_tracks_without_dialogue(self):
        plan = dict(gaze=[dict(range=[10, 13], intent="移向来人")],
                    turn=[dict(range=[11, 24], intent="肩膀跟上")])
        report = acting.audit(self.root, self.board, plan)
        cue = report["gaze"][0]
        self.assertEqual(cue["shots"], [
            dict(id="S01", edit=[10, 12], source=[13, 15]),
            dict(id="S02", edit=[12, 13], source=[21, 22])])
        self.assertEqual(cue["seconds"], [0.416667, 0.541667])
        self.assertEqual(report["turn"][0]["shots"][-1]["source"], [21, 33])
        self.assertNotIn("dialogue", report)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_speech_pcm_boundaries_and_dbfs(self):
        # Equal and opposite channels must not cancel in the measurements.
        pcm = np.zeros((48000, 2), dtype="<i2")
        pcm[20000:22000] = [16384, -16384]
        pcm[24000:26000] = [-32768, 0]
        self.write_audio(pcm.tobytes(), channels=2)
        signature = tv.signature(self.voice)
        report = acting.audit(self.root, self.board, self.voice)
        self.assertEqual(tv.signature(self.voice), signature)
        left, right = report["speech"]
        self.assertEqual(left["samples"], [20000, 24000])
        self.assertEqual(left["shots"], [dict(id="S01", edit=[10, 12], source=[13, 15])])
        self.assertEqual((left["peak_dbfs"], left["rms_dbfs"]), (-6.02, -9.03))
        self.assertEqual((right["peak_dbfs"], right["rms_dbfs"]), (0, -3.01))
        self.assertEqual(right["text"], "嗯。")
        self.assertEqual(right["shots"][0]["source"], [21, 22])
        self.assertEqual(report["dialogue"]["samples"], 48000)

    def test_invalid_cue_or_missing_intent(self):
        for span in ([], [False, 2], [1.5, 2], [-1, 1], [5, 4], [4, 4], [0, 25], [1, 2, 3]):
            with self.subTest(span=span), self.assertRaisesRegex(ValueError, "越界"):
                acting.audit(self.root, self.board, dict(turn=[dict(range=span, intent="回头")]))
        for kind in acting.TRACKS:
            for second in ([2, 4], [0, 1]):
                rows = [dict(range=r, text="好", intent="回应") for r in ([1, 3], second)]
                with self.subTest(kind=kind, span=second), self.assertRaisesRegex(ValueError, "重叠"):
                    acting.audit(self.root, self.board, {kind: rows})
        for plan in ({}, dict(turn={}), dict(gaze=[dict(range=[1, 2])]),
                     dict(speech=[dict(range=[0, 1], intent="回应")])):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                acting.audit(self.root, self.board, plan)

    def test_voice_file_constraints_and_silent_cue(self):
        with self.assertRaisesRegex(ValueError, "dialogue"):
            acting.audit(self.root, self.board, dict(speech=self.voice["speech"]))
        with self.assertRaisesRegex(ValueError, "相对路径"):
            acting.audit(self.root, self.board, dict(self.voice, dialogue="../outside.wav"))
        for options in (dict(rate=24000), dict(width=1), dict(channels=3)):
            self.write_audio(bytes(96000), **options)
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "PCM"):
                acting.audit(self.root, self.board, self.voice)
        for length in (47999, 48001):
            self.write_audio(bytes(length * 2))
            with self.assertRaisesRegex(ValueError, "等长"):
                acting.audit(self.root, self.board, self.voice)
        pcm = np.zeros(48000, dtype="<i2")
        pcm[23999] = 30000
        pcm[26000] = 20000
        path = self.write_audio(pcm.tobytes())
        with self.assertRaisesRegex(ValueError, r"speech\[1\].*没有信号"):
            acting.audit(self.root, self.board, self.voice)
        path.write_bytes(path.read_bytes()[:-2])
        with self.assertRaisesRegex(ValueError, "截断"):
            acting.audit(self.root, self.board, self.voice)

    def test_director_distinguishes_optional_missing_stale_and_bad_evidence(self):
        def status():
            return acting.status_for_board(self.root, self.board)
        self.assertEqual(status()["status"], "no_plan")
        (self.root / "drafts").mkdir()
        (self.root / "results").mkdir()
        plan = self.root / "drafts/acting.json"
        record = self.root / "results/acting.json"
        tv.WRITE(plan, self.voice)
        self.write_audio(np.arange(48000, dtype="<i2").tobytes())
        self.assertEqual(status()["status"], "unrecorded")
        tv.WRITE(record, acting.audit(self.root, self.board, self.voice))
        self.assertEqual(status()["status"], "current")
        self.write_audio(np.ones(48000, dtype="<i2").tobytes())
        self.assertIn("dialogue", status()["changed"])
        self.voice["speech"][0]["intent"] = "激动"
        tv.WRITE(plan, self.voice)
        self.board["title"] = "新镜头表"
        self.assertEqual(status()["status"], "stale")
        self.assertIn("board_hash", status()["changed"])
        self.assertIn("acting_hash", status()["changed"])
        self.write_audio(b"")
        self.assertEqual(status()["status"], "invalid")

    def test_cli_reads_alternate_board_in_task(self):
        drafts = self.root / "drafts"
        drafts.mkdir()
        tv.WRITE(drafts / "acting.json", self.voice)
        tv.WRITE(drafts / "B.json", self.board)
        self.write_audio(np.arange(48000, dtype="<i2").tobytes())
        argv = ["tv_anime_acting.py", "unit-test", "--board", "drafts/B.json"]
        with patch.object(tv, "project", return_value=self.root) as lookup, patch("sys.argv", argv):
            report = acting.main()
        lookup.assert_called_once_with("unit-test")
        self.assertEqual(report["frames"], 24)
        self.assertEqual(report["board"], "drafts/B.json")
        self.assertEqual(report["dialogue"]["channels"], 1)
        self.assertFalse((self.root / "results").exists())


if __name__ == "__main__":
    unittest.main()
