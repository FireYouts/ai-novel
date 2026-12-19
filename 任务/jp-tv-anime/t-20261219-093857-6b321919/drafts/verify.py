"""Offline replay against a disposable, real V3.17 production task."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

task = Path(__file__).resolve().parents[1]
repo = task.parents[2]
sys.path.insert(0, str(repo))
from tools import novel_tasks as tasks, tv_anime as tv, tv_anime_plan as plan
from tools import tv_anime_directing as directing, tv_anime_sage as sage

versions = task / "drafts/sage"
evolution = versions / "v001/native"
assert sage.load(evolution / "round-01/next_rules.json") == sage.load(evolution / "round-02/rules.json")
assert len(sage.load(evolution / "round-02/rules.json")) == 5
assert sage.load(versions / "v002/native/cluster_summary.json")["cluster_count"] == 2
for version in ("v004", "v005", "v007", "v008", "v009", "v010", "v011", "v012", "v013"):
    folder = versions / version
    meta = sage.load(folder / "source.json")
    assert all(sage.digest(sage.read(task / f)) == sha for f, sha in meta["inputs"].items())
    assert meta["sha256"] == sage.digest(sage.read(folder / "导演建议.md"))
    index = sage.load(folder / "index.json")
    routes = sage.load(folder / "native/routing.json")["routing"]
    for group in sage.load(folder / "native/attribution.json"):
        ids = routes[str(group["group_id"])]
        rules = {r for i in index if i["scenario_id"] in ids for r in i.get("rules", [i.get("rule")])}
        assert all(a["rule_id"] in rules for a in group["adopted_rules"])
    if version in ("v010", "v012", "v013"):
        _, problems = sage.report(folder / "native", sage.read(task / sage.WORKING), index)
        assert meta["problems"] == problems
print("SAGE: two rounds, five rules, two package labels, nine inference traces verified")
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    scene = home / "scenarios/jp-tv-anime"
    scene.mkdir(parents=True)
    shutil.copyfile(repo / "scenarios/jp-tv-anime/workflow.json", scene / "workflow.json")
    with patch.multiple(tasks, ROOT=home, TASK_ROOT=home/"任务", SCENE_ROOT=scene.parent):
        with redirect_stdout(io.StringIO()) as stdout:
            tasks.new_task(SimpleNamespace(scene=tv.SCENE, title="三镜演出接入验证", goal="", work_id=None))
        ident = json.loads(stdout.getvalue())["id"]
        root = tv.project(ident)
        shutil.copytree(task / "inputs", root / "inputs")
        plan.start(root, "script", script="inputs/漫剧剧本.md")
        with redirect_stdout(io.StringIO()):
            tasks.update_step(SimpleNamespace(task=ident, id="intake", status="completed",
                                              output="brief.md", note=None))
        shutil.copytree(task / "drafts/剧集", root / "drafts/剧集")
        shutil.copyfile(task / "drafts/directing.json", root / "drafts/directing.json")
        raw = plan.inspect(root, "storyboard")
        assert raw["frames"] == 218 and len(raw["shots"]) == 3 and len(raw["speech"]) == 1
        shutil.copytree(versions, root / "drafts/sage")
        sage.select_run(root, "v012")
        selected = plan.inspect(root, "storyboard")
        assert selected["sage"]["folder"] == "drafts/sage/v012"
        assert selected["speech"] == raw["speech"] and selected["shots"] == raw["shots"]
        exported = (root / plan.sheet(root, "storyboard")["plan"]).parent
        assert sage.read(exported / "导演建议.md") == selected["sage"]["advice"]
        assert sage.read(exported / "导演分镜.md") == directing.notes(raw["directing"])
        assert sage.read(exported / "导演分镜.md") == sage.read(task / "results/导演分镜表.md")
        sage.selection(root)
        assert plan.inspect(root, "storyboard") == raw
        print("V3.17: 3 shots, 218 frames, 1 OS line, selection/export/withdraw verified")
