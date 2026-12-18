"""Exercise the bundled short-fiction skill on disposable paper-boat fixtures."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools.tv_anime_story import templates


SCRIPTS = Path(__file__).resolve().parents[2] / ".agents/skills/story-short-write/scripts"
SETTINGS = """## 短篇核心框架
- 标题（暂定）：两只船
- 目标平台：动画短片
- 目标字数：110 字
- 目标情绪：从紧张到安心
- 人设速写：小雨想再玩一会儿，外婆想加入。
### 这篇用的套路
- 用露出的船尖提示秘密已经被发现。
- 以第二只船代替口头邀请。
### 构思要点
- 题材：冷门：亲情日常
- 反派：没有（祖孙之间只是误会）
- 反转类型：认知反转
- 反转在：第 1 节
- 付费点：不适用（动画整片播放）
"""
OUTLINE = """| 在全篇哪一段 | 这节发生的事 | 情绪 | 节尾停在哪 | 目标字数 |
|---|---|---|---|---|
| 全篇 | 小雨藏船，外婆送来玩伴 | 担心转为惊喜 | 祖孙相视一笑 | 110 |
"""
BODY = "###1.\n" + templates()["story"]["text"].replace("\n\n", "\n")


@unittest.skipUnless(shutil.which("node"), "short fiction checks need Node.js")
class ShortContractTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "动画 纸船"
        self.root.mkdir()
        self.body = self.root / "正文.md"
        self.outline = self.root / "小节大纲.md"

    def run_script(self, name, *args, status=0):
        result = subprocess.run(["node", SCRIPTS / name, *args], capture_output=True,
                                encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        return result.stdout

    def design(self, settings=SETTINGS, outline=OUTLINE, *, animation=True, error=None):
        (self.root / "设定.md").write_text(settings, encoding="utf-8")
        self.outline.write_text(outline, encoding="utf-8")
        flags = ["--animation"] if animation else []
        report = json.loads(self.run_script("check-phase2-contract.js", *flags, "--json",
                                            self.root, status=int(error is not None)))
        if error:
            self.assertIn("phase2." + error, [item["id"] for item in report["failures"]])
        if error or not animation:
            self.assertNotIn("contract", report)
        return report.get("contract")

    def test_single_section_to_delivery(self):
        contract = self.design()
        self.assertEqual(contract, dict(min_chars=105, max_chars=115, sections=1))
        args = ["--json", "--min-chars", str(contract["min_chars"]),
                "--max-chars", str(contract["max_chars"]), "--sections", str(contract["sections"]), self.root]
        pre = self.run_script("check-delivery-contract.js", "--check-contract", *args)
        self.assertEqual(json.loads(pre)["scope"], "parameters-only")
        self.body.write_text(BODY, encoding="utf-8")
        self.run_script("check-ai-patterns.js", "--check", "--fail-on=blocking", self.body)
        self.run_script("check-outline-copy.js", "--outline", self.outline, self.body)
        self.run_script("normalize-punctuation.js", "--check", self.body)
        self.run_script("check-degeneration.js", "--check", self.body)
        self.assertEqual(json.loads(self.run_script("check-delivery-contract.js", *args))["scope"], "delivery")
        self.body.write_text(BODY.removeprefix("###1.\n"), encoding="utf-8")
        failed = json.loads(self.run_script("check-delivery-contract.js", *args, status=1))
        self.assertIn("delivery.section-count", [item["id"] for item in failed["failures"]])

    def test_explicit_range_and_actual_row_count(self):
        outline = OUTLINE.replace("110", "50") + "| 结尾 | 小雨掀袖 | 开心 | 露出纸船 | 60 |\n"
        self.assertEqual(self.design(SETTINGS.replace("110", "90-130"), outline),
                         dict(min_chars=90, max_chars=130, sections=2))
        self.design(SETTINGS.replace("110", "100-109"), outline, error="target-word-sum")
        self.design(outline=outline.replace("50", "0").replace("60", "110"), error="target-word-sum")

    def test_invalid_targets_do_not_lock_a_contract(self):
        for value in ("0", "-110", "110.5", "111-109", "200"):
            with self.subTest(value=value):
                self.design(SETTINGS.replace("110", value), error="target-word-sum")
        self.design(outline=OUTLINE.replace("110", "-110"), error="target-word-sum")
        self.design(SETTINGS.replace("第 1 节", "第 2 节"), error="reversal-position")

    def test_animation_is_explicit_and_noncommercial(self):
        self.design(SETTINGS.replace("动画短片", "未定"), error="platform-declared")
        self.design(SETTINGS.replace("（动画整片播放）", ""), error="paywall-in-both")
        paid = OUTLINE.replace("相视一笑", "相视一笑（付费点）")
        self.design(outline=paid, error="paywall-in-both")
        self.design(animation=False, error="platform-declared")
        regular = SETTINGS.replace("动画短片", "番茄").replace("不适用（动画整片播放）", "第 1 节末")
        self.design(regular, paid, animation=False, error="target-word-sum")
        self.design(regular.replace("110", "1000"), paid.replace("110", "1000"), animation=False)

    def test_daily_comedy_needs_no_twist_in_either_mode(self):
        settings = SETTINGS.replace("冷门：亲情日常", "日常轻喜剧").replace("认知反转", "无反转")
        settings = settings.replace("第 1 节", "不适用（以外婆加入游戏收束）")
        self.assertEqual(self.design(settings)["sections"], 1)
        regular = settings.replace("动画短片", "番茄").replace("不适用（动画整片播放）", "第 1 节末")
        paid = OUTLINE.replace("相视一笑", "相视一笑（付费点）")
        self.design(regular.replace("110", "1000"), paid.replace("110", "1000"), animation=False)
