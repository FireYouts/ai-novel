"""CPU-only geometry fixtures. No model weights or previous task folders required."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from tools import tv_anime_geometry as geometry


def frame(dx=0, face=48, building=25):
    im = Image.new("L", (256, 256), 190)
    draw = ImageDraw.Draw(im)
    draw.rectangle((194-building, 50, 194+building, 195), fill=116, outline=20, width=3)
    for y in (70, 104, 138):
        draw.rectangle((184, y, 204, y+19), fill=202, outline=40, width=2)
    draw.rectangle((4, 197, 249, 206), fill=118)
    draw.ellipse((80-face+dx, 38, 80+face+dx, 180), fill=234, outline=30, width=3)
    for x in (60, 100):
        draw.ellipse((x-6+dx, 95, x+6+dx, 108), fill=33)
    draw.arc((65+dx, 122, 95+dx, 146), 0, 180, fill=45, width=3)
    return np.asarray(im)


class GeometryTest(unittest.TestCase):
    def test_isolated_eye_can_move_inside_an_unchanged_face(self):
        a = frame()
        b, matte = a.copy(), np.zeros_like(a)
        region = np.s_[80:120, 40:79]
        matte[region] = 255
        b[region] = np.roll(a[region], 10, axis=1)
        self.assertTrue(geometry.detail(a, a, matte)["ok"])
        moved = geometry.detail(a, b, matte)
        self.assertFalse(moved["ok"])
        self.assertEqual(moved["matches"][0]["offset_px"], [10, 0])

    def test_independent_scaling_sharpness_and_original_motion(self):
        with tempfile.TemporaryDirectory() as tmp:
            ref, ink = [Path(tmp)/f"{name}.png" for name in ("guide", "ink")]
            cells = [frame(dx=i) for i in (-15, 12, -6, 18)]
            sheet = Image.fromarray(np.block([cells[:2], cells[2:]]))
            sheet.save(ref)
            sheet.resize((456, 416)).filter(ImageFilter.GaussianBlur(.7)).point(lambda x: .8*x+16).save(ink)
            report = geometry.compare(ref, ink)
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["cell_size"], [256, 256])
            self.assertEqual(report["candidate_cell_size"], [228, 208])
            self.assertEqual(len(report["transitions"]), 3)
            json.dumps(report, allow_nan=False)

    def test_shape_can_change_without_global_translation(self):
        for changed in (frame(face=57), frame(building=32), frame(building=18)):
            report = geometry.compare_arrays(frame(), changed)
            cell = report["cells"][0]
            self.assertFalse(report["ok"])
            self.assertEqual(cell["offset"], [0, 0])
            self.assertIn("local_deformation", cell["reasons"])

    def test_transition_measures_added_jitter_only(self):
        frames = [frame(dx=i) for i in (-14, 12, -8)]
        result = geometry.compare_sequence((x, x) for x in frames)
        self.assertTrue(result["ok"])
        shifted = geometry.compare_sequence((x, np.roll(x, n, axis=1)) for x, n in zip(frames, [3, -3, 3]))
        self.assertTrue(all(c["ok"] for c in shifted["cells"]))
        self.assertFalse(shifted["ok"])
        self.assertTrue(all(not step["ok"] for step in shifted["transitions"]))
        self.assertLess(shifted["transitions"][0]["offset_change"][0], -.02)

    def test_missing_evidence_cannot_pass(self):
        self.assertFalse(geometry.compare_sequence([])["ok"])
        blank = np.zeros_like(frame())
        for a, b in ((blank, blank), (frame(), blank), (blank, frame())):
            check = geometry.compare_arrays(a, b)
            self.assertFalse(check["ok"])
            json.dumps(check, allow_nan=False)
        blank[:, :128] = 255
        self.assertFalse(geometry.compare_arrays(blank, blank)["ok"])
        with self.assertRaises(ValueError):
            geometry.compare_arrays(frame(), frame()[:50])
        with self.assertRaises(ValueError):
            geometry.compare_arrays(frame().astype(float), frame())

    def test_control_polarity_and_no_edges_at_cell_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp)/"guide.png"
            blank = np.zeros_like(frame())
            Image.fromarray(np.block([[frame(), blank], [blank+255, blank+90]])).save(ref)
            for mode, background in (("canny", 0), ("lineart", 255)):
                dest = Path(tmp)/f"{mode}.png"
                geometry.control_map(ref, dest, mode)
                with Image.open(dest) as image:
                    self.assertEqual((image.mode, image.size), ("RGB", (512, 512)))
                    pixels = np.asarray(image)[:, :, 0]
                    self.assertTrue(np.all(pixels[256:, :] == background))
                    self.assertTrue(np.all(pixels[:, 256:] == background))
                    self.assertGreater(np.count_nonzero(pixels != background), 200)
                with self.assertRaises(FileExistsError):
                    geometry.control_map(ref, dest, mode)
            with self.assertRaises(ValueError):
                geometry.control_map(ref, Path(tmp)/"bad.png", "unknown")
