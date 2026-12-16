"""Cross-game A/B routing with isolated tasks, synthetic media and no model servers."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCENES = {"A": "genshin-shotcut", "B": "genshin-direct-claw"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class FunkGameRouting(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "跨游戏测试"
        sources = list(ROOT.glob("tools/*.py"))
        for scene in (*SCENES.values(), "genshin-funk", "zzz-funk"):
            sources.extend([ROOT / f"scenarios/{scene}/workflow.json",
                            ROOT / f".agents/skills/{scene}-edit/assets/制作记录.md"])
        for src in sources:
            dest = self.repo / src.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        for source, filename in (("sine=duration=2", "音乐.wav"),
                                 ("testsrc2=size=128x72:duration=1:rate=30", "录屏.mp4")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, filename],
                           cwd=self.repo, check=True)

    def cli(self, *args, entry="funk_ab", reject=None):
        result = subprocess.run([sys.executable, f"tools/{entry}.py", *args], cwd=self.repo,
                                capture_output=True, encoding="utf-8")
        if reject:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(reject, result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_each_engine_accepts_both_games_and_legacy_commands_can_resume(self):
        zzz = {}
        for engine, scene in SCENES.items():
            for game in ("原神", "绝区零"):
                with self.subTest(engine=engine, game=game):
                    new = self.cli(engine, "start", "--game", game, "--character", "同名角色",
                                   "--music", "音乐.wav")
                    task = self.repo / "任务" / scene / new["task"]
                    self.assertEqual(read(task / "workflow.snapshot.json")["id"], scene)
                    self.assertIn(game, read(task / "task.json")["title"])
                    self.assertIn(game, (task / "brief.md").read_text(encoding="utf-8"))
                    old_entry = scene.replace("-", "_")
                    self.cli("add", new["task"], "录屏.mp4", "--kind", "capture", entry=old_entry)
                    media = read(task / "inputs/media.json")
                    self.assertEqual(media["game"], game)
                    self.assertEqual(media["videos"]["v1"]["kind"], "capture")
                    other = "B" if engine == "A" else "A"
                    self.cli(other, "revise", new["task"], "--reason", "跨引擎", reject="其他场景")
                    self.assertFalse((task / "drafts/v002").exists())
                    if game == "绝区零":
                        state = read(task / "task.json")
                        zzz[engine] = dict(task=new["task"], title=state["title"], game=game,
                                           character="同名角色", updated_at=state["updated_at"])
            # A title mentioning a game does not bind a music-only task to it.
            self.cli(engine, "start", "--music", "音乐.wav", "--title", "绝区零待选")
        for engine in SCENES:
            self.assertEqual(self.cli(engine, "list", "--game", "绝区零"), [zzz[engine]])

    def test_direct_prompt_keeps_other_game_and_user_intent(self):
        game = "独立游戏 Alpha"
        new = self.cli("start", "--game", game, "--music", "音乐.wav", "--video", "录屏.mp4",
                       entry="genshin_direct_claw")
        path = self.repo / new["edit"]
        edit = read(path)
        edit["approved"] = {"v1": dict(style="2d", skin="原皮", ranges=[[0, 14]])}
        path.write_text(json.dumps(edit), encoding="utf-8")
        self.cli("B", "prepare", new["task"], "--from-s", "0", "--to-s", "1", "--prompt", "保留回眸")
        prompt = read(path.parent / "direct-input/task.yaml")["user_prompt"]
        self.assertIn(game, prompt)
        self.assertIn("保留回眸", prompt)
        self.assertNotIn("原神", prompt)
        self.assertEqual(read(path.parent / "direct-input/ranges.json")["game"], game)

    def test_music_only_and_legacy_catalog_without_game(self):
        for engine, scene in SCENES.items():
            new = self.cli(engine, "start", "--music", "音乐.wav")
            task = self.repo / "任务" / scene / new["task"]
            catalog = task / "inputs/media.json"
            media = read(catalog)
            self.assertNotIn(media.get("game"), ("原神", "绝区零"))
            self.assertNotIn("原神", (task / "brief.md").read_text(encoding="utf-8"))
            self.assertEqual(media["videos"], {})
            self.assertEqual(self.cli(engine, "list", "--game", "原神"), [])
            media.pop("game", None)
            catalog.write_text(json.dumps(media), encoding="utf-8")
            snapshot = task / "workflow.snapshot.json"
            old = dict(read(snapshot), title="原神 · Funk", revision="3.0")
            snapshot.write_text(json.dumps(old), encoding="utf-8")
            self.assertEqual(self.cli(engine, "list", "--game", "绝区零"), [])
            self.assertEqual(self.cli(engine, "list", "--game", "原神")[0]["task"], new["task"])
            revised = self.cli(engine, "revise", new["task"], "--reason", "历史任务续剪")
            self.assertTrue((self.repo / revised["edit"]).is_file())
            self.assertEqual(read(catalog), media)
            self.assertEqual(read(snapshot), old)

    def test_bad_game_names_do_not_create_tasks(self):
        for game in ("   ", "第一行\n第二行"):
            self.cli("A", "start", "--music", "音乐.wav", "--game", game, reject="--game")
        self.assertFalse((self.repo / "任务").exists())

    def test_add_can_name_a_music_only_task(self):
        for engine, scene in SCENES.items():
            key = self.cli(engine, "start", "--music", "音乐.wav")["task"]
            folder = self.repo / "任务" / scene / key
            for _ in range(2):
                self.cli(engine, "add", key, "录屏.mp4", "--kind", "capture", "--game", "绝区零")
            self.cli(engine, "add", key, "录屏.mp4", "--game", "原神", reject="核对任务 ID")
            self.assertEqual(self.cli(engine, "list", "--game", "绝区零")[0]["task"], key)
            self.assertEqual(len(read(folder / "inputs/media.json")["videos"]), 1)
            self.assertEqual((folder / "brief.md").read_text(encoding="utf8").count("绝区零"), 1)

    def test_v2_entries_stay_game_specific(self):
        for entry in ("genshin_funk", "zzz_funk"):
            self.cli("start", "--music", "音乐.wav", "--game", "测试", entry=entry, reject="--game")
        self.assertFalse((self.repo / "任务").exists())
