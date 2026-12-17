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
    def test_multiple_references_leave_target_and_control_separate(self):
        args = ("qwen", "以<image2>为人物参考", 1024, 576, 4)
        self.assertEqual(ink.graph(*args, reference_count=0), ink.graph(*args))
        g = ink.graph(*args, reference_count=15, control="edges.png", mask="mask.png")
        images = {n["inputs"]["image"]: [k, 0] for k, n in g.items() if n["class_type"] == "LoadImage"}
        _, enc = inputs(g, "TextEncodeQwenImage21")
        self.assertEqual(enc["images.image_1"], [inputs(g, "ImageScale")[0], 0])
        for i in range(2, 17):
            self.assertEqual(enc[f"images.image_{i}"], images[f"ref_{i}.png"])
        _, patcher = inputs(g, "ZImageFunControlnet")
        self.assertEqual(patcher["image"], images["control.png"])
        self.assertEqual(patcher["inpaint_image"], enc["images.image_1"])
        self.assertEqual(len(images), 17)

    def test_invalid_reference_count_or_backend(self):
        for value in (True, -1, 16, 1.0, "1", None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "reference_count"):
                ink.graph("qwen", "draw", 64, 64, 0, reference_count=value)
        with self.assertRaisesRegex(ValueError, "Qwen"):
            ink.graph("klein", "draw", 64, 64, 0, reference_count=1)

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
        self.assertEqual(inputs(g, "QwenImage21Cache")[1]["device"], "auto")
        self.assertFalse(any(n["class_type"] == "ModelPatchLoader" for n in g.values()))

    def test_control_target_is_separate_from_visual_reference(self):
        control = Path("私有路径/轮廓图.png")
        g = ink.graph("qwen", "整理脸部", 1056, 992, 42, control)
        images = {n["inputs"]["image"]: [k, 0] for k, n in g.items() if n["class_type"] == "LoadImage"}
        self.assertEqual(set(images), {"guide.png", "control.png"})
        scaled, ref = inputs(g, "ImageScale")
        self.assertEqual(ref["image"], images["guide.png"])
        enc, positive = inputs(g, "TextEncodeQwenImage21")
        self.assertEqual(positive["images.image_1"], [scaled, 0])
        cache, cache_args = inputs(g, "QwenImage21Cache")
        self.assertEqual(cache_args["device"], "off")
        loader, weight = inputs(g, "ModelPatchLoader")
        self.assertEqual(weight["name"], "Qwen-Image-2.1-Fun-Controlnet-Union.safetensors")
        node, apply = inputs(g, "ZImageFunControlnet")
        self.assertEqual(apply, dict(model=[cache, 0], model_patch=[loader, 0], vae=positive["vae"],
                                     image=images["control.png"], strength=.8, start_percent=0., end_percent=1.))
        sample = inputs(g, "KSampler")[1]
        self.assertEqual(sample["model"], [node, 0])
        self.assertEqual(sample["latent_image"], [enc, 2])
        self.assertEqual(sample["steps"], 25)

    def test_qwen_mask_uses_white_as_regeneration_and_keeps_the_guide(self):
        for edge in (None, Path("edges.png")):
            g = ink.graph("qwen", "touch up", 640, 384, 2, edge, .65, mask=Path("matte.png"))
            mask, opts = inputs(g, "LoadImageMask")
            self.assertEqual(opts, dict(image="mask.png", channel="red"))
            node = inputs(g, "ZImageFunControlnet")[1]
            self.assertEqual(node["mask"], [mask, 0])
            self.assertEqual(node["inpaint_image"], [inputs(g, "ImageScale")[0], 0])
            self.assertEqual(node["strength"], .65)
            self.assertEqual("image" in node, edge is not None)
        with self.assertRaises(ValueError):
            ink.graph("klein", "test", 640, 384, 2, mask=Path("mask.png"))
        with self.assertRaises(ValueError):
            ink.graph("klein", "test", 640, 384, 2, control=Path("edges.png"))
        for strength in (float("nan"), float("inf"), -11, 11, True, "0.8"):
            with self.subTest(strength=strength), self.assertRaises(ValueError):
                ink.graph("qwen", "test", 640, 384, 2, Path("edge.png"), strength)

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

    def test_extra_images_keep_order_hashes_and_private_paths(self):
        refs = [self.root / name for name in ("姿势.png", "脸.png")]
        Image.new("RGB", (128, 64), "pink").save(refs[0])
        Image.new("RGB", (35, 75), "navy").save(refs[1])
        args = ("qwen", "保持<image1>构图", 64, 64, 3)

        def run(state, work, job):
            self.assertEqual(job["reference_count"], 2)
            self.assertEqual(ink.graph(**json.loads(json.dumps(job))), ink.graph(*args, reference_count=2))
            self.assertNotIn(str(self.root), str(job))
            for i, p in enumerate(refs, 2):
                self.assertEqual((work / f"ref_{i}.png").read_bytes(), p.read_bytes())
            Image.new("RGB", (64, 64)).save(work / "ink_01.png")

        with patch.object(ink, "doctor", return_value={"ok": True}) as doctor, \
                patch.object(ink, "_launch", side_effect=run) as launch:
            result = ink.generate(self.guide, self.dest, *args, references=(refs[0], str(refs[1])))
            doctor.assert_called_once_with("qwen")
            self.assertFalse(launch.call_args.args[1].exists())
            self.assertEqual(result["references_sha256"], [hashlib.sha256(p.read_bytes()).hexdigest() for p in refs])
            self.assertNotIn(str(self.root), str(result))

    def test_invalid_extra_images_fail_before_worker(self):
        args = (self.guide, self.dest, "qwen", "整理", 64, 64, 3)
        bad = self.root / "bad.png"
        with patch.object(ink, "doctor", return_value={"ok": True}), patch.object(ink, "_launch") as launch:
            for refs in (None, self.guide, str(self.guide), {self.guide}, [0], [""], [self.guide] * 16):
                with self.subTest(refs=refs), self.assertRaises(ValueError):
                    ink.generate(*args, references=refs)
            with self.assertRaises(FileNotFoundError):
                ink.generate(*args, references=[bad])
            Image.new("RGB", (64, 64)).save(bad, "JPEG")
            with self.assertRaisesRegex(ValueError, "ref_2"):
                ink.generate(*args, references=[bad])
            Image.new("RGB", (64, 64)).save(bad, save_all=True, append_images=[Image.new("RGB", (64, 64), "red")])
            with self.assertRaisesRegex(ValueError, "ref_3"):
                ink.generate(*args, references=[self.guide, bad])
            self.assertFalse(self.dest.exists())
            launch.assert_not_called()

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
            controlled = ink.doctor("qwen", control=True)
            self.assertFalse(controlled["ok"])
            model_patch = self.root / "models/model_patches" / ink.FUN_PATCH
            self.assertIn(str(model_patch), controlled["missing"])
            loader = self.root / "comfy_extras/nodes_model_patch.py"
            self.assertIn(str(loader), controlled["missing"])
            loader.write_text("# outdated ComfyUI", encoding="utf8")
            self.assertIn("lacks QwenImage21FunControlPatch", " ".join(ink.doctor(control=True)["errors"]))
            model_patch.parent.mkdir()
            model_patch.write_bytes(len(header).to_bytes(8, "little") + header + b"x")
            self.assertIn("Fun ControlNet", " ".join(ink.doctor(control=True)["errors"]))
            self.assertTrue(ink.doctor()["ok"])
            path = self.root / "models" / "vae" / state["models"]["vae"]
            path.write_bytes(path.read_bytes()[:-1])
            self.assertIn("truncated", " ".join(ink.doctor()["errors"]))
            self.assertFalse(ink.doctor("klein")["ok"])
            launch.assert_not_called()

    def test_control_and_mask_are_private_validated_and_bound_by_hash(self):
        edge, mask = self.root / "轮廓.png", self.root / "重画区域.png"
        Image.new("RGB", (64, 64), "black").save(edge)
        Image.new("L", (64, 64), 255).save(mask)
        args = ("qwen", "fix", 64, 64, 123, edge, .73, mask)

        def run(state, work, job):
            self.assertEqual((work / "control.png").read_bytes(), edge.read_bytes())
            self.assertEqual((work / "mask.png").read_bytes(), mask.read_bytes())
            self.assertEqual(ink.graph(**json.loads(json.dumps(job))), ink.graph(*args))
            Image.new("RGB", (64, 64), "red").save(work / "ink_1.png")

        with patch.object(ink, "doctor", return_value={"ok": True}) as doctor, \
                patch.object(ink, "_launch", side_effect=run) as launch:
            result = ink.generate(self.guide, self.dest, *args)
            doctor.assert_called_once_with("qwen", control=True)
            self.assertFalse(launch.call_args.args[1].exists())
            self.assertEqual(result["graph"], ink.graph(*args))
            self.assertEqual(result["control_sha256"], hashlib.sha256(edge.read_bytes()).hexdigest())
            self.assertEqual(result["mask_sha256"], hashlib.sha256(mask.read_bytes()).hexdigest())
            Image.new("L", (64, 64)).save(mask, "JPEG")
            with self.assertRaisesRegex(ValueError, "mask"):
                ink.generate(self.guide, self.root / "bad.png", *args)
            launch.assert_called_once()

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
                self.assertNotIn("references_sha256", result)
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
