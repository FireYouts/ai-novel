"""Presentation-only summaries for TV director and finish commands."""
import json

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def add_options(parser):
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compact", dest="review_output", action="store_const", const="compact",
                      help="只返回定位信息和复核入口，不替代实际审片")
    mode.add_argument("--full", dest="review_output", action="store_const", const="full",
                      help="输出原有完整 JSON")


def compact(root, override):
    if override is not None:
        return override == "compact"
    snapshot = tv.asset(root, "workflow.snapshot.json")
    return snapshot.is_file() and tv.READ(snapshot).get("review_output") == "compact"


def next_summary(result):
    # Only fold unequivocally selected shots. Never truncate diagnostics or omit
    # a pending shot, stale selection, rejected review or failure.
    selected, pending = {}, []
    for shot in result["shots"]:
        if (shot["next"] == "selected" and shot.get("selected") == shot["latest"]
                and shot.keys() == {"id", "next", "selected", "latest"}):
            selected[shot["id"]] = shot["selected"]
        else:
            pending.append(shot)
    return dict(result, shots=pending, selected=selected, details="next --full")


def plan_summary(result):
    plan = result["plan"]
    groups = []
    for i, group in enumerate(plan["groups"], 1):
        # Retain the exact spans, reference frames, eye states, guard settings
        # and replacement provenance. Do not echo ComfyUI graphs or prompts.
        row = {k: v for k, v in group.items() if k not in ("graph", "prompt")}
        groups.append(dict(row, group=i))
    return dict(result, plan=dict(plan, groups=groups), details="drafts/finish.json · plan --full")


def retake_summary(result):
    plan = result["plan"]
    review = plan["parent_review"]
    parent = {k: review[k] for k in ("verdict", "use", "repair") if k in review}
    parent.update(evidence_frames=[item["frame"] for item in review["evidence"]],
                  file=f"results/{plan['id']}/{plan['parent']}/review.json")
    return dict(preview=True, id=plan["id"], parent=plan["parent"], parent_review=parent,
                purpose=plan["purpose"], change=plan["change"], keep=plan["keep"],
                changed=list(plan["changed"]), details="返拍前用相同参数加 --full 查看差异，预览不加 --run")


def compare_summary(result):
    # The complete compare.json already exists. Repeating compare would create
    # another movie, so always point to the saved report.
    summary = {k: result[k] for k in ("video", "report", "alignment", "anchor_in_preview", "note")}
    for side in ("left", "right"):
        data = result[side]
        summary[side] = {k: data[k] for k in ("source", "use", "anchor", "shown", "audio_track")}
        summary[side].update(evidence_frames=[item["frame"] for item in data["evidence"]],
                             peaks=data["diagnostic"]["peaks"])
    return summary


def emit(action, result, brief):
    if not brief:
        tv.tasks.emit(result)
        return
    summarize = {"next": next_summary, "plan": plan_summary, "retake": retake_summary,
                 "compare": compare_summary}
    print(json.dumps(summarize[action](result), ensure_ascii=False, separators=(",", ":")))
