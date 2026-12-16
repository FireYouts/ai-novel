"""Exercise local dubbing without loading any weights or reading personal audio."""
from array import array
import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from tools import tv_anime_voice as voice


def sample():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setparams((1, 2, 22050, 0, "NONE", ""))
        f.writeframes(array("h", [0, 3000, 0, -2000]*80).tobytes())
    return buffer.getvalue()


class VoiceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for name in (".venv/Scripts/python.exe", "indextts/infer_v2.py", "LICENSE_ZH.txt",
                     "checkpoints/config.yaml", "checkpoints/gpt.pth", "checkpoints/s2mel.pth"):
            p = self.home / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"unloaded test fixture")
        (self.home / "checkpoints/hf_cache").mkdir()
        self.out = self.home / "声音" / "D01.wav"

    def test_prompt_rewinds_and_full_generated_wave(self):
        reads = []

        class FakeTTS:
            def _load_and_cut_audio(self, f, sr=None):
                reads.append((sr, f.read()))

            def infer(self, **args):
                self._load_and_cut_audio(args["spk_audio_prompt"])
                self._load_and_cut_audio(args["spk_audio_prompt"], sr=16000)
                return 22050, array("h", [0, 1000, -140, 1])

        data = voice.infer(FakeTTS(), sample(), dict(text="等一下！", emotion=voice.EMOTION, speed=1.))
        self.assertEqual(reads, [(None, sample()), (16000, sample())])
        self.assertEqual(voice.inspect_wav(data)["samples"], 4)

    @patch.object(voice.subprocess, "check_output")
    def test_preflight_and_worker_isolation(self, child):
        prompt = "这里有引号'和换行\n以及 $env:USERPROFILE"
        wav = base64.b64encode(sample())
        child.side_effect = [wav, wav, b"log\nTV_WAV="+wav]
        args = self.home, "等一下！", prompt, self.out
        self.assertTrue(voice.render(*args, check=True)["check_only"])
        self.assertFalse(self.out.parent.exists())
        self.assertEqual(child.call_count, 1)
        call = child.call_args
        self.assertNotIn(prompt, " ".join(call.args[0]))
        self.assertEqual(json.loads(base64.b64decode(call.kwargs["input"]))["text"], prompt)
        info = voice.render(*args)
        worker = child.call_args
        self.assertEqual(worker.kwargs["env"]["CUDA_VISIBLE_DEVICES"], "-1")
        self.assertEqual(worker.kwargs["env"]["HF_HUB_OFFLINE"], "1")
        self.assertEqual(info["request"]["text"], "等一下！")
        self.assertEqual(self.out.read_bytes(), sample())
        self.assertEqual(set(p.name for p in self.out.parent.iterdir()),
                         {"D01.wav", "D01.source.json", "LICENSE-IndexTTS2.txt"})
        with self.assertRaises(FileExistsError):
            voice.render(*args)
        self.assertEqual(child.call_count, 3)

    @patch.object(voice.subprocess, "check_output")
    def test_failures_are_not_published(self, child):
        args = self.home, "等一下！", "普通话。", self.out
        for options in [dict(emotion=[0]*7), dict(speed=0), dict(seed=-1)]:
            with self.assertRaises(ValueError):
                voice.render(*args, **options)
        child.assert_not_called()
        child.side_effect = [base64.b64encode(sample()), b"model error"]
        with self.assertRaises(ValueError):
            voice.render(*args)
        self.assertFalse(self.out.parent.exists())
