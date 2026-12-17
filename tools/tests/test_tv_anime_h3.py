"""H3 graph contract. Set TV_ANIME_TEST_COMFY=1 to import the real nodes."""
import contextlib
import hashlib
import io
from itertools import product
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime_h3 as h3
from tools import tv_anime_weights as weights


class H3Test(unittest.TestCase):
    def test_interior_guides_chain_to_the_actual_guider(self):
        guides = [{"frame": 1, "file": Path("keys/eyes.png")},
                  {"frame": 16, "file": "front.png"},
                  {"frame": 54, "file": Path("angle.png")}]
        for sampler in ("standard", "turbo"):
            for last in (None, "end.png"):
                args = dict(first="start.png", last=last, sampler=sampler, prompt="test", frames=56)
                base = h3.build_graph(**args)
                self.assertEqual(base, h3.build_graph(**args, guides=[]))
                g = h3.build_graph(**args, guides=guides)
                self.assertEqual(g["7"], base["7"])  # Endpoint count and Qwen prompt stay fixed.
                self.assertEqual(g["14"]["inputs"]["latent_image"], ["7", 1])
                guider = g[g["14"]["inputs"]["guider"][0]]
                link = guider["inputs"]["conditioning"]
                for row in reversed(guides):
                    self.assertEqual(link[1], 0)
                    self.assertEqual(g[link[0]]["class_type"], "MiniMaxH3AddGuide")
                    node = g[link[0]]["inputs"]
                    self.assertEqual(node["frame_idx"], row["frame"])
                    self.assertEqual(node["vae"], ["3", 0])
                    self.assertEqual(node["latent"], ["7", 1])
                    image_id, slot = node["image"]
                    self.assertEqual(slot, 0)
                    self.assertEqual(g[image_id], dict(class_type="LoadImage",
                                                      inputs=dict(image=Path(row["file"]).name)))
                    link = node["positive"]
                self.assertEqual(link, ["7", 0])

    def test_interior_guides_reject_wrong_modes_frames_and_paths(self):
        args = dict(first="a.png", prompt="test", frames=55)
        valid = {"frame": 12, "file": "mid.png"}
        for bad in (1, valid, [None], [{}], [dict(valid, label="x")], [valid, valid],
                    [valid, dict(valid, frame=5)],
                    *([dict(valid, frame=n)] for n in (True, 2.0, "2", -1, 0, 54, 55)),
                    *([dict(valid, file=p)] for p in (None, 3, " ", Path("."), "../x.png"))):
            with self.subTest(guides=bad), self.assertRaises(ValueError):
                h3.build_graph(**args, guides=bad)
        with self.assertRaises(ValueError):
            h3.build_graph(prompt="test", last="end.png", guides=[valid])
        with self.assertRaises(ValueError):
            h3.build_graph(prompt="<Picture 1>", mode="Ref2VA", first="x.png",
                           ref_images=["x.png"], guides=[valid])
        with self.assertRaises(ValueError), patch.object(h3, "doctor", side_effect=AssertionError):
            h3.render(output="test.mp4", **args, guides=[valid, valid])

    def test_interior_guides_use_private_worker_files_and_keep_provenance(self):
        def fake(state, work, job, check):
            self.assertFalse(check)
            json.dumps(job)
            for row in job["guides"]:
                self.assertEqual(Path(row["file"]).name, row["file"])
                self.assertEqual((work / row["file"]).read_bytes(), bytes([row["frame"]]))
            (work / "take_00001_.mp4").write_bytes(b"rendered")

        with tempfile.TemporaryDirectory() as d, patch.object(h3, "_launch", side_effect=fake), \
                patch.object(h3, "doctor", return_value={"ok": True}):
            root = Path(d)
            first = root / "first.png"
            first.write_bytes(b"first")
            guides = []
            for frame in (16, 28):
                path = root / str(frame) / "first.png"
                path.parent.mkdir()
                path.write_bytes(bytes([frame]))
                guides.append(dict(frame=frame, file=path if frame == 16 else str(path)))
            receipt = h3.render(first=first, output=root / "v1.mp4", prompt="look", guides=guides)
            graph = receipt["graph"]
            self.assertEqual(graph["20"]["inputs"]["image"], "guide-16.png")
            self.assertEqual(graph["22"]["inputs"]["image"], "guide-28.png")
            self.assertNotIn(str(root), str(graph))
            self.assertEqual(first.read_bytes(), b"first")

    def test_full_preflight_includes_two_guides(self):
        job = h3._check_job(None, h3.profile())
        g = h3.build_graph(**job)
        self.assertEqual(sum(n["class_type"] == "MiniMaxH3AddGuide" for n in g.values()), 2)

    def test_ref_loader_choice_never_changes_fl2va(self):
        for value in ("0", "1"):
            with patch.dict(os.environ, {"TV_ANIME_REF_MMAP": value}):
                self.assertEqual(h3._read_only_ref("Ref2VA"), value == "1")
                self.assertFalse(h3._read_only_ref("FL2VA"))
        with patch.dict(os.environ, {"TV_ANIME_REF_MMAP": "bad"}), self.assertRaises(ValueError):
            h3._read_only_ref("Ref2VA")

    def test_c_default_and_independent_mapping(self):
        config = h3.profile()
        self.assertEqual(config, dict(mode="FL2VA", sampler="standard", steps=20))
        defaults = h3.build_graph(first="first.png", prompt="hold")
        self.assertEqual(defaults, h3.build_graph(first="first.png", prompt="hold", sampler="standard",
                                                  width=1344, height=768, steps=20))
        self.assertEqual(defaults["11"]["inputs"]["scheduler"], "simple")
        self.assertEqual(defaults["13"]["inputs"]["sampler_name"], "res_multistep")
        self.assertFalse({"8", "9"} & defaults.keys())
        for flag in ("1", "0"):
            with patch.dict(os.environ, {"TV_ANIME_FL_MMAP": flag, "TV_ANIME_REF_MMAP": "0"}):
                self.assertEqual(h3._read_only_fl(config), flag == "1")
                self.assertFalse(h3._read_only_fl(h3.profile(steps=6)))
                self.assertFalse(h3._read_only_fl(h3.profile("Ref2VA")))
                self.assertFalse(h3._read_only_ref("Ref2VA"))
        with patch.dict(os.environ, {"TV_ANIME_FL_MMAP": "invalid"}), self.assertRaises(ValueError):
            h3._read_only_fl(config)

    def test_step_and_seed_changes_are_isolated(self):
        common = dict(first="a.png", prompt="hold")
        base = h3.build_graph(**common, steps=6)
        self.assertEqual(base, h3.build_graph(**common, mode="FL2VA", sampler="turbo", steps=6,
                                             width=864, height=480, seed=1))
        eight = h3.build_graph(**common, steps=8)
        self.assertEqual(eight["11"]["inputs"]["steps"], 8)
        self.assertEqual([k for k in eight if eight[k] != base[k]], ["11"])
        new_seed = h3.build_graph(**common, steps=6, seed=1357)
        self.assertEqual(new_seed["12"]["inputs"]["noise_seed"], 1357)
        self.assertEqual([k for k in base if base[k] != new_seed[k]], ["12"])
        for bad in ({"sampler": "standard", "steps": 6}, {"steps": 6.0}, {"steps": 4},
                    {"sampler": "unknown"}, {"steps": True}, {"mode": "Ref2VA", "sampler": "turbo"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h3.profile(**bad)

    def test_standard_graph_and_preflight_do_not_require_turbo(self):
        g = h3.build_graph(first="one.png", last="two.png", prompt="turn", sampler="standard")
        self.assertFalse(any("Turbo" in n["class_type"] for n in g.values()))
        self.assertEqual(g["13"]["inputs"]["sampler_name"], "res_multistep")
        self.assertEqual(g["11"]["inputs"]["steps"], 20)
        self.assertEqual(g["10"]["inputs"]["model"], ["1", 0])
        self.assertEqual(g["11"]["inputs"]["model"], ["1", 0])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"TV_ANIME_COMFY_DIR": tmp}):
            status = h3.doctor(sampler="standard")
        self.assertNotIn("turbo", status["models"])
        self.assertNotIn("time_grid", status["models"])
        self.assertTrue(all("Turbo" not in s for s in status["errors"]))

    def test_ref_modalities_are_wired_to_correct_autogrow_ports(self):
        with patch.dict(os.environ, {"TV_ANIME_REF_DIT": "local_ref2va.safetensors",
                                     "TV_ANIME_REF_ENCODER": "native32b"}):
            g = h3.build_graph(mode="Ref2VA", ref_images=["A.png", "B.png"],
                               ref_videos=["walk.mp4"], ref_audios=["voice.wav"],
                               prompt="<Picture 2> <Picture 1> <Video 1> <Audio 1>")
        self.assertEqual(g["1"]["inputs"]["unet_name"], "local_ref2va.safetensors")
        self.assertEqual(g["2"]["inputs"]["type"], "minimax")
        self.assertEqual(g["7"]["class_type"], "MiniMaxH3ReferenceToVideo")
        self.assertEqual(g["13"]["class_type"], "KSamplerSelect")
        cond = g["7"]["inputs"]
        self.assertEqual((cond["width"], cond["height"]), (864, 480))
        def source(port):
            key, slot = cond[port]
            self.assertEqual(slot, 0)
            return g[key]
        self.assertEqual(source("ref_images.ref_image_0")["inputs"]["image"], "A.png")
        self.assertEqual(source("ref_images.ref_image_1")["inputs"]["image"], "B.png")
        frames = source("ref_videos.ref_video_0")
        self.assertEqual(frames["class_type"], "GetVideoComponents")
        self.assertEqual(g[frames["inputs"]["video"][0]]["inputs"]["file"], "walk.mp4")
        self.assertEqual(source("ref_audios.ref_audio_0")["inputs"]["audio"], "voice.wav")
        self.assertFalse(any("ref_video_audio" in key for key in cond))
        self.assertIn("audio_vae", cond)
        self.assertIn("vae", cond)
        self.assertNotIn("first_frame", cond)

    def test_ref_projected_encoder_w6a8_uses_no_turbo(self):
        with patch.dict(os.environ, {"TV_ANIME_REF_DIT": weights.NAME, "TV_ANIME_REF_ENCODER": "clipproj4b"}):
            g = h3.build_graph(mode="Ref2VA", ref_images=["a.png"], prompt="<Picture 1>")
            self.assertEqual(g["1"]["inputs"]["unet_name"], weights.NAME)
            self.assertEqual(g["2"]["class_type"], "ClipProjLoader")
            self.assertEqual(g["2"]["inputs"]["mode"], "streaming")
            self.assertNotIn("8", g)
            self.assertEqual(g["7"]["inputs"]["clip"], ["2", 0])
            self.assertIn("ref_images.ref_image_0", g["7"]["inputs"])
            self.assertEqual(h3._extensions(h3.profile("Ref2VA")), ("ComfyUI-ClipProj",))

    def test_official_ref_digest_cannot_be_overridden(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "models/diffusion_models"
            root.mkdir(parents=True)
            p = root / weights.NAME
            p.write_bytes(b"pretend FL2VA")
            actual = weights._hash(p)
            state = dict(mode="Ref2VA", comfy=tmp, models=dict(ref_dit=p.name))
            with patch.dict(os.environ, {"TV_ANIME_REF_SHA256": actual}):
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    h3._ref_identity(state)

    def test_ref_inputs_reject_incompatible_modes_and_dangling_labels(self):
        base = dict(mode="Ref2VA", prompt="<Picture 1>", ref_images=["a.png"])
        for bad in ({"mode": "FL2VA", "first": "b.png"}, {"first": "oops.png"},
                    {"last": "oops.png"}, {"ref_images": []}, {"ref_images": "a.png"},
                    {"ref_images": ["../outside.png"]}, {"prompt": "<Picture 2>"},
                    {"prompt": "<Picture 1> <Audio 1>"}, {"ref_images": ["a.png"]*10},
                    {"ref_images": ["a.png"]*9, "ref_videos": ["b.mp4"]*3, "ref_audios": ["x.wav"]},
                    {"ref_videos": ["b.mp4"]*4}, {"ref_audios": ["x.wav"]*4}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h3.build_graph(**(base | bad))
        for invalid in ("../ref2va.safetensors", h3.MODELS["dit"][1], "ref2va.safetensors.part"):
            with patch.dict(os.environ, {"TV_ANIME_REF_DIT": invalid}), self.assertRaises(ValueError):
                h3.build_graph(**base)

    def test_missing_ref_dit_cannot_start_or_silently_substitute(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "TV_ANIME_COMFY_DIR": tmp, "TV_ANIME_REF_DIT": h3.REF_DIT
        }), patch.object(h3, "_launch") as launch:
            state = h3.doctor(mode="Ref2VA")
            self.assertFalse(state["ok"])
            self.assertTrue(any(error.startswith("ref_dit:") for error in state["errors"]))
            with self.assertRaisesRegex(RuntimeError, "ref_dit"):
                h3.validate_local(mode="Ref2VA")
            with self.assertRaisesRegex(RuntimeError, "ref_dit"):
                h3.render(mode="Ref2VA", ref_images=["a.png"], prompt="<Picture 1>",
                          output=Path(tmp) / "v.mp4")
            launch.assert_not_called()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs local FFmpeg")
    def test_reference_video_and_sound_durations(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            h3._check_job(work, h3.profile("Ref2VA"))
            video, audio = work / "clip.mp4", work / "sound.wav"
            result = h3.check_media([video], [audio], 124)
            self.assertEqual(result["video_1"]["used_frames"], 39)
            self.assertFalse(result["video_1"]["soundtrack"])
            self.assertAlmostEqual(result["audio_1"]["seconds"], 2)
            with self.assertRaisesRegex(ValueError, "missing video stream"):
                h3.check_media([audio], [], 124)
            with patch.object(h3.subprocess, "check_output", return_value=b'{"streams":[{"duration":"8"}]}'):
                with self.assertRaisesRegex(ValueError, "total"):
                    h3.check_media([], [audio, audio], 124)
    def test_reserve_is_scoped_and_bounded(self):
        with patch.dict(os.environ, {"TV_ANIME_RESERVE_GIB": "6.5"}):
            self.assertEqual(h3.reserve_gib(), 6.5)
        with patch.dict(os.environ, {"TV_ANIME_RESERVE_GIB": "nan"}):
            with self.assertRaises(ValueError):
                h3.reserve_gib()

    def test_native_first_last_and_audio(self):
        for last, sampler in product((None, "收势.png"), (None, "turbo")):
            graph = h3.build_graph(first="起.png", last=last, prompt="turn", frames=120, seed=0, sampler=sampler)
            nodes = {}
            def walk(link):
                key, slot = link
                row = graph[key]
                nodes.setdefault(row["class_type"], []).append((row["inputs"], slot))
                for inp in row["inputs"].values():
                    if isinstance(inp, list):
                        walk(inp)

            walk(["18", 0])
            self.assertNotIn("MiniMaxH3ReferenceToVideo", nodes)
            self.assertIn("MiniMaxH3TurboSampler" if sampler == "turbo" else "KSamplerSelect", nodes)
            self.assertEqual(nodes["RandomNoise"][0][0]["noise_seed"], 0)
            video = nodes["CreateVideo"][0][0]
            self.assertEqual(video["fps"], 24)
            self.assertEqual(graph[video["audio"][0]]["class_type"], "VAEDecodeAudio")
            self.assertEqual(graph[video["images"][0]]["class_type"], "VAEDecode")
            self.assertEqual(nodes["VAEDecodeAudio"][0][0]["samples"],
                             nodes["VAEDecode"][0][0]["samples"])
            cond = nodes["MiniMaxH3ImageToVideo"][0][0]
            self.assertEqual(cond["length"], 124)
            self.assertEqual(graph[cond["first_frame"][0]]["inputs"]["image"], "起.png")
            self.assertEqual("last_frame" in cond, last is not None)
            if last:
                self.assertEqual(graph[cond["last_frame"][0]]["inputs"]["image"], last)
            self.assertEqual({slot for _, slot in nodes["MiniMaxH3ImageToVideo"]}, {0, 1})
            self.assertEqual(nodes["ClipProjLoader"][0][0]["mode"], "streaming")
            self.assertIn("fl2va", nodes["UNETLoader"][0][0]["unet_name"])

    def test_frame_grid_and_bad_jobs(self):
        for length in range(5, 363):
            n = h3.aligned_frames(length)
            self.assertEqual(n % 17, 5)
            self.assertIn(n, range(length, length + 17))
        for bad in (dict(first="../escape.png"), dict(last=""), dict(height=540),
                    dict(seed=True), dict(seed=2**64), dict(width=-32),
                    dict(frames=0), dict(frames=363), dict(prompt=" ")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h3.build_graph(**(dict(first="a.png", prompt="look") | bad))

    def test_model_metadata_and_payload_extent(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model.safetensors"
            q = {"format": "asym_w4a8_int8", "convrot": True}
            def write(data=bytes(32800)):
                meta = json.dumps({"layers": {"blocks.0.attn.qkv_proj": q}})
                header = json.dumps({"__metadata__": {"_quantization_metadata": meta},
                                     "adaln_t_table": {"data_offsets": [0, 32800],
                                                       "shape": [1025, 8], "dtype": "F32"}}).encode()
                path.write_bytes(len(header).to_bytes(8, "little") + header + data)

            write()
            h3._check_header(path, "dit")
            with self.assertRaises(ValueError):
                h3._check_header(path, "audio")
            write(b"a")
            with self.assertRaises(ValueError):
                h3._check_header(path, "dit")
            q["convrot"] = False
            write()
            with self.assertRaises(ValueError):
                h3._check_header(path, "dit")

    def test_missing_backend_fails_closed(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"TV_ANIME_COMFY_DIR": d}):
            self.assertFalse(h3.doctor()["ok"])
            with self.assertRaises(RuntimeError):
                h3.validate_local()

    def test_copy_input_into_private_worker_dir_and_keep_previous_take(self):
        def fake(state, work, job, check):
            self.assertFalse(check)
            self.assertEqual((job["width"], job["height"], job["sampler"], job["steps"]),
                             (1344, 768, "standard", 20))
            self.assertEqual((work / job["first"]).read_bytes(), b"approved")
            (work / "take_00001_.mp4").write_bytes(b"rendered")

        with tempfile.TemporaryDirectory() as d, patch.object(h3, "_launch", side_effect=fake) as launch, \
                patch.object(h3, "doctor", return_value={"ok": True}):
            first = Path(d) / "approved.png"
            out = Path(d) / "v1.mp4"
            first.write_bytes(b"approved")
            receipt = h3.render(first=first, output=out, prompt="look", frames=72)
            self.assertEqual(receipt["frames"], 73)
            self.assertEqual(out.read_bytes(), b"rendered")
            with self.assertRaises(ValueError):
                h3.render(first=first, output=out, prompt="look")
            self.assertEqual(launch.call_count, 1)

    @unittest.skipUnless(os.getenv("TV_ANIME_TEST_COMFY") == "1", "optional ComfyUI integration")
    def test_installed_comfy_validates_without_sampling(self):
        standard = h3.validate_local()
        self.assertTrue(standard["ok"])
        self.assertEqual(standard["default_canvas"], [1344, 768])
        self.assertTrue(h3.validate_local(sampler="turbo", steps=6)["ok"])
        self.assertTrue(h3.validate_local(steps=8)["ok"])
        result = h3.validate_ref_nodes()
        self.assertTrue(result["input_nodes_ok"])
        self.assertFalse(result["ok"])
        if h3.doctor(mode="Ref2VA")["ok"]:
            self.assertTrue(h3.validate_local(mode="Ref2VA")["ok"])


class WeightDownloadTest(unittest.TestCase):
    def test_partial_retry_checksum_and_no_clobber(self):
        payload = b"head" + bytes(range(85))
        digest = hashlib.sha256(payload).hexdigest()
        def fetch(offset):
            return payload[offset:offset + weights.BLOCK]
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), \
                patch.multiple(weights, SIZE=len(payload), BLOCK=4, WORKERS=2,
                               SHA256=digest, _fetch=fetch):
            folder = Path(tmp)
            part = folder / (weights.NAME + ".part")
            part.write_bytes(payload[:7])
            with self.assertRaises(FileExistsError):
                weights.install(folder)
            target = weights.install(folder, resume=True)
            self.assertEqual(target.read_bytes(), payload)
            self.assertFalse(part.exists())
            with self.assertRaises(FileExistsError):
                weights.install(folder)
            self.assertEqual(target.read_bytes(), payload)
            bad = folder / "broken"
            bad.mkdir()
            with patch.object(weights, "SHA256", "0"*64), self.assertRaises(ValueError):
                weights.install(bad)
            self.assertFalse((bad / weights.NAME).exists())
            self.assertTrue((bad / part.name).exists())


if __name__ == "__main__":
    unittest.main()
