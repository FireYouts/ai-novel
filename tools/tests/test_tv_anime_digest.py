"""The V3.5 presentation layer cannot change a plan, a take or its review state."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from tools import tv_anime as tv, tv_anime_digest as digest
from tools import tv_anime_director as director, tv_anime_finish as finish


class DigestTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.snapshot = self.root / "workflow.snapshot.json"
        tv.WRITE(self.snapshot, {"review_output": "compact"})

    def director(self, argv, data):
        with (patch("sys.argv", ["director"] + argv), patch.object(tv, "project", return_value=self.root),
              patch.object(director, "dispatch", return_value=data) as dispatch,
              redirect_stdout(io.StringIO()) as out):
            self.assertIs(director.main(cli=True), data)
            dispatch.assert_called_once()
            return json.loads(out.getvalue())

    def test_defaults_and_pending_work(self):
        error = dict(id="S03", latest="v003", next="diagnose", failure={"reason": "缺声轨"})
        retry = dict(id="S02", latest="v001", next="retake", reason="第 7 帧漏画")
        pending = dict(id="S04", latest="v002", next="pack", selection_issue="原画已修改")
        chosen = dict(id="S01", latest="v002", selected="v002", next="selected")
        data = dict(shots=[chosen, retry, error, pending], ready_to_cut=False,
                    acting=dict(status="stale", changed=["audio"]), cut_issue="片长不符")
        cmd = ["next", "demo"]
        brief = self.director(cmd, data)
        self.assertEqual(brief["shots"], [retry, error, pending])
        self.assertEqual(brief["selected"], {"S01": "v002"})
        for key in ("ready_to_cut", "acting", "cut_issue"):
            self.assertEqual(brief[key], data[key])
        self.assertEqual(self.director(cmd + ["--full"], data), data)
        tv.WRITE(self.snapshot, {"version": 3})
        self.assertEqual(self.director(cmd, data), data)
        self.assertEqual(self.director(cmd + ["--compact"], data), brief)
        self.snapshot.unlink()
        self.assertEqual(self.director(cmd, data), data)

    def test_retake_preview_only(self):
        parent = dict(verdict="repair", repair="右眼错位", use=[4, 28], evidence=[dict(frame=17)])
        data = dict(preview=True, plan=dict(id="S01", parent="v001", parent_review=parent, purpose="repair",
                                          change="改动引导", keep="保留动作", changed={"guides": [1, 2]}))
        cmd = ["retake", "demo", "S01", "v001", "--change", "改动引导", "--keep", "保留动作"]
        brief = self.director(cmd, data)
        self.assertEqual(brief["changed"], ["guides"])
        self.assertEqual(brief["parent_review"]["repair"], parent["repair"])
        self.assertEqual(brief["parent_review"]["use"], [4, 28])
        self.assertEqual(brief["parent_review"]["evidence_frames"], [17])
        done = dict(take="v002", next="pack", plan="revisions/retake/S01/v001/plan.json")
        self.assertEqual(self.director(cmd + ["--run", "--compact"], done), done)

    def test_compare_points_to_existing_report(self):
        side = dict(source="movie.mp4", use=[1, 20], shown=[3, 20], audio_track=1, anchor=5,
                    evidence=[dict(frame=11)], diagnostic=dict(peaks=[dict(frame=8, delta=5)]))
        report = dict(left=side, right=dict(side, audio_track=2), video="compare.mp4", report="compare.json",
                      anchor_in_preview=2, alignment="锚点", note="分轨")
        brief = self.director(["compare", "demo", "S02", "v001", "v002"], report)
        self.assertEqual(brief["report"], "compare.json")
        self.assertEqual(brief["right"]["shown"], [3, 20])
        self.assertEqual(brief["right"]["audio_track"], 2)
        self.assertEqual(brief["left"]["evidence_frames"], [11])
        self.assertEqual(brief["left"]["peaks"], side["diagnostic"]["peaks"])

    def test_alternative_to_passed_review_needs_no_repair(self):
        plan = dict(id="S01", parent="v001", purpose="alternative", change="wind", keep="turn",
                    changed={"prompt": {}}, parent_review=dict(verdict="pass", use=[0, 2],
                                                               evidence=[dict(frame=1)]))
        parent = digest.retake_summary({"plan": plan})["parent_review"]
        self.assertEqual(parent["verdict"], "pass")
        self.assertEqual(parent["evidence_frames"], [1])
        self.assertNotIn("repair", parent)

    def test_finish_full_graph_is_retained(self):
        group = dict(cells=[dict(span=[2, 19], frame=4, eyes="open")], model="qwen",
                     guard=True, prompt="图像提示", graph={"node": "x"*1200})
        original = dict(plan=dict(groups=[group], holds=[3, 4], cuts=[0], frames=22))
        (self.root/"drafts").mkdir()
        tv.WRITE(self.root/"drafts/board.json", {})

        def run(*options):
            with (patch("sys.argv", ["finish", "plan", "demo", *options]),
                  patch.object(tv, "project", return_value=self.root), patch.object(tv, "check"),
                  patch.object(tv, "edl"), patch.object(finish, "basis", return_value=(original, None)),
                  patch.object(tv.tasks, "edit_lock"), redirect_stdout(io.StringIO()) as out):
                self.assertEqual(finish.main(), 0)
                return json.loads(out.getvalue())

        brief = run()
        self.assertEqual(brief["plan"]["groups"], [dict(group=1, cells=group["cells"], model="qwen", guard=True)])
        self.assertEqual(run("--full"), original)
        self.assertIn("graph", original["plan"]["groups"][0])
        self.assertLess(len(json.dumps(brief)), len(json.dumps(original)))
