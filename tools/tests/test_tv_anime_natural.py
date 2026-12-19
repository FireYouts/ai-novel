"""Regressions from 钓一条就走. All playback attestations below are test fixtures."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

from PIL import Image

from tools import tv_anime as tv, tv_anime_natural as natural, tv_anime_director as director
from tools.tests.test_tv_anime import ffmpeg


def planned_shot():
    return dict(id="S40", frames=56, use=[0, 52], description="Follow the blade.",
                engine={"mode": "FL2VA"}, first="air.png",
                guides=[dict(frame=35, file="contact.png"), dict(frame=48, file="steady.png")],
                direction=dict(risk="body", intensity="D", route="FL2VA", focus="锚接住落脚",
                               pilot="S40", camera_reason="贴浪跟抬", route_reason="时点引导",
                               justification="落地缓冲"),
                blocking=dict(approved=True, silhouette="双人错开", camera_match="贴浪平移",
                              joints="髋膝可读", support="两脚着刃", recovery="屈膝后回稳",
                              previz_match="分两次落脚", art_prompt="Knees bend.", pose_choice="错步替代并蹲",
                              events=[dict(frame=i, file=f, action=a) for i, f, a in
                                      [(0, "air.png", "提索"), (35, "contact.png", "缓冲"),
                                       (48, "steady.png", "回稳")]]))


def playback(span):
    return dict(method="fixture", speed=1, range=span, continuous=True, observation="fixture")


class NaturalDirectionTests(unittest.TestCase):
    def setUp(self):
        self.shot = planned_shot()
        self.files = {f: f for f in ("air.png", "contact.png", "steady.png")}
        self.root = Path(".")

    def test_s40_prompt_amplification_needs_review_even_when_every_shoe_is_visible(self):
        s = self.shot
        s["blocking"]["art_prompt"] = "much wider camera, women drop into a deep crouch"
        with self.assertRaisesRegex(ValueError, "amplitude_check"):
            natural.blocking(self.root, s, self.files)
        s["blocking"]["art_prompt"] = "Slight bend, then rise"
        del s["blocking"]["joints"]
        with self.assertRaisesRegex(ValueError, "joints"):
            natural.blocking(self.root, s, self.files)

    def test_s40_refs_or_duplicate_files_do_not_control_timed_poses(self):
        s = self.shot
        self.assertEqual(len(natural.blocking(self.root, s, self.files)["events"]), 3)
        self.files["steady.png"] = "contact.png"
        with self.assertRaisesRegex(ValueError, "独立"):
            natural.blocking(self.root, s, self.files)
        s["refs"] = {"action": {"file": s["guides"].pop()["file"]}}
        with self.assertRaisesRegex(ValueError, "F48"):
            natural.blocking(self.root, s, self.files)
        s["blocking"]["events"].pop()
        with self.assertRaisesRegex(ValueError, "回稳"):
            natural.blocking(self.root, s, self.files)

    def test_local_hand_fix_cannot_hide_original_deep_crouch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [dict(file="contact.png", prompt="Fix the glove", refs=["first.png"]),
                    dict(file="first.png", prompt="deep crouch", refs=["other.png"])]
            (root/"log.json").write_text(json.dumps(rows), encoding="utf-8")
            self.shot["blocking"]["prompt_log"] = "log.json"
            with self.assertRaisesRegex(ValueError, "deep crouch"):
                natural.blocking(root, self.shot, self.files)

    def test_ref2va_requires_real_decoded_reference_frames(self):
        s = self.shot
        s["direction"]["route"] = "Ref2VA"
        s["ref_videos"] = ["trial.mp4"]
        for event in s["blocking"]["events"]:
            event["file"] = "trial.mp4"
        args = (self.root, s, {"trial.mp4": "video"}, {"video_1": {"used_frames": 39}})
        with self.assertRaisesRegex(ValueError, "截断"):
            natural.blocking(*args)
        s["blocking"]["events"][-1]["ref_frame"] = 38
        self.assertEqual(natural.blocking(*args)["video_limits"], {"trial.mp4": 39})

    def test_missing_return_phase_or_retimed_event(self):
        s = self.shot
        data = dict(playback=playback(s["use"]), supervision=dict(drawing="a", motion="b", direction="c"),
                    evidence=[dict(frame=i) for i in (0, 35)])
        with self.assertRaisesRegex(ValueError, "F48"):
            natural.take_check(s, data, {})
        data["evidence"].append(dict(frame=48))
        natural.take_check(s, data, {})
        order = list(range(52))
        order[48] = 47
        with self.assertRaisesRegex(ValueError, "F48"):
            natural.cut_timing({"cut_plan": {"exposures": {"S40": order}}}, [s])

    def test_s07_planned_cut_and_s08_jump_need_different_evidence(self):
        s = self.shot
        s.update(id="S07", use=[2, 22], blocking={})
        s["direction"].update(cuts=[10], cut_reason="泡心匹配线轮")
        board = dict(shots=[s, dict(s, id="S08", direction={}, use=[0, 52])], edit_frames=72)
        data = natural.film_form(board)
        self.assertEqual(data["internal"], [8])
        data.update(playback=playback([0, 72]), joins_seen=["S08"], sequence_review="fixture",
                    evidence=[dict(frame=8)])
        flags = [dict(id="S08", frame=46, kinds=["possible_cut"])]
        with self.assertRaisesRegex(ValueError, "前后"):
            natural.film_check(board, data, flags)
        data["evidence"].append(dict(frame=7))
        with self.assertRaisesRegex(ValueError, "跳切"):
            natural.film_check(board, data, flags)
        data["motion_review"] = [dict(frames=[46], observation="fixture")]
        natural.film_check(board, data, flags)
        order = list(range(2, 22))
        order[7] = 8
        with self.assertRaisesRegex(ValueError, "计划切点"):
            natural.cut_timing(dict(cut_plan=dict(exposures={"S07": order})), [s])

    def test_s58_long_hold_is_reviewed_against_parent_not_automatically_rejected(self):
        s = self.shot
        s["correction"] = dict(parent="v002", reason="fixed face",
                               windows=[dict(range=[38, 42], cells=[["still.png", 4]])])
        render = dict(mode="cel_correction", frames=56, parent="results/S40/v002",
                      exposures=tv.cels().timeline(s))
        data = natural.take_form(s, render)
        frames = [r["frame"] for r in data["risks"]]
        self.assertIn(42, frames)
        data.update(playback=playback(s["use"]), supervision=dict(drawing="a", motion="b", direction="c"),
                    evidence=[dict(frame=i) for i in (0, 35, 48)], comparison="fixture")
        data["risks"] = []  # Deleting hints from the form must not bypass the decision.
        with self.assertRaisesRegex(ValueError, "摄影表风险"):
            natural.take_check(s, data, render)
        data["risk_review"] = [dict(frames=frames, observation="fixture")]
        natural.take_check(s, data, render)
        with self.assertRaisesRegex(ValueError, "不一致"):
            natural.take_check(s, data, dict(render, mode="FL2VA"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_structural_signoff_rough_and_formal_cut_are_isolated(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tv.WRITE(root/"workflow.snapshot.json", tv.READ(tv.tasks.SCENE_ROOT/tv.SCENE/"workflow.json"))
            board = tv.READ(tv.EXAMPLE_V2)
            s = board["shots"][0]
            board.update(shots=[s], pilot=s["id"], canvas=[96, 64], edit_frames=52, dub=[])
            for key in ("seed", "first", "last", "guides", "poses"):
                s.pop(key, None)
            s.update(frames=52, use=[0, 52], engine={"mode": "External"}, source="source.mp4",
                     description="Test", keys_ok=True, key_review="fixture", lines=[],
                     refs=dict(action=dict(use="fixture")), blocking=planned_shot()["blocking"],
                     direction=dict(planned_shot()["direction"], route="External", pilot=s["id"]))
            for e in s["blocking"]["events"]:
                e.update(file=s["source"])
            ffmpeg("-f", "lavfi", "-i", "color=blue:s=96x64:r=24", "-frames:v", "52",
                   "-c:v", "libx264", str(root/s["source"]))
            tv.check(board)
            folder = Path(tv.shoot(root, board, s)["take"])
            form = tv.READ(folder/"review.json")
            form.update(watched=True, listened=True, verdict="pass",
                        checks=dict.fromkeys(form["checks"], "fixture"),
                        evidence=[dict(frame=f, seen="blue", heard="silence") for f in (0,35,48)])
            tv.WRITE(folder/"review.json", form)
            with self.assertRaisesRegex(ValueError, "原速"):
                tv.selection(root, board, s, folder.name)
            form.update(verdict="rough", return_to="motion", repair="fixture")
            tv.WRITE(folder/"review.json", form)
            self.assertEqual(director.next_steps(root, board)["shots"][0]["next"], "animatic")
            tv.WRITE(folder.parent/"rough.json", tv.selection(root, board, s, folder.name, rough=True))
            with self.assertRaisesRegex(ValueError, "未选片"):
                tv.cut(root, board)
            rough = Path(tv.cut(root, board, rough=True)["candidate"]).parent
            with self.assertRaisesRegex(ValueError, "试剪版"):
                tv.verify(root, board, rough.name)
            form.update(verdict="pass", return_to="", repair="", playback=playback([0,52]),
                        supervision=dict.fromkeys(form["supervision"], "fixture"))
            tv.WRITE(folder/"review.json", form)
            tv.WRITE(folder.parent/"selected.json", tv.selection(root, board, s, folder.name))
            final = Path(tv.cut(root, board)["candidate"]).parent
            review = tv.READ(final/"review.json")
            review.update(watched=True, listened=True, checks=dict.fromkeys(review["checks"], "fixture"),
                          verdict="pass", sequence_review="fixture", evidence=form["evidence"])
            tv.WRITE(final/"review.json", review)
            with self.assertRaisesRegex(ValueError, "原速"):
                tv.verify(root, board, final.name)
            review["playback"] = playback([0,52])
            tv.WRITE(final/"review.json", review)
            self.assertEqual(tv.verify(root, board, final.name)["film"], "exports/v002/film.mp4")
            self.assertFalse((rough/"delivery.json").exists())

    def test_pilot_dependency_blocks_real_shoot(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tv.WRITE(root/"workflow.snapshot.json", tv.READ(tv.tasks.SCENE_ROOT/tv.SCENE/"workflow.json"))
            for i, name in enumerate(self.files):
                Image.new("RGB", (96,64), (i,0,0)).save(root/name)
            s = self.shot
            s.update(key_review="fixture", keys_ok=True, refs={}, soundscape="silence", seed=42)
            rep = dict(s, id="S39", direction=dict(s["direction"], pilot="S39"))
            lead = dict(s, id="S50", direction=dict(s["direction"], pilot="S50", risk="interaction"))
            s["direction"].update(pilot="S39")
            board = dict(pilot="S50", shots=[s,rep,lead], canvas=[96,64], look={}, style=tv.STYLE)
            with self.assertRaisesRegex(ValueError, "S50 未选片"):
                tv.shoot(root, board, s)
            self.assertEqual(natural.outside_pilots(board, [s]), ["S39","S50"])
            self.assertFalse((root/"results").exists())
