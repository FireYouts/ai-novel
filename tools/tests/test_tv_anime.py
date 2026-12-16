"""Workflow tests with real FFmpeg decoding and a synthetic H3 stand-in."""
from array import array
from math import cos, pi, sin
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime as tv


class BoardTest(unittest.TestCase):
    def test_sample_assets_and_dialogue_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tv.sample(root)
            with self.assertRaises(ValueError):
                tv.sample(root)
            board = tv.READ(root / "drafts/board.json")
            for s in tv.check(board).values():
                self.assertFalse(s["keys_ok"])
                s.update(keys_ok=True, key_review="test only")
                self.assertTrue(tv.prepare(root, board, s)["sha256"])
            s = board["shots"][0]
            s["description"] = s["description"].replace("等一下！</d>", "一起走。</d> 等一下！")
            with self.assertRaises(ValueError):
                tv.check(board)

    def test_example(self):
        board = tv.READ(tv.EXAMPLE)
        shots = tv.check(board)
        self.assertEqual(list(shots), ["S01", "S02"])
        self.assertEqual(board["edit_frames"], 10 * tv.FPS)
        self.assertEqual(set().union(*(s["refs"] for s in shots.values())), tv.ROLES)
        first, last = map(tv.prompt, shots.values())
        self.assertIn("<d>[Chinese] 等一下！</d>", first)
        self.assertNotIn("Picture 2", first)
        self.assertIn("Picture 2", last)
        self.assertIn("5.17-second", last)

    def test_broken_handoff_or_out_of_range_edit(self):
        for index, changes in [
            (1, {"start": "换成左手持票夹"}),
            (0, {"end": "已经交还票夹"}),
            (0, {"use": [-1, 119]}),
            (1, {"use": [5, 125]}),
            (1, {"use": [5, 5]}),
            (0, {"use": [13, 120]}),  # clips first line
            (0, {"use": [0, 33]}),
            (0, {"first": "../stale.png"}),
            (1, {"soundscape": "<d>[Chinese] 嗯。</d>"}),
            (0, {"refs": {"state": "bad"}}),
        ]:
            with self.subTest(changes=changes):
                board = tv.READ(tv.EXAMPLE)
                board["shots"][index].update(changes)
                # Isolate the edit check from the total-duration check.
                board["edit_frames"] = sum(s["use"][1] - s["use"][0] for s in board["shots"])
                with self.assertRaises(ValueError):
                    tv.check(board)


def ffmpeg(*args):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-n", *args])


def render_fixture(*, first, last, width, height, frames, output, **kwargs):
    # Green handles sit outside both used intervals. Native audio is a 440 Hz tone.
    color, handle = ("blue", "lt(n,4)") if last else ("red", "gte(n,120)")
    ffmpeg("-f", "lavfi", "-i", f"color={color}:s={width}x{height}:r=24",
           "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=32000:duration={frames/24}",
           "-vf", f"drawbox=color=green:t=fill:enable='{handle}'",
           "-frames:v", str(frames), "-c:v", "libx264", "-c:a", "aac", "-ac", "2", str(output))
    return {"fixture": first.name}


def approve(folder):
    path = folder / "review.json"
    data = tv.READ(path)
    data.update(watched=True, listened=True, verdict="pass",
                checks={key: f"test {key}" for key in data["checks"]},
                evidence=[{"frame": 45, "seen": "solid color", "heard": "test tone"}])
    tv.WRITE(path, data)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class FilmTest(unittest.TestCase):
    def setUp(self):
        from PIL import Image

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "临时 站台"
        (self.root / "inputs").mkdir(parents=True)
        self.board = tv.READ(tv.EXAMPLE)
        self.board["canvas"] = [96, 64]
        self.a, self.b = tv.check(self.board).values()
        for i, name in enumerate(["look.png", "S01.png", "S02.png", "S02-end.png"]):
            Image.new("RGB", (96, 64), (50*i, 0, 0)).save(self.root / "inputs" / name)
        mock = patch.object(tv.h3, "render", side_effect=render_fixture)
        self.render = mock.start()
        self.addCleanup(mock.stop)

    def shoot(self, shot):
        shot.update(keys_ok=True, key_review="synthetic fixture")
        return Path(tv.shoot(self.root, self.board, shot)["take"])

    def choose(self, shot, folder):
        item = tv.selection(self.root, self.board, shot, folder.name)
        tv.WRITE(folder.parent / "selected.json", item)
        return item

    def choose_both(self):
        for shot in (self.a, self.b):
            folder = self.shoot(shot)
            approve(folder)
            self.choose(shot, folder)

    def test_pilot_review_retake_and_changed_inputs(self):
        with self.assertRaises(ValueError):
            tv.shoot(self.root, self.board, self.a)
        with self.assertRaises(ValueError):
            self.shoot(self.b)
        self.render.assert_not_called()
        first = self.shoot(self.a)
        with self.assertRaises(ValueError):
            self.choose(self.a, first)
        approve(first)
        path = first / "review.json"
        review = tv.READ(path)
        for change in [dict(listened=False), dict(evidence=[]), dict(verdict="repair"),
                       dict(sha256="stale"), dict(evidence=[dict(frame=124, seen="x", heard="y")])]:
            with self.subTest(change=change):
                tv.WRITE(path, review | change)
                with self.assertRaises(ValueError):
                    self.choose(self.a, first)
        snapshot = {p.name: tv.digest(p) for p in first.iterdir()}
        self.a["seed"] += 1
        second = self.shoot(self.a)
        self.assertEqual((first.name, second.name), ("v001", "v002"))
        self.assertEqual({p.name: tv.digest(p) for p in first.iterdir()}, snapshot)
        approve(second)
        self.choose(self.a, second)
        # Changing an original drawing must also block dependent production.
        (self.root / self.a["first"]).write_bytes((self.root / self.b["first"]).read_bytes())
        with self.assertRaises(ValueError):
            self.shoot(self.b)
        self.assertEqual(self.render.call_count, 2)

    def test_worker_failure_has_no_review_and_preserves_input(self):
        self.render.side_effect = RuntimeError("out of memory")
        with self.assertRaises(RuntimeError):
            self.shoot(self.a)
        path = self.root / "results/S01/v001"
        self.assertTrue((path / "input.json").exists())
        self.assertFalse((path / "review.json").exists())
        self.assertEqual(tv.READ(path / "failure.json")["reason"], "out of memory")

    def test_recut_and_sealed_film(self):
        self.choose_both()
        movie = Path(tv.cut(self.root, self.board)["candidate"])
        folder = movie.parent
        receipt = folder / "delivery.json"
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, folder.name)
        self.assertFalse(receipt.exists())
        approve(folder)
        original = tv.verify(self.root, self.board, folder.name)
        self.assertEqual(tv.verify(self.root, self.board, folder.name), original)
        self.a["use"] = [1, 121]
        tv.check(self.board)
        with self.assertRaises(ValueError):
            tv.cut(self.root, self.board)
        self.choose(self.a, self.root / "results/S01/v001")
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, folder.name)
        self.assertEqual(tv.READ(receipt), original)
        self.assertEqual(self.render.call_count, 2)

    def test_inspect_uses_real_indices_without_approval(self):
        folder = self.shoot(self.a)
        with self.assertRaises(ValueError):
            tv.inspect(self.root, "S01", "v001", [0, 25])
        for window in (None, [38, 43]):
            data = tv.inspect(self.root, "S01", "v001", window)
            out = Path(data["evidence"])
            self.assertTrue((out / "frames.jpg").stat().st_size > 0)
            self.assertGreater((out / "sound.wav").stat().st_size, 5*48000*4)
            self.assertEqual(data["frames"][-1], 42 if window else 123)
        self.assertFalse(tv.READ(folder / "review.json")["watched"])

    def test_trim_and_external_mix(self):
        self.choose_both()
        wave = self.root / "inputs/配乐.wav"
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=880:sample_rate=44100:duration=11", str(wave))
        for mode in ("replace", "bed"):
            with self.subTest(mode=mode):
                self.board["mix"] = dict(file="inputs/配乐.wav", source="test", mode=mode)
                result = tv.cut(self.root, self.board)
                movie = Path(result["candidate"])
                self.assertEqual(result["media"]["frames"], 240)
                self.assertEqual(result["media"]["audio_hz"], 48000)
                self.assertEqual(result["media"]["channels"], 2)
                pixels = ffmpeg("-i", str(movie), "-vf", "scale=2:2", "-pix_fmt", "rgb24",
                                "-f", "rawvideo", "-")
                self.assertEqual(len(pixels), 240 * 12)
                self.assertGreater(min(pixels[:120*12:12]), 215)
                self.assertGreater(min(pixels[120*12+2::12]), 215)
                # Half a second covers complete cycles for both tones.
                for start in ("1", "6"):
                    pcm = array("f", ffmpeg("-ss", start, "-i", str(movie), "-t", "0.5",
                                            "-ac", "1", "-ar", "8000", "-f", "f32le", "-"))
                    def level(hz):
                        step = 2*pi*hz/8000
                        return abs(sum(x*complex(cos(i*step), sin(i*step))
                                       for i, x in enumerate(pcm))) / len(pcm)
                    self.assertGreater(level(880), .01)
                    if mode == "replace":
                        self.assertLess(level(440), .001)
                    else:
                        self.assertGreater(level(440), .01)
                approve(movie.parent)
                tv.verify(self.root, self.board, movie.parent.name)
        wave.unlink()
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=900:duration=11", str(wave))
        with self.assertRaises(ValueError):
            tv.verify(self.root, self.board, movie.parent.name)
        wave.unlink()
        ffmpeg("-f", "lavfi", "-i", "sine=duration=9", str(wave))
        with self.assertRaises(ValueError):
            tv.cut(self.root, self.board)
