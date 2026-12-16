"""核对原速取帧、乐句跳切和逐帧交接记录。帧号从零起算。"""
import tempfile
import unittest
from pathlib import Path

from tools.funk_cut import check_ledger, compile_cut, write_ledger


class CutTest(unittest.TestCase):
    def setUp(self):
        self.source = dict(kind="official", path="inputs/日陨之前.mp4",
                           width=1920, height=1080, frames=7000, fps=30)
        self.media = dict(videos={"pv": self.source}, song=dict(path="inputs/BGM.m4a", duration_s=90))
        self.shot = dict(title="光中回望，走向同伴", src="pv", first=6371, last=6405, kind="walk")
        self.approval = dict(style="2D", skin="原皮", ranges=[[6300, 6500]])
        self.edit = dict(width=1920, height=1080, fps=60, style="2D", skin="原皮",
                         shots=[self.shot], approved={"pv": self.approval},
                         music=[dict(frame=0, song_s=12)], beats=[dict(frame=30, song_s=12.5, event="落脚")])

    def plan(self):
        return compile_cut(self.edit, self.media)

    def test_walk_exposes_every_frame_twice(self):
        plan = self.plan()
        self.assertEqual(plan["frames"], 70)
        self.assertEqual(plan["shots"][0]["indices"], [6371 + n // 2 for n in range(70)])
        self.assertTrue(plan["shots"][0]["natural"])
        self.assertEqual(plan["audio_in_s"], 12)
        self.assertEqual(plan["warnings"], [])

    def test_speedup_for_a_beat_rejected_even_with_reason(self):
        for kind in ("walk", "speech", "expression", "performance"):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "70 帧"):
                self.shot.update(kind=kind, frames=35, reason="卡点")
                self.plan()

    def test_24_to_60_preserves_duration_and_cadence(self):
        self.source["fps"] = 24
        self.shot["last"] = 6394
        plan = self.plan()
        self.assertEqual(plan["frames"], 60)
        self.assertEqual(plan["shots"][0]["indices"], [6371 + n * 2 // 5 for n in range(60)])

    def test_invalid_source_rate(self):
        for rate in (0, -1, float("nan"), float("inf")):
            with self.subTest(rate=rate), self.assertRaisesRegex(ValueError, "源帧率"):
                self.source["fps"] = rate
                self.plan()

    def test_optional_action_frame_is_in_output_range(self):
        for value in (-1, 70, True, 4.5):
            self.edit["beats"][0]["action_frame"] = value
            with self.assertRaisesRegex(ValueError, "动作帧"):
                self.plan()
        self.edit["beats"][0]["action_frame"] = 69
        self.assertEqual(self.plan()["frames"], 70)

    def test_unavailable_sources(self):
        self.edit["shots"] = []
        with self.assertRaisesRegex(ValueError, "尚无镜头"):
            self.plan()
        self.edit["shots"] = [self.shot]
        self.shot["src"] = "unknown"
        with self.assertRaisesRegex(ValueError, "未入库"):
            self.plan()
        self.shot["src"] = "pv"
        self.source["kind"] = "reference"
        with self.assertRaisesRegex(ValueError, "参考"):
            self.plan()
        self.source["kind"] = "official"
        self.edit["approved"] = {}
        with self.assertRaisesRegex(ValueError, "未确认"):
            self.plan()

    def test_style_skin_and_approved_intervals(self):
        for mismatch in (dict(style="3D"), dict(skin="其他造型"),
                         dict(ranges=[[6300, 6380], [6390, 6500]])):
            with self.subTest(mismatch=mismatch), self.assertRaises(ValueError):
                self.edit["approved"]["pv"] = self.approval | mismatch
                self.plan()

    def test_outside_source_or_crop(self):
        for bad in (dict(first=-1), dict(last=7000), dict(rect=[12, 0, 1920, 1080])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.edit["shots"] = [self.shot | bad]
                self.plan()

    def test_ai_or_composite_requires_evidence(self):
        self.approval["skin"] = "无角色"
        for kind in ("ai", "composite"):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "补镜"):
                self.source["kind"] = kind
                self.plan()
        self.approval["evidence"] = "results/补镜审核.md"
        self.assertEqual(self.plan()["frames"], 70)

    def test_only_justified_fx_may_change_speed(self):
        self.shot.update(kind="fx", title="光效", frames=35)
        with self.assertRaises(ValueError):
            self.plan()
        self.shot["reason"] = "仅压缩闪光持续时间"
        plan = self.plan()
        self.assertFalse(plan["shots"][0]["natural"])
        self.assertEqual(plan["shots"][0]["indices"], list(range(6371, 6406)))
        self.assertTrue(plan["warnings"])

    def test_music_splice_needs_mix_and_restarts_original_clock(self):
        self.edit["music"].append(dict(frame=30, song_s=56))
        self.edit["beats"][0]["song_s"] = 56
        with self.assertRaisesRegex(ValueError, "mix"):
            self.plan()
        self.edit["mix"] = "exports/混音.flac"
        plan = self.plan()
        self.assertEqual((plan["audio"], plan["audio_in_s"]), ("exports/混音.flac", 0))
        self.assertAlmostEqual(plan["times"][29], 12 + 29 / 60)
        self.assertEqual(plan["times"][30], 56)
        self.assertAlmostEqual(plan["times"][-1], 56 + 39 / 60)
        self.edit["beats"][0]["song_s"] = 12.5
        with self.assertRaisesRegex(ValueError, "落脚"):
            self.plan()

    def test_music_spans_and_hits_must_be_in_bounds(self):
        self.edit["mix"] = "exports/混音.flac"
        for frame, song_s in ((0, 50), (70, 50), (45, -1), (45, 89.9)):
            with self.subTest(frame=frame, song_s=song_s), self.assertRaises(ValueError):
                self.edit["music"] = [dict(frame=0, song_s=12), dict(frame=frame, song_s=song_s)]
                self.plan()
        self.edit["music"] = [dict(frame=0, song_s=12)]
        for frame, song_s in ((-1, 12), (70, 13.15), (30, 12.55), (30, -1)):
            with self.subTest(frame=frame, song_s=song_s), self.assertRaises(ValueError):
                self.edit["beats"] = [dict(frame=frame, song_s=song_s, event="落脚")]
                self.plan()

    def test_one_frame_tolerance_must_not_extend_source(self):
        self.media["song"]["duration_s"] = 1
        self.shot["last"] = 6400
        self.edit["music"] = [dict(frame=0, song_s=0)]
        self.edit["beats"] = [dict(frame=59, song_s=1, event="末帧")]
        with self.assertRaises(ValueError):
            self.plan()
        self.edit["beats"][0]["song_s"] = 58 / 60
        self.assertEqual(self.plan()["warnings"], [])

    def test_ledger_roundtrip_detects_changed_missing_or_extra_frames(self):
        self.edit["shots"].append(self.shot | dict(first=6410, last=6411))
        plan = self.plan()
        with tempfile.TemporaryDirectory() as folder:
            ledger = Path(folder) / "逐帧来源.csv"
            write_ledger(ledger, plan)
            check_ledger(ledger, plan)
            lines = ledger.read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual(len(lines), 75)
            self.assertEqual(lines[71], "70,1.166667,2,日陨之前.mp4,6410,213.666667,13.166667")
            for bad in (lines[:-1], lines + lines[-1:], lines[:2] + lines[1:2] + lines[3:]):
                with self.subTest(rows=len(bad)), self.assertRaises(ValueError):
                    ledger.write_text("\n".join(bad), encoding="utf-8-sig")
                    check_ledger(ledger, plan)
