"""H3 graph contract. Set TV_ANIME_TEST_COMFY=1 to import the real nodes."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime_h3 as h3


class H3Test(unittest.TestCase):
    def test_reserve_is_scoped_and_bounded(self):
        with patch.dict(os.environ, {"TV_ANIME_RESERVE_GIB": "6.5"}):
            self.assertEqual(h3.reserve_gib(), 6.5)
        with patch.dict(os.environ, {"TV_ANIME_RESERVE_GIB": "nan"}):
            with self.assertRaises(ValueError):
                h3.reserve_gib()

    def test_native_first_last_and_audio(self):
        for last in (None, "收势.png"):
            graph = h3.build_graph(first="起.png", last=last, prompt="turn", frames=120, seed=0)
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
            self.assertIn("MiniMaxH3TurboSampler", nodes)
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
        self.assertTrue(h3.validate_local()["ok"])


if __name__ == "__main__":
    unittest.main()
