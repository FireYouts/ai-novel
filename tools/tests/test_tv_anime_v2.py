"""V2 shots, reference binding, dubbing and cel exposure with local synthetic AV only."""
from array import array
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from tools import tv_anime as tv, tv_anime_cels as cels
from tools.tests.test_tv_anime import approve, ffmpeg, render_fixture


class V2BoardTest(unittest.TestCase):
    def test_video_repairs_never_bridge_cuts_or_redraws(self):
        shot = tv.READ(tv.EXAMPLE_V2)["shots"][0]
        spec = dict(parent="v001", reason="one moving take", bridges=[[2, 4], [4, 7]])
        shot["correction"] = spec
        self.assertEqual(cels.timeline(shot)[:8],
                         [0, 1, 2, [2, 4, 1, 2], 4, [4, 7, 1, 3], [4, 7, 2, 3], 7])
        for invalid in ([[3, 4]], [[2, 8]], [[1, 4], [3, 5]], [[1.5, 5]], [[7, 4]], [[0, 500]]):
            with self.assertRaises(ValueError):
                cels.timeline(dict(shot, correction=dict(spec, bridges=invalid)))
        for key in ("inputs/painting.png", 7):
            with self.assertRaises(ValueError):
                cels.timeline(dict(shot, correction=dict(spec, windows=[dict(range=[2, 3], cells=[[key, 1]])])))

    def test_bridge_scales_and_scene_lock(self):
        board = tv.READ(tv.EXAMPLE_V2)
        shot = board["shots"][0]
        spec = dict(parent="v001", reason="reach", bridges=[[3, 5]], bridge_scale=0.5)
        shot["correction"] = spec
        for scale in (0, 2, True, None):
            with self.assertRaises(ValueError):
                cels.timeline(dict(shot, correction=dict(spec, bridge_scale=scale)))
        root = tv.tasks.ROOT / tv.SCENE / "test"
        with patch.object(tv.tasks, "edit_lock") as lock, patch.object(tv, "_produce") as make:
            tv.shoot(root, board, shot, correction=True)
            lock.assert_called_once_with(root.parent)
            make.assert_called_once_with(root, board, shot, correction=True)

    def test_master_checked_before_render(self):
        board = tv.READ(tv.EXAMPLE_V2)
        for master in (None, {}, dict(canvas=[1024, 576], source_rgb={"S01": [[0]]})):
            with self.assertRaises(ValueError):
                tv.check(dict(board, master=master))

    def test_sample_four_shots_without_overwriting(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tv.sample(root, v2=True)
            board = tv.READ(root / "drafts/board.json")
            self.assertEqual(board["schema"], "tv-cel/2")
            shots = tv.check(board)
            self.assertEqual(list(shots), ["S01", "S02", "S03", "S04"])
            self.assertEqual(shots["S03"]["last"], shots["S04"]["first"])
            self.assertEqual(board["dub"][0]["text"], "等一下！")
            for shot in shots.values():
                self.assertFalse(shot["keys_ok"])
                self.assertEqual(shot["lines"], [])
                self.assertNotIn("<d>", tv.prompt(shot))
                for name in [shot["first"], shot["last"],
                             *(r["file"] for r in shot["refs"].values() if "file" in r)]:
                    self.assertEqual(tv.digest(root / name), tv.digest(tv.EXAMPLE_V2.parent / Path(name).name))
            with self.assertRaises(ValueError):
                tv.sample(root, v2=True)

    def test_shot_ranges_and_dub_limits(self):
        board = tv.READ(tv.EXAMPLE_V2)
        for frames in ([-1, 4], [0, 219], [3, 3], [2, 3.5]):
            with self.subTest(frames=frames), self.assertRaises(ValueError):
                tv.check(dict(board, dub=[dict(board["dub"][0], frames=frames)]))
        shot = board["shots"][0]
        shot["engine"]["steps"] = 7
        with self.assertRaises(ValueError):
            tv.check(board)
        shot["engine"]["steps"] = 6
        with self.assertRaises(ValueError):
            tv.check(dict(board, schema="tv-cel/1"))

    def test_exposure_rejects_overlaps_holes_invalid_sources_and_no_op(self):
        board = tv.READ(tv.EXAMPLE_V2)
        shot = board["shots"][0]
        good = dict(range=[2, 5], cells=[[0, 3]])
        for windows in (
            [], [good, dict(range=[4, 6], cells=[[7, 2]])],
            [dict(range=[-1, 2], cells=[[0, 3]])],
            [dict(good, cells=[[1, 2]])], [dict(good, cells=[[1, 4]])],
            [dict(good, cells=[[1, 0]])], [dict(good, cells=[[shot["frames"], 3]])],
            [dict(good, cells=[["../escape.png", 3]])], [dict(good, cells=[["x.jpg", 3]])],
            [dict(good, cells=[[2, 1], [3, 1], [4, 1]])],
        ):
            with self.subTest(windows=windows), self.assertRaises(ValueError):
                shot["correction"] = dict(parent="v001", reason="test fixture", windows=windows)
                tv.check(board)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class V2ProductionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "动画 账本"
        (self.root / "inputs").mkdir(parents=True)
        self.board = tv.READ(tv.EXAMPLE_V2)
        self.board["canvas"] = [96, 64]
        files = set()
        for s in self.board["shots"]:
            s.update(keys_ok=True, key_review="synthetic data only")
            files.update((s["first"], s["last"]))
            files.update(r["file"] for r in s["refs"].values() if "file" in r)
        for i, name in enumerate(sorted(files)):
            Image.new("RGB", (96, 64), (i*15, 120, 70)).save(self.root / name)
        self.s = self.board["shots"][0]
        mock = patch.object(tv.h3, "render", side_effect=render_fixture)
        self.render = mock.start()
        self.addCleanup(mock.stop)

    def one_shot(self):
        self.board.update(shots=[self.s], edit_frames=self.s["use"][1]-self.s["use"][0])

    def shoot(self, shot, *, correction=False):
        return Path(tv.shoot(self.root, self.board, shot, correction=correction)["take"])

    def select(self, shot, folder):
        approve(folder)
        review = tv.READ(folder / "review.json")
        review["evidence"][0]["frame"] = shot["use"][0]
        tv.WRITE(folder / "review.json", review)
        selected = tv.selection(self.root, self.board, shot, folder.name)
        tv.WRITE(folder.parent / "selected.json", selected)

    def set_mix(self):
        # A short, audible marker at the declared dub cue. The rest of the mix is silent.
        start, end = self.board["dub"][0]["frames"]
        samples = self.board["edit_frames"] * 2000
        name = "inputs/配音.wav"
        ffmpeg("-f", "lavfi", "-i", f"sine=f=880:r=48000:d={(end-start)/24}",
               "-af", f"adelay={start*2000}S:all=1,apad=whole_len={samples}", str(self.root / name))
        self.board["mix"] = dict(mode="replace", file=name, source="synthetic 880 Hz")

    def test_intermediate_frames_bound_to_content_and_timing(self):
        from tools.tv_anime_director import render_fields

        self.one_shot()
        image = "inputs/转头.png"
        Image.new("RGB", (96, 64), "gold").save(self.root / image)
        self.s["guides"] = [dict(frame=17, file=image)]
        tv.check(self.board)
        original = tv.prepare(self.root, self.board, self.s)
        fields = render_fields(original)
        self.assertEqual(fields["guides"], [[17, tv.digest(self.root / image)]])
        shot = self.shoot(self.s)
        self.assertEqual(self.render.call_args.kwargs["guides"], [dict(frame=17, file=self.root / image)])
        self.select(self.s, shot)
        self.s["guides"][0]["frame"] = 18
        with self.assertRaises(ValueError):
            tv.selected(self.root, self.board, self.s)
        self.s["guides"][0]["frame"] = 17
        Image.new("RGB", (96, 64), "green").save(self.root / image)
        with self.assertRaises(ValueError):
            tv.selected(self.root, self.board, self.s)
        for guides in ([], [{"frame": 5, "file": "../file.png"}], [{"frame": 9}], ["bad"]):
            self.s["guides"] = guides
            with self.assertRaises(ValueError):
                tv.check(self.board)

    def test_mixed_working_sizes_require_consistent_master(self):
        self.s["canvas"] = [192, 128]
        with self.assertRaises(ValueError):
            tv.check(self.board)
        self.board["master"] = dict(canvas=[288, 192], source_rgb={
            self.s["id"]: [[0, 0, 1, 0], [0, 1, 0, 0], [1, 0, 0, 0]]})
        self.s["canvas"] = [192, 96]
        with self.assertRaises(ValueError):
            tv.check(self.board)
        self.s["canvas"] = [192, 128]
        for path in [self.s["first"], self.s["last"]]:
            Image.new("RGB", (192, 128), "green" if path == self.s["first"] else "blue").save(self.root / path)
        for s in tv.check(self.board).values():
            self.select(s, self.shoot(s))
        self.assertEqual([c.kwargs["width"] for c in self.render.call_args_list], [192, 96, 96, 96])
        self.set_mix()
        film = Path(tv.cut(self.root, self.board)["candidate"])
        approve(film.parent)
        self.assertEqual(tv.verify(self.root, self.board, film.parent.name)["media"]["canvas"], [288, 192])
        # Red and blue swap only in the graded source clip.
        rgb = ffmpeg("-i", str(film), "-vf", "scale=2:2", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        offset = 12 * (self.s["use"][1] - self.s["use"][0] + 8)
        self.assertGreater(rgb[96], rgb[98])
        self.assertGreater(rgb[offset+2], rgb[offset])

    def test_four_shots_turbo_and_frame_timed_replacement(self):
        self.board["shots"][1]["engine"]["steps"] = 8
        for s in tv.check(self.board).values():
            self.select(s, self.shoot(s))
        params = [call.kwargs for call in self.render.call_args_list]
        self.assertEqual([p["steps"] for p in params], [6, 8, 6, 6])
        self.assertTrue(all(p["mode"] == "FL2VA" and p["sampler"] == "turbo" for p in params))
        with self.assertRaisesRegex(ValueError, "mix"):
            tv.cut(self.root, self.board)
        self.set_mix()
        film = Path(tv.cut(self.root, self.board)["candidate"])
        approve(film.parent)
        receipt = tv.verify(self.root, self.board, film.parent.name)
        self.assertEqual(receipt["media"]["frames"], self.board["edit_frames"])
        self.assertEqual(len(receipt["edit"]["shots"]), 4)
        pcm = array("h", ffmpeg("-i", str(film), "-map", "0:a:0", "-ac", "1", "-ar", "48000",
                                "-f", "s16le", "-"))
        a, b = self.board["dub"][0]["frames"]
        for frame, audible in ((a-2, False), (a+1, True), (b-2, True), (b+1, False)):
            peak = max(map(abs, pcm[frame*2000:(frame+1)*2000]))
            self.assertEqual(peak > 500, audible)
        self.board["dub"][0]["frames"][0] += 1
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, film.parent.name)

    def test_ref2va_six_fields_and_bound_inputs(self):
        s = self.s
        images = [s.pop("first"), s.pop("last")]
        video, audio = "inputs/reference.mp4", "inputs/声音.wav"
        ffmpeg("-f", "lavfi", "-i", "color=teal:s=96x64:r=24:d=2", str(self.root / video))
        ffmpeg("-f", "lavfi", "-i", "sine=f=550:d=2", str(self.root / audio))
        s.update(engine=dict(mode="Ref2VA", sampler="standard", steps=20), frames=124, use=[0, 110],
                 ref_images=images, ref_videos=[video], ref_audios=[audio],
                 subject_definitions="Station attendant <Picture 1>, alternate angle <Picture 2>.",
                 summary="[Reference] The attendant turns.",
                 retention_analysis="Follow <Video 1> for the turn and <Audio 1> for the breeze.")
        self.one_shot()
        tv.check(self.board)
        ready = tv.prepare(self.root, self.board, s)
        parts = ready["prompt"].split("\n\n")
        self.assertEqual([p.partition(":")[0] for p in parts], [
            "subject_definitions", "summary", "retention_analysis", "detailed_description",
            "overall_soundscape", "non_diegetic_music"])
        self.assertEqual(parts[3], "detailed_description: [Shot 1] " + s["description"])
        for name in [*images, video, audio]:
            self.assertEqual(ready["sha256"][name], tv.digest(self.root / name))
        self.render.assert_not_called()
        s["retention_analysis"] = "Use <Video 1> and <Audio 2>."
        with self.assertRaises(ValueError):
            tv.check(self.board)
        s["ref_audios"] = [video]
        with self.assertRaises(ValueError):
            tv.prepare(self.root, self.board, s)

    def test_corrected_exposure_and_dependency_invalidation(self):
        self.one_shot()
        parent = self.shoot(self.s)
        name = "inputs/新原画.png"
        Image.new("RGB", (96, 64), "red").save(self.root / name)
        # Fixture starts with four green handles, then blue. Read forward, back, and hold a new cel.
        self.s["correction"] = dict(parent=parent.name, reason="replace damaged frames",
                                    source_saturation=.95,
                                    windows=[dict(range=[0, 5], cells=[[12, 1], [1, 1], [name, 3]])])
        tv.check(self.board)
        self.assertEqual(cels.timeline(self.s)[:6], [12, 1, name, name, name, 5])
        with self.assertRaises(ValueError):
            self.shoot(self.s, correction=True)
        approve(parent)
        old_review = tv.READ(parent / "review.json")
        old_review.update(verdict="repair", repair="synthetic test")
        tv.WRITE(parent / "review.json", old_review)
        snapshot = {p.name: tv.digest(p) for p in parent.iterdir()}
        with self.assertRaises(ValueError):
            self.shoot(self.s)
        fixed = self.shoot(self.s, correction=True)
        self.assertEqual(self.render.call_count, 1)
        self.assertEqual((parent.name, fixed.name), ("v001", "v002"))
        self.assertEqual(snapshot, {p.name: tv.digest(p) for p in parent.iterdir()})
        self.assertFalse(tv.READ(fixed / "review.json")["watched"])
        self.select(self.s, fixed)
        self.set_mix()
        self.board["mix"]["mode"] = "bed"
        with self.assertRaises(ValueError):
            tv.cut(self.root, self.board)
        self.board["mix"]["mode"] = "replace"
        film = Path(tv.cut(self.root, self.board)["candidate"])
        approve(film.parent)
        receipt = tv.verify(self.root, self.board, film.parent.name)
        self.assertEqual(receipt["media"]["frames"], self.s["frames"])
        self.assertEqual(receipt["edit"]["shots"][0]["version"], fixed.name)
        review_path = parent / "review.json"
        lf = review_path.read_bytes().replace(b"\r\n", b"\n")
        for checkout in [lf, lf.replace(b"\n", b"\r\n")]:
            review_path.write_bytes(checkout)
            self.assertEqual(tv.verify(self.root, self.board, film.parent.name), receipt)
        rgb = ffmpeg("-i", str(film), "-vf", "scale=2:2", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        # The dominant channel per frame must be blue, green, red x3, then blue.
        self.assertEqual(len(rgb), 12*self.s["frames"])
        channels = [max(range(3), key=lambda k: rgb[12*i+k]) for i in range(self.s["frames"])]
        self.assertEqual(channels, [2, 1, 0, 0, 0] + [2]*(self.s["frames"]-5))
        self.board["master"] = dict(canvas=[192, 128], static_areas={self.s["id"]:
            [[96, 0, 192, 64], [96, 64, 192, 128, 1]]}, source_rgb={
            self.s["id"]: [[1, 0, 0, 1], [0, 1, 0, 1], [0, 0, 1, 1]]})
        master = Path(tv.cut(self.root, self.board)["candidate"])
        approve(master.parent)
        self.assertEqual(tv.verify(self.root, self.board, master.parent.name)["media"]["canvas"], [192, 128])
        held = ffmpeg("-i", str(master), "-vf", "select=eq(n\\,2),scale=16:16", "-frames:v", "1",
                      "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        def color(x, y):
            offset = 3 * (16*y+x)
            return max(range(3), key=lambda k: held[offset+k])
        self.assertEqual([color(4, 4), color(12, 4), color(12, 12)], [0, 2, 1])
        area = self.board["master"]["static_areas"][self.s["id"]][0]
        area.append(self.s['frames'])
        with self.assertRaises(ValueError):
            tv.check(self.board)
        area.pop()
        area[2] = 194
        with self.assertRaises(ValueError):
            tv.edl(self.root, self.board)
        area[2] = 192
        self.board["master"]["canvas"] = [192, 124]
        with self.assertRaises(ValueError):
            tv.edl(self.root, self.board)
        del self.board["master"]
        replacement = self.root / name
        original = replacement.read_bytes()
        Image.new("RGB", (96, 64), "white").save(replacement)
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, film.parent.name)
        replacement.write_bytes(original)
        self.assertEqual(tv.selected(self.root, self.board, self.s)["version"], fixed.name)
        Image.new("RGB", (96, 64), "black").save(self.root / self.s["first"])
        with self.assertRaises(ValueError):
            tv.selected(self.root, self.board, self.s)
