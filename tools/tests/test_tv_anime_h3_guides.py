"""Ref2VA timeline anchors and reference-video accounting, without model inference."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime_h3 as h3


class RefGuideTests(unittest.TestCase):
    def test_guides_chain_after_all_reference_ports_and_video_splitters(self):
        labels = [f"<{kind} {i+1}>" for kind, count in (("Picture", 7), ("Video", 3), ("Audio", 2))
                  for i in range(count)]
        args = dict(mode="Ref2VA", prompt=" ".join(labels), frames=124,
                    ref_images=[f"{i}.png" for i in range(7)],
                    ref_videos=[f"{i}.mp4" for i in range(3)], ref_audios=["a.wav", "b.wav"])
        plain = h3.build_graph(**args)
        self.assertEqual(plain, h3.build_graph(**args, guides=[]))
        guides = [dict(frame=n, file=f"pose{n}.png") for n in (0, 60, 123)]
        graph = h3.build_graph(**args, guides=guides)
        self.assertEqual(len(graph), len(plain) + 2 * len(guides))
        for key, node in plain.items():
            if key != "10":
                self.assertEqual(graph[key], node)
        self.assertEqual(graph["14"]["inputs"]["latent_image"], ["7", 1])
        link = graph["10"]["inputs"]["conditioning"]
        for guide in reversed(guides):
            node = graph[link[0]]
            self.assertEqual(link[1], 0)
            self.assertEqual(node["class_type"], "MiniMaxH3AddGuide")
            inputs = node["inputs"]
            self.assertEqual(inputs["latent"], ["7", 1])
            self.assertEqual(inputs["vae"], ["3", 0])
            self.assertEqual(inputs["frame_idx"], guide["frame"])
            self.assertEqual(graph[inputs["image"][0]], dict(class_type="LoadImage",
                                                            inputs=dict(image=guide["file"])))
            link = inputs["positive"]
        self.assertEqual(link, ["7", 0])

    def test_no_duplicate_or_padding_anchors_and_no_implicit_numbered_references(self):
        args = dict(mode="Ref2VA", prompt="<Video 1>", ref_videos=["motion.mp4"], frames=120)
        for indices in ((False,), (-1,), (120,), (123,), (12, 12), (55, 3)):
            with self.subTest(indices=indices), self.assertRaises(ValueError):
                h3.build_graph(**args, guides=[dict(frame=n, file="a.png") for n in indices])
        for change in (dict(first="a.png"), dict(last="z.png"), dict(ref_videos=[]),
                       dict(prompt="<Picture 1> <Video 1>")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                h3.build_graph(**(args | change), guides=[dict(frame=0, file="a.png")])

    def test_worker_copies_anchor_separately_from_identically_named_reference(self):
        def worker(state, work, job, check):
            self.assertFalse(check)
            self.assertEqual((work / job["ref_images"][0]).read_bytes(), b"model")
            self.assertEqual((work / job["guides"][0]["file"]).read_bytes(), b"pose")
            (work / "take_1.mp4").write_bytes(b"mock")

        with tempfile.TemporaryDirectory() as tmp, patch.object(h3, "_launch", side_effect=worker), \
                patch.object(h3, "doctor", return_value={"ok": True}):
            root = Path(tmp)
            (root / "poses").mkdir()
            ref, guide = root / "a.png", root / "poses/a.png"
            ref.write_bytes(b"model")
            guide.write_bytes(b"pose")
            receipt = h3.render(mode="Ref2VA", prompt="<Picture 1>", ref_images=[ref],
                                guides=[dict(frame=0, file=guide)], output=root / "test.mp4")
            graph = receipt["graph"]
            files = {node["inputs"]["image"] for node in graph.values() if node["class_type"] == "LoadImage"}
            self.assertEqual(files, {"guide-0.png", "ref_images_1.png"})
            last = graph["10"]["inputs"]["conditioning"][0]
            self.assertEqual(graph[last]["inputs"]["frame_idx"], 0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_actual_video_reference_grid_and_tail_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            for source, expected in ((120, 107), (124, 124), (141, 124)):
                path = Path(tmp) / f"motion{source}.mp4"
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                                "color=s=64x64:r=24", "-frames:v", str(source), str(path)], check=True)
                row = h3.check_media([path], [], 124)["video_1"]
                self.assertEqual(row["source_frames"], source)
                self.assertEqual(row["used_frames"], expected)
                self.assertEqual(row["dropped_frames"], source - expected)
                self.assertEqual("warning" in row, source != expected)
                self.assertFalse(row["soundtrack"])


if __name__ == "__main__":
    unittest.main()
