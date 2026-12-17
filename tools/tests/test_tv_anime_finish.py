"""Exercise finishing on a real two-shot cut. No GPU or external model files."""
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime as tv, tv_anime_finish as finish, tv_anime_ink as ink
from tools.tests import test_tv_anime as fixture


def draw_fixture(guide, dest, model, prompt, width, height, seed, **condition):
    # Distinct quadrants make a wrong cel order or off-by-one exposure visible.
    with Image.open(guide) as image:
        r, _, b = image.convert("RGB").getpixel((0, 0))
    sheet = Image.new("RGB", (width, height), "lime")
    if r > b:
        for i, color in enumerate(("lime", "yellow", "cyan", "white")):
            x, y = i % 2 * (width // 2), i // 2 * (height // 2)
            sheet.paste(color, (x, y, x + width // 2, y + height // 2))
    with dest.open("xb") as out:
        sheet.save(out, format="PNG")
    hashes = {key+"_sha256": tv.digest(condition[key]) for key in ("control", "mask") if key in condition}
    return dict(output=dest.name, model=model, steps=ink.STEPS[model], seed=seed,
                width=width, height=height, seconds=0.1,
                graph=ink.graph(model, prompt, width, height, seed, **condition),
                input_sha256=tv.digest(guide), sha256=tv.digest(dest), **hashes)


def group(start, *states):
    cells = [dict(frame=start + i*4, span=[start + i*4, start + i*4 + 4], eyes=eyes)
             for i, eyes in enumerate(states)]
    return dict(crop=[32, 32, 32, 16], track=0, prompt="Repair only the lashes.",
                size=[512, 512], cells=cells)


def approve(folder, frames):
    fixture.approve(folder)
    path = folder / "review.json"
    data = tv.READ(path)
    data["evidence"] = [dict(frame=n, seen="colored patch", heard="440 Hz tone") for n in frames]
    tv.WRITE(path, data)
    return data


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class FinishTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reuse FilmTest's setup and helpers, without inheriting or rediscovering its test methods.
        film = fixture.FilmTest()
        cls.addClassCleanup(film.doCleanups)
        film.setUp()
        film.choose_both()
        tv.cut(film.root, film.board)
        cls.original, cls.board_template = film.root, film.board

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = shutil.copytree(self.original, Path(temp.name) / "试片 1")
        self.board = deepcopy(self.board_template)
        self.source = self.root / "exports/v001/film.mp4"
        self.plan = dict(source="v001", base="source", holds=[42, 43, 142],
                         groups=[group(40, "open", "half", "closed", "keep"), group(140, "closed")])
        self.plan_path = self.root / "drafts/finish.json"
        self.plan_path.parent.mkdir(exist_ok=True)
        tv.WRITE(self.plan_path, self.plan)
        self.generate = self.enterContext(patch.object(ink, "generate", side_effect=draw_fixture))

    def test_plan_rejects_invalid_intervals_holds_geometry_and_instructions(self):
        def normalize(plan):
            return finish.normalize(self.root, self.board, plan)

        self.assertEqual(normalize(self.plan)["mode"], "final")
        g = self.plan["groups"][0]
        cases = [dict(mode="skip"), dict(base="other"), dict(source="../v001"), dict(groups=[]),
                 dict(reference="topaz"), dict(unknown=1)]
        for holds in ([0], [120], [240], [True], [40], [44], [56]):
            cases.append(dict(holds=holds))
        for changes in (dict(crop=[32, 32, 33, 16]), dict(crop=[32, 32, 80, 16]),
                        dict(crop=[0, 32, 0, 0]), dict(size=[511, 512]), dict(prompt=" "),
                        dict(mask=[8, 8, 9, 4]), dict(mask=[8, 8, 4, 0]), dict(seed=-1),
                        dict(track=-1), dict(cells=g["cells"][:2]), dict(cells=[])):
            cases.append(dict(groups=[g | changes]))
        cases.extend(dict(groups=[candidate]) for candidate in
                     (group(118, "open"), group(112, "open", "half", "closed", "keep"), group(238, "keep")))
        for change in (dict(frame=48), dict(frame=True), dict(eyes="smile"),
                       dict(span=[45, 48], frame=45), dict(span=[43, 48]), dict(span=[44, 44])):
            bad = deepcopy(g)
            bad["cells"][1].update(change)
            cases.append(dict(groups=[bad]))
        for change in cases:
            with self.subTest(change=change), self.assertRaises(ValueError):
                normalize(self.plan | change)
        self.generate.assert_not_called()

    def test_trimmed_exposure_table_and_grid_prompt(self):
        # S02 has four discarded handle frames. Local frames 7..9 become film frames 123..125.
        self.board["shots"][1]["correction"] = dict(parent="v001", reason="hold blink",
                                                    windows=[dict(range=[7, 10], cells=[[7, 3]])])
        spec = finish.normalize(self.root, self.board, dict(source="v001", groups=self.plan["groups"]))
        self.assertEqual(spec["canvas"], [192, 128])
        self.assertEqual((spec["base"], spec["reference"]), ("anime", "topaz"))
        self.assertEqual((spec["cuts"], spec["holds"]), ([120], [124, 125]))
        with self.assertRaises(ValueError):
            finish.normalize(self.root, self.board, self.plan | dict(groups=[group(124, "open")]))
        grid, single = map(finish.prompt, spec["groups"])
        self.assertIn("Repair only the lashes.", grid)
        self.assertIn("Upper left. Eyes open", grid)
        self.assertIn("Upper right. Half-open", grid)
        self.assertIn("Lower left. Eyes fully shut", grid)
        self.assertIn("Lower right. Preserve", grid)
        self.assertIn("Frame. Eyes fully shut", single)
        self.assertNotIn("Eyes open", single)
        self.assertNotIn("Upper left", single)

    def add_matte(self):
        # The active half alternates across columns. Any sheet reordering or
        # accidental use of one matte for every drawing should change the probe.
        mask = Image.new("L", (64, 64), 0)
        mask.paste(255, (0, 0, 16, 64))
        mask.paste(255, (48, 0, 64, 64))
        filename = "inputs/保护区.png"
        mask.save(self.root / filename)
        return filename

    def test_new_snapshot_enables_guard_without_changing_legacy_plans(self):
        def rows():
            return finish.normalize(self.root, self.board, self.plan)["groups"]

        original = rows()
        path = self.root / "workflow.snapshot.json"
        tv.WRITE(path, dict(version=3, finish_geometry=True))
        self.assertEqual(rows(), [dict(g, guard=True) for g in original])
        tv.WRITE(path, dict(version=3))
        self.assertEqual(rows(), original)

    def test_geometry_honors_intentional_holds_before_comparing_exposures(self):
        import numpy as np
        from tools.tests.test_tv_anime_geometry import frame
        a = frame()
        b = np.roll(a, 9, axis=1)
        group = dict(crop=[256, 256, 0, 0], guard=True, cells=[dict(frame=0, span=[0, 2])])
        spec = dict(groups=[group], canvas=[256, 256], frames=3, holds=[1], cuts=[])
        for film, accepted in (([a, a, b], True), ([a, b, b], False)):
            with patch.object(finish.patch, "_luma", side_effect=[iter([a, b, b]), iter(film)]):
                self.assertEqual(finish.audit_geometry(None, None, spec, [[[0, 0], [0, 0]]])["ok"], accepted)

    def test_control_and_protection_options(self):
        matte = self.add_matte()
        g = self.plan["groups"][0]

        def normalize(mode="final", **options):
            plan = self.plan | dict(mode=mode, groups=[g | options])
            return finish.normalize(self.root, self.board, plan)["groups"][0]

        for control in ("lineart", "canny"):
            row = normalize(control=control, matte=matte, inpaint=False)
            self.assertTrue(row["guard"])
            self.assertEqual(row["matte_sha256"], tv.digest(self.root / matte))
            self.assertEqual(finish.condition(row, self.root),
                             dict(control=self.root / "control.png", strength=.85))
        self.assertTrue(normalize(matte=matte)["guard"])
        self.assertTrue(normalize(guard=True)["guard"])
        shifts = [[4, 3], [1, 2], [6, 1], [10, 7]]
        row = normalize(matte=matte, shifts=shifts)
        self.assertEqual(finish.position(row, [[-2, 1]]*16),
                         [[2, 4]]*4 + [[-1, 3]]*4 + [[4, 2]]*4 + [[8, 8]]*4)
        cases = [dict(control="depth"), dict(control="canny", mode="preview"),
                 dict(control="lineart", guard=False), dict(matte=matte, guard=False),
                 dict(guard=1), dict(strength=.8), dict(inpaint=True, matte=matte),
                 dict(inpaint=True, control="canny"), dict(inpaint=1, control="canny", matte=matte),
                 dict(control="canny", replacement=matte, artist="fixture", reason="test")]
        cases.extend(dict(control="lineart", strength=x) for x in (True, "1", 0, -1, 11, float("nan")))
        cases.append(dict(shifts=shifts))
        cases.extend(dict(matte=matte, shifts=x) for x in (shifts[:2], [[False, 2]]*4, [[32, 0]]*4))
        for options in cases:
            with self.subTest(options=options), self.assertRaises(ValueError):
                normalize(**options)
        for mode, size, value in [("L", 64, 0), ("L", 64, 255), ("L", 32, 0), ("RGB", 64, 0)]:
            mask = Image.new(mode, (size, size), value)
            if size != 64 or mode != "L":
                mask.paste("white", (0, 0, 8, 8))
            mask.save(self.root / matte)
            with self.subTest(mode=mode, size=size, value=value), self.assertRaises(ValueError):
                normalize(matte=matte)
        self.generate.assert_not_called()

    def test_guarded_composite_checks_every_frame_and_protects_black_pixels(self):
        matte = self.add_matte()
        self.plan["groups"][0].update(control="canny", strength=.65, matte=matte, inpaint=True)
        tv.WRITE(self.plan_path, self.plan)
        work = finish.prepare(self.root, self.board)
        folder = work / "g001"
        mask, control = folder / "mask.png", folder / "control.png"
        self.assertEqual(tv.digest(mask), tv.digest(self.root / matte))
        with Image.open(control) as image:
            self.assertEqual(image.size, (64, 64))
        for asset in (mask, control):
            original = asset.read_bytes()
            asset.write_bytes(original + b"changed")
            with self.subTest(asset=asset.name), self.assertRaises(ValueError):
                finish.draw(self.root, self.board, work.name)
            asset.write_bytes(original)
        self.generate.assert_not_called()

        # The test plate is solid red/blue, so only mock the positive geometry
        # verdict. Still decode both real films and consume the full pair stream.
        def accepted(pairs):
            frames = list(pairs)
            self.assertEqual(len(frames), 18)  # frames 39 through 56, both joins
            self.assertTrue(all(a.shape == b.shape == (32, 32) for a, b in frames))
            return dict(ok=True, cells=[dict(index=i, ok=True) for i in range(len(frames))])

        with patch.object(finish.geometry(), "compare", return_value=dict(ok=True)) as sheet:
            finish.draw(self.root, self.board, work.name)
            sheet.assert_called_once_with(folder / "guide.png", folder / "ink.png", 2)
        self.assertEqual(self.generate.call_args_list[0].kwargs, dict(control=control, strength=.65, mask=mask))
        self.assertEqual(self.generate.call_args_list[1].kwargs, {})
        receipt = tv.READ(folder / "draw.json")["result"]
        self.assertEqual(receipt["control_sha256"], tv.digest(control))
        self.assertEqual(receipt["mask_sha256"], tv.digest(mask))
        with patch.object(finish.geometry(), "compare_sequence", side_effect=accepted) as guard:
            out = finish.compose(self.root, self.board, work.name)
            guard.assert_called_once()
        self.assertEqual(out, self.root / "exports/v002")
        meta = tv.READ(out / "composite.json")
        self.assertEqual(meta["mattes"], [tv.digest(mask), None])
        report = out / "geometry.json"
        self.assertEqual(meta["geometry_sha256"], tv.digest(report))
        audit = tv.READ(report)["groups"][0]
        self.assertEqual((audit["first"], audit["end"]), (39, 57))

        def pixels(path):
            # The synthetic source has no matrix tag. Compare both decodes
            # through the same matrix so the test isolates the actual masking.
            return fixture.ffmpeg("-i", str(path), "-an", "-vf", "scale=iw:ih:in_color_matrix=bt709",
                                  "-pix_fmt", "rgb24", "-f", "rawvideo", "-")

        original, result = pixels(self.source), pixels(out / "film.mp4")
        for j, painted in enumerate([(0, 1, 0), (1, 1, 0), (0, 1, 1), (1, 1, 1)]):
            for n in range(40+j*4, 44+j*4):
                for side, x in enumerate((40, 56)):
                    p = ((n*64+32)*96+x)*3
                    with self.subTest(frame=n, x=x):
                        if side == j % 2:
                            self.assertEqual(tuple(v > 128 for v in result[p:p+3]), painted)
                        else:
                            # Permit only a small re-encoding error over the protected plate.
                            self.assertLess(max(abs(original[p+k]-result[p+k]) for k in range(3)), 10)
        approve(out, [45, 140])
        saved = report.read_bytes()
        altered = tv.READ(report)
        altered["groups"][0]["first"] += 1  # keep the top-level approval intact
        tv.WRITE(report, altered)
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, out.name)
        self.assertFalse((out / "delivery.json").exists())
        report.write_bytes(saved)
        self.assertEqual(tv.verify(self.root, self.board, out.name)["media"]["canvas"], [96, 64])

    def test_no_geometry_evidence_keeps_candidate_out_of_exports(self):
        # Exercise the real CPU guard on a flat plate with no usable contours.
        tv.WRITE(self.plan_path, self.plan | dict(groups=[group(40, "closed") | dict(guard=True)]))
        work = finish.prepare(self.root, self.board)
        finish.draw(self.root, self.board, work.name)
        self.assertFalse(tv.READ(work / "g001/draw.json")["result"]["geometry"]["ok"])
        with self.assertRaisesRegex(ValueError, "轮廓检查未通过"):
            finish.compose(self.root, self.board, work.name)
        self.assertEqual([p.name for p in (self.root / "exports").iterdir()], ["v001"])
        candidate = work / "checks/v001"
        self.assertTrue((candidate / "film.mp4").is_file())
        rejected = tv.READ(candidate / "geometry.json")
        self.assertFalse(rejected["ok"])
        self.assertEqual(len(rejected["groups"][0]["cells"]), 6)

    def test_actual_cut_draw_compose_and_review(self):
        source_hash = tv.digest(self.source)
        work = finish.prepare(self.root, self.board)
        self.assertTrue((work / "prepared.json").is_file())
        for i, channel in ((1, 0), (2, 2)):
            with Image.open(work / f"g{i:03}/guide.png") as guide:
                self.assertGreater(guide.convert("RGB").getpixel((5, 5))[channel], 210)
        with self.assertRaises(ValueError):
            finish.draw(self.root, self.board, "v001", group=0)
        finish.draw(self.root, self.board, "v001", group=1)
        self.generate.assert_called_once()
        with self.assertRaises(ValueError):
            finish.compose(self.root, self.board, "v001")
        finish.draw(self.root, self.board, "v001")  # resume the missing group only
        self.assertEqual(self.generate.call_count, 2)
        for index in ("g001", "g002"):
            result = tv.READ(work / index / "draw.json")["result"]
            self.assertEqual((result["model"], result["steps"]), ("qwen", 25))
            self.assertEqual(result["sha256"], tv.digest(work / index / "ink.png"))
        out = finish.compose(self.root, self.board, "v001")
        self.assertEqual(out, self.root / "exports/v002")
        rows = tv.READ(out / "composite.json")["comparisons"]
        self.assertEqual([r["frames"] for r in rows], [[39, 40, 44, 48, 52, 55, 56], [139, 140, 143, 144]])
        for row in rows:
            self.assertEqual(tv.digest(out / row["file"]), row["sha256"])
            with Image.open(out / row["file"]) as image:
                self.assertEqual(image.size, (32 * len(row["frames"]), 64))
        movie = out / "film.mp4"
        self.assertEqual(tv.digest(self.source), source_hash)
        self.assertEqual(tv.probe(movie, [96, 64], 240)["audio_hz"], 48000)

        def audio(path):
            return fixture.ffmpeg("-i", str(path), "-map", "0:a", "-c:a", "copy", "-f", "adts", "-")

        self.assertEqual(audio(self.source), audio(movie))
        rgb = fixture.ffmpeg("-i", str(movie), "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")

        def color(n, x=48, y=32):
            offset = ((n * 64 + y) * 96 + x) * 3
            return tuple(v > 128 for v in rgb[offset:offset + 3])

        expected = {39: (1, 0, 0), 40: (0, 1, 0), 43: (0, 1, 0), 44: (1, 1, 0),
                    48: (0, 1, 1), 52: (1, 1, 1), 55: (1, 1, 1), 56: (1, 0, 0),
                    119: (1, 0, 0), 120: (0, 0, 1), 140: (0, 1, 0), 143: (0, 1, 0), 144: (0, 0, 1)}
        for frame, value in expected.items():
            with self.subTest(frame=frame):
                self.assertEqual(color(frame), value)
        self.assertEqual(color(40, 4, 4), (1, 0, 0))
        path = out / "review.json"
        review = tv.READ(path)
        checks = {"eyelids", "skin", "registration", "holds"}
        self.assertTrue(checks.issubset(review["checks"]))
        self.assertFalse(review["watched"])
        for frames in ([45], [140], [45, 144]):
            approve(out, frames)
            with self.subTest(frames=frames), self.assertRaises(ValueError):
                tv.verify(self.root, self.board, out.name)
        valid = approve(out, [45, 140])
        for name in checks:
            tv.WRITE(path, valid | dict(checks=valid["checks"] | {name: ""}))
            with self.subTest(check=name), self.assertRaises(ValueError):
                tv.verify(self.root, self.board, out.name)
        self.assertFalse((out / "delivery.json").exists())
        tv.WRITE(path, valid)
        receipt = tv.verify(self.root, self.board, out.name)
        self.assertEqual(tv.verify(self.root, self.board, out.name), receipt)
        # A finished version cannot masquerade as the basis for another upscale.
        tv.WRITE(self.plan_path, self.plan | dict(source=out.name))
        with self.assertRaises(ValueError):
            finish.prepare(self.root, self.board)
        tv.WRITE(self.plan_path, self.plan | dict(holds=[]))
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, out.name)
        self.assertEqual(tv.READ(out / "delivery.json"), receipt)

    def test_preview_cannot_be_approved(self):
        tv.WRITE(self.plan_path, self.plan | dict(mode="preview"))
        work = finish.prepare(self.root, self.board)
        finish.draw(self.root, self.board, "v001")
        result = tv.READ(work / "g001/draw.json")["result"]
        self.assertEqual((result["model"], result["steps"]), ("klein", 4))
        out = finish.compose(self.root, self.board, "v001")
        approve(out, [45, 140])
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, out.name)
        self.assertFalse((out / "delivery.json").exists())

    def test_upscale_only_preserves_the_plate_without_calling_ink(self):
        plan = dict(source="v001")
        tv.WRITE(self.plan_path, plan)

        def upscale(source, dest, kind):
            self.assertEqual(kind, "anime")
            fixture.ffmpeg("-i", str(source), "-vf", "scale=192:128", "-c:v", "libx264",
                           "-c:a", "copy", str(dest))

        with patch.object(finish.enhance, "enhance", side_effect=upscale):
            work = finish.prepare(self.root, self.board)
        self.assertEqual(tv.READ(work / "finish.json"), plan)
        out = finish.compose(self.root, self.board, work.name)
        self.generate.assert_not_called()
        self.assertEqual(tv.digest(out / "film.mp4"), tv.digest(work / "base.mp4"))
        self.assertFalse((work / "reference.mp4").exists())
        approve(out, [45])
        self.assertEqual(tv.verify(self.root, self.board, out.name)["media"]["canvas"], [192, 128])

    def test_default_double_size_uses_separate_guide_and_keeps_source_audio(self):
        def enlarge(source, dest, kind):
            self.assertEqual(source, self.source)  # no serial re-upscaling
            # Mark the reference green, so substitution of one plate for the other is detectable.
            vf = "scale=192:128:flags=neighbor"
            if kind == "topaz":
                vf += ",drawbox=color=lime:t=fill"
            fixture.ffmpeg("-i", str(source), "-vf", vf, "-c:v", "libx264", "-c:a", "copy", str(dest))
            return dict(kind=kind, scale=2, width=192, height=128)

        tv.WRITE(self.plan_path, dict(source="v001", groups=[group(40, "closed")]))
        with patch.object(finish.enhance, "enhance", side_effect=enlarge) as enhance:
            work = finish.prepare(self.root, self.board)
            self.assertEqual([c.args[2] for c in enhance.call_args_list], ["anime", "topaz"])
        with Image.open(work / "g001/guide.png") as guide:
            self.assertGreater(guide.getpixel((10, 10))[1], 210)
        finish.draw(self.root, self.board, work.name)
        out = finish.compose(self.root, self.board, work.name)
        approve(out, [40])
        receipt = tv.verify(self.root, self.board, out.name)
        self.assertEqual(receipt["media"]["canvas"], [192, 128])
        film = out / "film.mp4"
        self.assertEqual(finish.audio_hash(self.source), finish.audio_hash(film))
        first = fixture.ffmpeg("-i", str(film), "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        self.assertGreater(first[0], 210)  # red base, not the green guide

    def test_manual_replacement_requires_credit_final_mode_and_unchanged_input(self):
        file = self.root / "inputs/闭眼修正.png"
        Image.new("RGB", (512, 512), "white").save(file)
        g = dict(group(140, "closed"), artist="fixture artist", reason="remove extra eyelash",
                 replacement="inputs/闭眼修正.png")
        plan = self.plan | dict(groups=[g])
        for change in (dict(mode="preview"), dict(groups=[g | dict(artist="")]),
                       dict(groups=[g | dict(reason=" ")]), dict(groups=[g | dict(replacement="../a.png")])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                finish.normalize(self.root, self.board, plan | change)
        tv.WRITE(self.plan_path, plan)
        work = finish.prepare(self.root, self.board)
        finish.draw(self.root, self.board, "v001")
        self.generate.assert_not_called()
        result = tv.READ(work / "g001/draw.json")["result"]
        self.assertEqual(result["model"], "external")
        self.assertEqual(result["artist"], g["artist"])
        self.assertEqual(result["reason"], g["reason"])
        self.assertEqual(file.read_bytes(), (work / "g001/ink.png").read_bytes())
        out = finish.compose(self.root, self.board, "v001")
        approve(out, [140])
        Image.new("RGB", (512, 512), "gray").save(file)
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, out.name)
        self.assertFalse((out / "delivery.json").exists())

    def test_stale_reference_drawing_or_source_blocks_next_stage(self):
        work = finish.prepare(self.root, self.board)
        guide = work / "g001/guide.png"
        original = guide.read_bytes()
        guide.write_bytes(original + b"changed")
        with self.assertRaises(ValueError):
            finish.draw(self.root, self.board, "v001")
        self.generate.assert_not_called()
        guide.write_bytes(original)
        finish.draw(self.root, self.board, "v001")
        for file in (self.source, guide, work / "g001/ink.png"):
            original = file.read_bytes()
            file.write_bytes(original + b"changed")
            with self.subTest(file=file.name), self.assertRaises(ValueError):
                finish.compose(self.root, self.board, "v001")
            file.write_bytes(original)
        receipt = work / "g001/draw.json"
        data = tv.READ(receipt)
        data["result"]["graph"]["1"]["inputs"]["image"] = "other.png"
        tv.WRITE(receipt, data)
        with self.assertRaises(ValueError):
            finish.compose(self.root, self.board, "v001")
        self.assertFalse((self.root / "exports/v002/film.mp4").exists())


if __name__ == "__main__":
    unittest.main()
