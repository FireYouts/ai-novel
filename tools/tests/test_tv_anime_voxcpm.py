"""Exercise the real CLI dispatch and offline contract without loading a speech model."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import wave

from tools import tv_anime_voice as voice, tv_anime_voxcpm as vox


class ContinuationTest(unittest.TestCase):
    def test_new_default_is_pure_continuation(self):
        flow = Path(voice.__file__).resolve().parents[1] / "scenarios/jp-tv-anime/workflow.json"
        self.assertEqual(json.loads(flow.read_text(encoding="utf8"))["voice"],
                         dict(engine="voxcpm2", mode="continuation"))
        argv = ["tv_anime_voice.py", "--prompt-wav", "外部.wav", "--prompt-text", "样本原话。",
                "--text", "要去吗？", "--out", "干声.wav", "--start", "0.5", "--end", "4"]
        with (patch.object(vox, "run", return_value={}) as call, patch.object(voice, "render") as old,
              patch.object(sys, "argv", argv), redirect_stdout(io.StringIO())):
            voice.main()
            old.assert_not_called()
        args = call.call_args.kwargs
        self.assertEqual(args["takes"], [dict(text="要去吗？", seed=1071)])
        self.assertEqual((args["start"], args["end"]), (.5, 4.))
        model = Mock()
        vox.continue_line(model, args["prompt_wav"], args["prompt_text"], args["takes"][0]["text"])
        model.generate.assert_called_once_with(
            text="要去吗？", prompt_wav_path="外部.wav", prompt_text="样本原话。",
            reference_wav_path=None, cfg_value=2., inference_timesteps=12, max_len=96,
            normalize=False, denoise=False, retry_badcase=True)

    def test_no_implicit_sapi_or_ignored_override(self):
        argv = ["tv_anime_voice.py", "--prompt-text", "同一段。", "--text", "新台词。", "--check"]
        with (patch.object(voice, "render", return_value={}) as old,
              patch.object(vox, "run") as new, redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO())):
            for extra in [[], ["--prompt-wav", "a.wav", "--speed", "2"]]:
                with patch.object(sys, "argv", argv+extra), self.assertRaises(SystemExit):
                    voice.main()
            old.assert_not_called()
            new.assert_not_called()
            with patch.object(sys, "argv", argv+["--engine", "index2"]):
                voice.main()
            old.assert_called_once()

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is required to select WAV excerpts")
    def test_temporary_excerpt_privacy_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            for name in (".venv/Scripts/python.exe", "weights/config.json", "weights/model.safetensors",
                         "weights/audiovae.pth", "weights/tokenizer.json"):
                p = home / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"test")
            sample = home / "private.wav"
            with wave.open(str(sample), "wb") as f:
                f.setparams((2, 2, 48000, 0, "NONE", ""))
                f.writeframes(b"\x0a\x05\x0a\x05"*48000)
            dest = home / "out" / "D01.wav"
            args = dict(prompt_wav=sample, prompt_text="只在本机的原句。", home=home, out=dest,
                        start=.25, end=.75, takes=[dict(text="我要出发了。", seed=0)])
            report = vox.run(**args, check=True)
            self.assertEqual(report["prompt"]["samples"], 24000)
            self.assertFalse(dest.parent.exists())
            for bad in (dict(end=.1), dict(end=2.), dict(start=float("nan")), dict(prompt_text=" ")):
                with self.assertRaises(ValueError):
                    vox.run(**(args | bad), check=True)

            runner = vox.subprocess.run
            staging = []
            def invoke(command, **kwargs):
                if command[-1] != "--worker":
                    return runner(command, **kwargs)
                self.assertEqual(kwargs["env"]["HF_HUB_OFFLINE"], "1")
                req = json.loads(kwargs["input"])
                self.assertEqual(req["transcript"], args["prompt_text"])
                self.assertEqual(req["takes"][0]["seed"], 0)
                folder = Path(req["tmp"])
                staging.append(folder)
                shutil.copyfile(folder/"prompt.wav", folder/"0.wav")

            with patch.object(vox.subprocess, "run", side_effect=invoke):
                vox.run(**args)
                saved = dest.read_bytes()
                meta = dest.with_suffix(".source.json").read_text(encoding="utf8")
                for secret in (str(sample), sample.name, args["prompt_text"]):
                    self.assertNotIn(secret, meta)
                self.assertEqual(json.loads(meta)["output"]["samples"], 24000)
                self.assertFalse(staging[0].exists())
                with self.assertRaises(FileExistsError):
                    vox.run(**args)
                self.assertEqual(saved, dest.read_bytes())
                self.assertEqual(len(staging), 1)
