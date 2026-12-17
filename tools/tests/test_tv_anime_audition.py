"""Check the reading plan and batch boundary without a speech model."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import tv_anime as tv, tv_anime_audition as audition, tv_anime_voice as voice
from tools import tv_anime_voxcpm as vox
from tools.tests.test_tv_anime_voice import sample


def reading(**changes):
    return dict(id="hello-a", text="你来啦！", intent="惊喜", seed=1170, speed=.91,
                emotion=[.55, 0, 0, 0, 0, 0, .32, .07]) | changes


def plan(*takes):
    return dict(prompt="inputs/audio/底稿.wav", source="原创合成底稿", takes=list(takes))


class AuditionTests(unittest.TestCase):
    def test_continuation_reads_once_without_copying_sample_or_transcript(self):
        takes = [dict(id="d01", text="天气真好啊。", intent="随口感叹"),
                 dict(id="d02", text="去打牌吧。", intent="邀请", seed=1071)]
        with tempfile.TemporaryDirectory() as tmp:
            sample_path = Path(tmp).resolve() / "角色原声.wav"
            sample_path.write_bytes(sample())
            root = sample_path.parent / "task"
            (root / "drafts").mkdir(parents=True)
            plan_file = root / "drafts/audition.json"
            data = dict(takes=takes, source="角色 A", start=1.66, end=6.12)
            tv.WRITE(plan_file, data)
            argv = ["tv_anime_audition.py", "test", "--prompt-wav", str(sample_path),
                    "--prompt-text", "这是原声的逐字稿。"]
            with (patch.object(tv, "project", return_value=root),
                  patch.object(vox, "run", autospec=True) as run,
                  patch("sys.argv", argv + ["--check"]),
                  patch("sys.stdout", new_callable=io.StringIO) as output):
                run.return_value = {"engine": "voxcpm2", "check_only": True}
                audition.main()
                run.assert_called_once_with(
                    prompt_wav=sample_path, prompt_text="这是原声的逐字稿。", takes=takes,
                    out_dir=root / "inputs/audio/audition", start=1.66, end=6.12,
                    check=True, source="角色 A")
                self.assertEqual(json.loads(output.getvalue()), run.return_value)
                self.assertFalse((root / "inputs").exists())
                self.assertEqual(tv.READ(plan_file), data)

    def test_snapshot_rejects_implicit_index_for_new_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "drafts").mkdir()
            tv.WRITE(root / "workflow.snapshot.json", {"voice": {"engine": "voxcpm2"}})
            data = plan(reading())
            tv.WRITE(root / "drafts/audition.json", data)
            with (patch.object(tv, "project", return_value=root),
                  patch("sys.argv", ["tv_anime_audition.py", "test"])):
                with self.assertRaisesRegex(ValueError, "逐字稿"):
                    audition.main()
                data["prompt_text"] = "别担心。"
                tv.WRITE(root / "drafts/audition.json", data)
                with self.assertRaisesRegex(ValueError, "情绪或语速"):
                    audition.main()
                for key in ("emotion", "speed"):
                    del data["takes"][0][key]
                tv.WRITE(root / "drafts/audition.json", data)
                with (patch.object(vox, "run", autospec=True) as run,
                      patch("sys.stdout", new_callable=io.StringIO)):
                    run.return_value = {"engine": "voxcpm2"}
                    audition.main()
                    run.assert_called_once_with(
                        prompt_wav=root / data["prompt"], prompt_text=data["prompt_text"],
                        takes=data["takes"], out_dir=root / "inputs/audio/audition",
                        start=0., end=None, check=False, source=data["source"])

    def test_continuation_requires_shared_safe_takes_and_transcript(self):
        row = dict(id="d01", text="来啦！", intent="开心")
        data = plan(row) | {"prompt_text": "别担心。"}
        self.assertEqual(audition.check(data), "voxcpm2")
        self.assertEqual(audition.check(plan(reading()), "index2"), "index2")
        for change in ({"seed": True}, {"seed": 2**32}, {"seed": None},
                       {"id": "../d01"}, {"id": "NUL"}, {"intent": "  "}, {"text": ""},
                       {"speed": 1.2}, {"emotion": [0]*8}, {"control": "惊喜"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audition.check(data | {"takes": [row | change]})
        for change in ({"prompt_text": ""}, {"source": None}, {"engine": "unknown"}, {"speed": 1.1},
                       {"takes": [row, row | {"id": "D01"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audition.check(data | change)

    def test_batch_boundaries_and_positive_speed(self):
        data = plan(reading(seed=0), reading(id="2_b", seed=2**32 - 1, speed=4),
                    reading(id="z" * 61, speed=.25, emotion=[1] + [0] * 7))
        before = tv.signature(data)
        audition.check(data)
        self.assertEqual(tv.signature(data), before)

    def test_bad_container_types_and_missing_fields(self):
        for data in (None, [], {}, plan(), dict(plan(), takes="hello"), plan(None), plan([])):
            with self.subTest(plan=data), self.assertRaises(ValueError):
                audition.check(data)
        for key in ("source", "prompt"):
            data = plan(reading())
            del data[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                audition.check(data)
            for bad in ("", "   ", [], 123):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    audition.check(data | {key: bad})
        for key in reading():
            row = reading()
            del row[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                audition.check(plan(row))
        for key in ("text", "intent"):
            for bad in ("", "  ", 1, None):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    audition.check(plan(reading(**{key: bad})))

    def test_paths_and_duplicate_or_invalid_ids(self):
        for path in ("../voice.wav", r"..\voice.wav", "/voice.wav", "C:/voice.wav"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "相对路径"):
                audition.check(dict(plan(reading()), prompt=path))
        for name in ("hello-a", "HELLO-A", "", "-b", "b" * 62, "../b", r"..\b",
                     "D:/clip", "b.wav", "nul", "COM1", 0, False, None):
            with self.subTest(id=name), self.assertRaisesRegex(ValueError, "id"):
                audition.check(plan(reading(), reading(id=name)))

    def test_seed_speed_and_emotion(self):
        invalid = (True, None, "1", float("nan"), float("inf"), float("-inf"))
        for bad in (*invalid, -1, 1.5, 2**32):
            with self.subTest(seed=bad), self.assertRaisesRegex(ValueError, "种子"):
                audition.check(plan(reading(seed=bad)))
        for bad in (*invalid, 0, -1, 10**400):
            with self.subTest(speed=bad), self.assertRaisesRegex(ValueError, "语速"):
                audition.check(plan(reading(speed=bad)))
        for bad in (*invalid, -.01, 1.01):
            with self.subTest(weight=bad), self.assertRaisesRegex(ValueError, "情绪向量"):
                audition.check(plan(reading(emotion=[bad] + [0] * 7)))
        for vec in (None, "00000000", [0] * 7, [0] * 9, [.7, .5] + [0] * 6):
            with self.subTest(emotion=vec), self.assertRaisesRegex(ValueError, "情绪向量"):
                audition.check(plan(reading(emotion=vec)))

    def test_preflight_and_single_offline_worker(self):
        data = plan(reading(), reading(id="confess-a", text="我还以为……你不来了。"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "local-engine"
            python = home / ".venv/Scripts/python.exe"
            python.parent.mkdir(parents=True)
            python.touch()
            (home / "LICENSE_ZH.txt").write_bytes(b"fixture terms")
            prompt = root / data["prompt"]
            prompt.parent.mkdir(parents=True)
            prompt.write_bytes(sample())
            (root / "drafts").mkdir()
            tv.WRITE(root / "drafts/audition.json", data)
            dest = root / "inputs/audio/audition"
            argv = ["tv_anime_audition.py", "test"]
            with (patch.object(tv, "project", return_value=root),
                  patch.object(voice, "HOME", home),
                  patch.object(audition.subprocess, "run") as worker):
                with patch("sys.argv", argv + ["--check"]), patch("sys.stdout", new_callable=io.StringIO) as output:
                    audition.main()
                    self.assertEqual(json.loads(output.getvalue()),
                                     dict(prompt=voice.inspect_wav(sample()), takes=2))
                worker.assert_not_called()
                self.assertFalse(dest.exists())
                with patch("sys.argv", argv):
                    audition.main()
                    with self.assertRaises(FileExistsError):
                        audition.main()
                worker.assert_called_once()
                args = worker.call_args.kwargs
                self.assertEqual(json.loads(args["input"]),
                                 dict(plan=data, wav=str(prompt), folder=str(dest)))
                self.assertEqual(args["env"]["CUDA_VISIBLE_DEVICES"], "-1")
                self.assertEqual(args["env"]["HF_HUB_OFFLINE"], "1")
                self.assertEqual((dest / "LICENSE-IndexTTS2.txt").read_bytes(), b"fixture terms")


if __name__ == "__main__":
    unittest.main()
