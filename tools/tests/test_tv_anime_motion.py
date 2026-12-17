"""Check exposure provenance separately from actual decoded luma."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime as tv, tv_anime_motion as motion


class MotionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, obj):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        tv.WRITE(path, obj)

    def test_nonadjacent_reuse_and_ties(self):
        result = motion.holds([0, 0, 1, 0, 0], 10)
        self.assertEqual(result, dict(frames=5, repeats=2, repeat_ratio=.4,
                                      longest_hold=2, film_range=[10, 12]))
        self.assertEqual(motion.holds([0])["repeats"], 0)

    def test_external_take_uses_archived_media_frame_count(self):
        row = dict(id="S02", version="v003", use=[1, 4])
        folder = "results/S02/v003"
        self.write(f"{folder}/render.json", dict(mode="External", source="inputs/voice.mp4"))
        self.write(f"{folder}/media.json", dict(frames=4))
        self.assertEqual(motion.sources(self.root, row),
                         [("frame", folder, n) for n in (1, 2, 3)])
        with self.assertRaisesRegex(ValueError, "选段越界"):
            motion.sources(self.root, dict(row, use=[0, 5]))
        self.write(f"{folder}/render.json", dict(mode="External", frames=6))
        with self.assertRaisesRegex(ValueError, "导入帧数与实测不符"):
            motion.sources(self.root, row)

    def test_motion_repairs_have_subframe_identity(self):
        row = dict(id="S01", version="v003", use=[0, 5])
        self.write("results/S01/v003/render.json", dict(mode="motion_repair", frames=5,
                   parent="results/S01/v001", exposures=[0, 0, [0, 4, 1, 3], [0, 4, 2, 3], 4]))
        keys = motion.sources(self.root, row)
        self.assertEqual(motion.holds(keys)["repeats"], 1)
        self.assertEqual([k[0] for k in keys], ["frame", "frame", "bridge", "bridge", "frame"])

    def test_immutable_take_identity_and_trim(self):
        row = dict(id="S01", version="v002", use=[1, 4])
        name = "results/S01/v002/render.json"
        src = dict(mode="cel_correction", parent="results/S01/v001",
                   frames=5, exposures=[0, 0, 0, 1, 1])
        self.write(name, src)
        keys = motion.sources(self.root, row)
        self.assertEqual(motion.holds(keys)["repeats"], 1)
        self.write("results/S02/v002/render.json", dict(src, parent="results/S02/v001"))
        other = motion.sources(self.root, dict(row, id="S02"))
        self.assertNotEqual(keys[0], other[0])
        for bad in (dict(src, frames=4), dict(src, exposures=[0, -1, 1, 1, 1]),
                    dict(mode="cel_correction", frames=5)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.write(name, bad)
                motion.sources(self.root, row)
        with self.assertRaises(ValueError):
            motion.audit(self.root, "../v005")

    def test_cut_uses_the_archived_take_and_matching_png_hash(self):
        versions = ("v005", "v006")
        rows = [dict(id="S04", version="v004", use=[1, 4]), dict(id="S05", version="v003", use=[0, 3])]
        for row, image in zip(rows, ["inputs/end.png", "inputs/alias.png"]):
            base = f"results/{row['id']}/{row['version']}"
            cells = [0, 1, image, image] if row["id"] == "S04" else [image, image, 2, 3]
            self.write(base + "/render.json", dict(mode="cel_correction", frames=4,
                       parent=f"results/{row['id']}/v001", exposures=cells))
            self.write(base + "/input.json", dict(sha256={image: "a"*64}))
        self.write("exports/v005/edit.json", dict(frames=6, shots=rows))
        self.write("results/S05/v007/render.json", dict(frames=3))
        self.write("exports/v006/edit.json", dict(frames=6, shots=[rows[0], dict(rows[1], version="v007")]))
        old = {p: p.read_bytes() for p in self.root.rglob("*.json")}
        with patch.object(motion, "luma", return_value=[None, None]), \
                patch.object(tv, "project", return_value=self.root), \
                patch("sys.argv", ["tv_anime_motion.py", "local", *versions]):
            first, second = motion.main()["versions"]
        self.assertEqual(first["repeats"], 3)
        self.assertEqual(first["repeat_ratio"], .5)
        self.assertEqual(first["same_source_joins"], [dict(frame=3, left="S04", right="S05",
                                                          hold=4, film_range=[1, 5])])
        self.assertEqual(first["longest_hold"], 4)
        self.assertEqual(first["film_range"], [1, 5])
        self.assertEqual(second["same_source_joins"], [])
        self.assertEqual(second["repeats"], 1)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*.json")}, old)

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_actual_decode_drops_cuts_first_frame_and_noise(self):
        # RGB-free FFmpeg fixture. F0–1 differ by one luma level. F2 is a hard cut.
        film = self.root / "film.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i",
                        "color=black:s=96x54:r=24", "-vf",
                        "geq=lum='if(eq(N,1),17,if(eq(N,2),235,16))':cb=128:cr=128",
                        "-frames:v", "5", "-c:v", "libx264", "-qp", "0", str(film)], check=True)
        before = tv.digest(film)
        self.assertEqual(motion.luma(film, [2, 1, 2]), [[0.0]*3, None, [0.0]*3])
        self.assertGreater(motion.luma(film, [2, 3])[1][-1], 240)
        with self.assertRaises(ValueError):
            motion.luma(film, [6])
        self.assertEqual(tv.digest(film), before)
        self.assertEqual(list(self.root.iterdir()), [film])
