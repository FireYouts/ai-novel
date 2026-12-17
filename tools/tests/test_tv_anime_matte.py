"""CPU-only tests for per-cel alpha and placement checks."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from tools import tv_anime_matte as matte


def group(n=1, w=32, h=32):
    return {"crop": [w, h, 0, 0],
            "cells": [{"frame": i, "span": [i, i+2]} for i in range(120, 120+2*n, 2)]}


def plane(value=255):
    pixels = np.zeros((32, 32), np.uint8)
    pixels[12:20, 12:20] = value
    return pixels


class MatteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"mask.png"

    def save(self, pixels):
        Image.fromarray(pixels).save(self.path)
        return self.path

    def test_cells_preserve_gray_levels_and_order(self):
        levels = [[1, 127], [128, 255]]
        sheet = np.array(levels, np.uint8).repeat(12, 0).repeat(16, 1)
        cells = matte.cells(self.save(sheet), group(4, 16, 12))
        self.assertEqual(len(cells), 4)
        for cell, value in zip(cells, [1, 127, 128, 255]):
            self.assertEqual(cell.shape, (12, 16))
            self.assertEqual(cell.dtype, np.uint8)
            self.assertTrue((cell == value).all())
        np.testing.assert_array_equal(matte.cells(self.save(plane()), group())[0], plane())

    def test_requires_one_gray_png_at_native_size(self):
        self.path.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            matte.cells(self.path, group())
        for mode, size, fmt in [("RGB", 32, "PNG"), ("L", 31, "PNG"), ("L", 32, "BMP")]:
            Image.new(mode, (size, size)).save(self.path, format=fmt)
            with self.subTest(mode=mode, size=size, fmt=fmt), self.assertRaises(ValueError):
                matte.cells(self.path, group())
        Image.fromarray(plane()).save(self.path, save_all=True, append_images=[Image.fromarray(plane(80))])
        with self.assertRaises(ValueError):
            matte.cells(self.path, group())
        with self.assertRaises(ValueError):
            matte.cells(self.save(plane()), group(2))

    def test_requires_black_and_each_cel_active(self):
        for level in (0, 1, 255):
            with self.subTest(level=level), self.assertRaises(ValueError):
                matte.validate(self.save(np.full((32, 32), level, np.uint8)), group(), [32, 32])
        sheet = np.block([[plane(), plane()], [plane(), plane(0)]])
        with self.assertRaisesRegex(ValueError, "第 4 格"):
            matte.validate(self.save(sheet), group(4), [32, 32])

    def test_inpaint_threshold_applies_to_each_cel_only_for_regeneration(self):
        for level in (1, 127, 128):
            sheet = np.block([[plane(), plane()], [plane(level), plane()]])
            row = group(4)
            matte.validate(self.save(sheet), row, [32, 32])
            row["inpaint"] = True
            if level < 128:
                with self.assertRaisesRegex(ValueError, "第 3 格.*128"):
                    matte.validate(self.path, row, [32, 32])
            else:
                matte.validate(self.path, row, [32, 32])

    def test_only_visible_alpha_counts(self):
        row = dict(group(), mask=[4, 4, 4, 4])
        pixels = plane()
        with self.assertRaises(ValueError):
            matte.validate(self.save(pixels), row, [32, 32])
        pixels[4, 4] = 127
        matte.validate(self.save(pixels), row, [32, 32])
        with self.assertRaises(ValueError):
            matte.validate(self.path, dict(row, inpaint=True), [32, 32])
        edge = plane(0)
        edge[15, 0] = 1
        with self.assertRaises(ValueError):
            matte.validate(self.save(edge), group(), [32, 32])
        edge[15, 0] = 4
        matte.validate(self.save(edge), group(), [32, 32])

    def test_static_shifts_require_a_visible_pixel_on_canvas(self):
        self.save(plane())
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            row = dict(group(), shifts=[[dx*19, dy*19]])
            matte.validate(self.path, row, [32, 32])
            row["shifts"] = [[dx*20, dy*20]]
            with self.assertRaises(ValueError):
                matte.validate(self.path, row, [32, 32])
        sparse = plane(0)
        sparse[11, 19] = sparse[19, 11] = 255
        row = dict(group(), crop=[32, 32, 8, 8], shifts=[[14, 14]])
        with self.assertRaises(ValueError):
            matte.validate(self.save(sparse), row, [40, 40])

    def test_offsets_are_final_and_indexed_relative_to_first_frame(self):
        row = dict(group(4), shifts=[[12, 0]]*4)
        offsets = [[12, 0]]*8
        matte.validate(self.save(np.tile(plane(), (2, 2))), row, [32, 32], offsets)
        offsets[5] = [20, 0]
        with self.assertRaisesRegex(ValueError, "第 3 格 F125"):
            matte.validate(self.path, row, [32, 32], offsets)

    def test_positions_must_cover_all_exposures_in_integer_pixels(self):
        self.save(plane())
        for bad in ([], [[0, 0]], [[0, 0], [1]], [[0, 0], [True, 0]], [[0, 0], [0, 0.5]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                matte.validate(self.path, group(), [32, 32], bad)
        with self.assertRaises(ValueError):
            matte.validate(self.path, dict(group(), shifts=[]), [32, 32])
