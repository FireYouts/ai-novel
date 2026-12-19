"""在仓库根执行。只读提取旧 S40 的实际投图和提示，再验证维护任务的支点示例。"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from tools import tv_anime as tv, tv_anime_natural as natural, tv_anime_pose as pose


def audit():
    root = tv.project("t-20261218-125013-dbf32f11")
    here = Path(__file__).resolve().parent
    board = tv.READ(root / "drafts/board.json")
    shot = next(s for s in board["shots"] if s["id"] == "S40")
    script = tv.READ(root / "revisions/plan/v004/plan.json")
    plan = next(s for s in script["shots"] if s["id"] == shot["id"])
    assert all(plan[k] == shot[k] for k in ("action", "layout", "camera"))
    prompts = json.loads((root/"drafts/keys/v003/prompts.json").read_text("utf-8-sig"))
    key = next(k for k in prompts if k["selected"] and ["S40", 40] in k["positions"])
    selected = tv.selected(root, board, shot)
    take = root / "results/S40" / selected["version"]
    record = tv.READ(take/"input.json")
    review = tv.READ(take/"review.json")
    source = record["shot"]
    inputs = {0: source["first"], **{g["frame"]: g["file"] for g in source["guides"]}}
    assert inputs[40] == key["file"] and tv.digest(root / inputs[40]) == key["sha256"]
    assert not (source.get("last") or source.get("ref_videos"))
    linked = natural.prompt_history(root, "drafts/keys/v003/prompts.json", [inputs[40]])
    source_terms = {k: natural.AMPLIFICATION.findall(r["prompt"]) for k,r in linked.items()
                    if natural.AMPLIFICATION.search(r["prompt"])}
    terms = sorted({term for group in source_terms.values() for term in group})
    assert set(terms) >= {"deep crouch", "much wider camera"}
    spec = tv.READ(here / "S40-支撑设计.json")
    assert shot["use"] == [0, spec["frames"]]
    report = pose.analyze(spec)
    assert not report["issues"]
    failed = {}
    # No invented playback or art approvals. Directly compare obligations with the archive.
    for tag, doc, interval in [("take", review, source["use"]),
                               ("cut", tv.READ(root / "exports/v002/review.json"), [0, 3375])]:
        try:
            natural.check_playback(doc, interval)
        except ValueError as exc:
            failed[tag] = str(exc)
    assert set(failed) == {"take", "cut"}
    missing = [f for f, _ in spec["events"] if f not in inputs]
    assert missing == [30, 35, 48]
    actors = {}
    for k, actor in report["actors"].items():
        timeline = actor["timeline"]
        lock = next(i for i, row in enumerate(timeline) if row["support_span_x"])
        lowest = actor["lowest_center"]
        recovery = timeline[lowest]["hip"][1] - timeline[48]["hip"][1]
        assert recovery > 0 and all(row["center_gap_x"] == 0 for row in timeline[lock:])
        actors[k] = dict(contact=lock, lowest_hip=lowest, recovered_by_F48_px=recovery,
                         center=actor["center_source"])
    assert [a["contact"] for a in actors.values()] == [30, 35]
    return dict(task=root.name, version=selected["version"], plan_action=plan["action"],
                plan_camera=plan["camera"], source_inputs=inputs, flagged_phrases=source_terms,
                missing_under_proposed_timing=missing, evidence_gaps=failed,
                test_only=dict(pose_signature=report["spec_signature"], frames=spec["frames"],
                               geometry_issues=report["issues"], actors=actors,
                               preview_sha256=tv.digest(here / "S40-侧视支撑检查.mp4")),
                limit="对照示例只计算等长腿段、相对支撑和髋高度。没有把示例或旧版视为新片审片通过。")


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
