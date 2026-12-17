"""Ink contracts, independent of GPU, model installations, previous tasks and HTTP."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime_ink as ink


def inputs(plan, kind):
    key, = (k for k, v in plan.items() if v["class_type"] == kind)
    return key, plan[key]["inputs"]


class InkGraphTest(unittest.TestCase):
    def test_qwen_matches_reference_latent(self):
        g = ink.graph("qwen", "整理睫毛", 1088, 992, 42105)
        load, image = inputs(g, "LoadImage")
        self.assertEqual(image, {"image": "guide.png"})
        scaled, opts = inputs(g, "ImageScale")
        self.assertEqual(opts["image"], [load, 0])
        self.assertEqual((opts["width"], opts["height"], opts["crop"]), (1088, 992, "disabled"))
        enc, condition = inputs(g, "TextEncodeQwenImage21")
        self.assertEqual(condition["images.image_1"], [scaled, 0])
        self.assertEqual((condition["prompt"], condition["resolution"]), ("整理睫毛", 0))
        _, sample = inputs(g, "KSampler")
        self.assertEqual([sample[k] for k in ("positive", "negative", "latent_image")],
                         [[enc, 0], [enc, 1], [enc, 2]])
        self.assertEqual([sample[k] for k in ("seed", "steps", "cfg", "sampler_name", "scheduler", "denoise")],
                         [42105, 25, 1, "euler", "simple", 1])
        self.assertEqual(sample["model"], [inputs(g, "QwenImage21Cache")[0], 0])

    def test_klein_uses_reference_and_four_step_scheduler(self):
        g = ink.graph("klein", "closed eyes", 1040, 992, 123)
        self.assertEqual(inputs(g, "Flux2Scheduler")[1], {"steps": 4, "width": 1040, "height": 992})
        self.assertEqual(inputs(g, "RandomNoise")[1]["noise_seed"], 123)
        self.assertEqual(inputs(g, "CLIPLoader")[1]["type"], "flux2")
        self.assertEqual(inputs(g, "KSamplerSelect")[1]["sampler_name"], "euler")
        ref, ref_inputs = inputs(g, "ReferenceLatent")
        self.assertEqual(ref_inputs["latent"], [inputs(g, "VAEEncode")[0], 0])
        self.assertEqual(inputs(g, "BasicGuider")[1]["conditioning"], [ref, 0])
        self.assertEqual(inputs(g, "SamplerCustomAdvanced")[1]["latent_image"],
                         [inputs(g, "EmptyFlux2LatentImage")[0], 0])
        self.assertEqual(inputs(g, "SaveImage")[1]["filename_prefix"], "ink")

    def test_invalid_parameters(self):
        args = dict(model="qwen", prompt="draw", width=1024, height=1024, seed=0)
        for key, value in (("model", "flux"), ("prompt", None), ("prompt", "  "), ("seed", -1),
                           ("seed", 2**64), ("seed", True), ("width", 1040), ("height", 1024.0),
                           ("width", 0), ("height", 16416)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                ink.graph(**dict(args, **{key: value}))


class OfflineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(tempfile, "gettempdir", return_value=tmp.name))
        self.guide = self.root / "source.png"
        self.dest = self.root / "output" / "result.png"
        Image.new("RGB", (64, 64), "teal").save(self.guide)

    def test_doctor_missing_and_truncated_files_without_subprocess(self):
        env = {"TV_ANIME_COMFY_DIR": str(self.root), "TV_ANIME_COMFY_PYTHON": str(self.root / "python")}
        with patch.dict(os.environ, env), patch.object(ink.subprocess, "run") as launch:
            state = ink.doctor()
            self.assertFalse(state["ok"])
            self.assertIn(env["TV_ANIME_COMFY_PYTHON"], state["missing"])
            header = b'{"a":{"data_offsets":[0,1]}}'
            for item in state["missing"]:
                path = Path(item)
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(len(header).to_bytes(8, "little") + header + b"x")
            self.assertTrue(ink.doctor()["ok"])
            path = self.root / "models" / "vae" / state["models"]["vae"]
            path.write_bytes(path.read_bytes()[:-1])
            self.assertIn("truncated", " ".join(ink.doctor()["errors"]))
            self.assertFalse(ink.doctor("klein")["ok"])
            launch.assert_not_called()

    def test_isolated_worker_and_checked_output(self):
        args = ("klein", "erase stray marks", 64, 64, 123)
        with patch.object(ink, "doctor", return_value={"ok": True, "python": "python", "comfy": "root"}):
            def run(cmd, **options):
                self.assertEqual(cmd[-2], "--worker")
                self.assertEqual(options["env"]["HF_HUB_OFFLINE"], "1")
                self.assertEqual(options["env"]["TRANSFORMERS_OFFLINE"], "1")
                work = Path(cmd[-1])
                self.assertEqual((work / "guide.png").read_bytes(), self.guide.read_bytes())
                job = json.loads((work / "job.json").read_text(encoding="utf8"))
                self.assertEqual(ink.graph(**job), ink.graph(*args))
                Image.new("RGB", (64, 64), "red").save(work / "ink_00001_.png")
                return ink.subprocess.CompletedProcess(cmd, 0)

            with patch.object(ink.subprocess, "run", side_effect=run) as launch:
                result = ink.generate(self.guide, self.dest, *args)
                self.assertFalse(Path(launch.call_args.args[0][-1]).exists())
                self.assertEqual(json.loads(json.dumps(result))["graph"], ink.graph(*args))
                self.assertEqual(result["sha256"], hashlib.sha256(self.dest.read_bytes()).hexdigest())
                self.assertEqual(result["input_sha256"], hashlib.sha256(self.guide.read_bytes()).hexdigest())
                with self.assertRaises(FileExistsError):
                    ink.generate(self.guide, self.dest, *args)
                launch.assert_called_once()

    def test_bad_outputs_or_intervening_write_do_not_replace_art(self):
        args = (self.guide, self.dest, "qwen", "restore", 64, 64, 0)
        with patch.object(ink, "doctor", return_value={"ok": True}):
            with patch.object(ink, "_launch") as launch:
                for count, size in ((0, 64), (2, 64), (1, 96)):
                    def wrong_output(state, work, job):
                        for i in range(count):
                            Image.new("RGB", (size, 64)).save(work / f"ink_{i}.png")
                    launch.side_effect = wrong_output
                    with self.assertRaises(RuntimeError):
                        ink.generate(*args)
                    self.assertFalse(self.dest.exists())
                    self.assertFalse(launch.call_args.args[1].exists())

                def race(state, work, job):
                    Image.new("RGB", (64, 64)).save(work / "ink_1.png")
                    self.dest.parent.mkdir(exist_ok=True)
                    self.dest.write_bytes(b"author revision")
                launch.side_effect = race
                with self.assertRaises(FileExistsError):
                    ink.generate(*args)
                self.assertEqual(self.dest.read_bytes(), b"author revision")

    def test_busy_worker_fails_fast_and_releases_lock(self):
        with ink._exclusive(), self.assertRaises(RuntimeError), ink._exclusive():
            self.fail("a second worker acquired the same lock")
        with ink._exclusive():
            pass

    def test_non_png_and_failed_worker_leave_no_destination(self):
        state = {"ok": True, "python": "python", "comfy": "root"}
        args = (self.guide, self.dest, "qwen", "restore", 64, 64, 0)
        with patch.object(ink, "doctor", return_value=state), patch.object(ink.subprocess, "run") as run:
            Image.new("RGB", (64, 64)).save(self.guide, "JPEG")
            with self.assertRaisesRegex(ValueError, "PNG"):
                ink.generate(*args)
            run.assert_not_called()
            Image.new("RGB", (64, 64)).save(self.guide)
            run.return_value = ink.subprocess.CompletedProcess([], 1, "failed to load")
            with self.assertRaisesRegex(RuntimeError, "failed to load"):
                ink.generate(*args)
            self.assertFalse(self.dest.exists())
            self.assertFalse(Path(run.call_args.args[0][-1]).exists())


if __name__ == "__main__":
    unittest.main()
