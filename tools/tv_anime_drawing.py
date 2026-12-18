"""Derive shot-specific drawing tasks from camera decisions, before images exist."""
from __future__ import annotations

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def _sentences(*pieces):
    return "。".join(str(p).strip().rstrip("。") for p in pieces if p and str(p).strip()) + "。"


def drawing_list(data, board, plan):
    """One still per selected moment, keeping timing and media labels out of the prompt."""
    look = board["look"]
    style = _sentences(board["style"], look["line"], look["palette"], look["shadow"])
    definitions = {}
    for asset in data.get("assets", []):
        tv.described(asset, "id kind", "作画设定")
        tv.require(asset["id"] not in definitions, "作画设定编号重复")
        definitions[asset["id"]] = asset
    jobs, moments = [], []
    by_shot = {s["id"]: s for s in board["shots"]}
    needed = {}
    for s in plan["shots"]:
        for idx in s["assets"]:
            needed.setdefault(idx, []).append(s["id"])
    for idx, ids in needed.items():
        item = definitions.get(idx)
        if item is None:
            jobs.append(dict(id=idx, shots=ids, missing="先明确本镜可见的形状、状态与尺度"))
            continue
        kind = item["kind"]
        directions = {
            "character": item.get("limited") or "同一人物正、侧、背全身，脚底同线、等高、同服装，发缝、饰品和袖口可对应",
            "scene": "先定地平线和固定物，按机位画需要的方向。空景保留动作空间",
            "prop": "同一物件的轮廓、材质、抓握位置和本片需要的状态变化",
            "effect": "分清效果的前后层、遮挡范围和光源",
            "style": "用实际景别试线色与明暗，核对角色和背景的融合",
        }
        tv.require(kind in directions, f"{idx} 未知设定种类")
        job = dict(id=idx, shots=ids, kind=kind,
                   cameras=list(dict.fromkeys(s["camera"] for s in plan["shots"] if s["id"] in ids)))
        if item.get("design"):
            job["prompt"] = _sentences(style, item["design"], directions[kind], item.get("scale"))
        else:
            job["reuse_or_design"] = "沿用已选图，需重画时填写该项 design，注明身份或物件特征"
        jobs.append(job)
    for row in plan["shots"]:
        sid = row["id"]
        raw = by_shot[sid]
        ref = [dict(id=i, kind=definitions.get(i, {}).get("kind"),
                    file=definitions.get(i, {}).get("file")) for i in row["assets"]]
        drawings = []
        for pose in row["poses"]:
            prompt = _sentences(style, look["light"], raw["layout"], raw.get("camera"),
                                *(definitions.get(i, {}).get("design") for i in row["assets"]),
                                pose["pose"], pose.get("contact"),
                                "只画这一刻的单幅画面，保持镜内人数、轴线和遮挡关系，无分格、文字或编号")
            drawings.append(dict(frame=pose["frame"], source_frame=pose["source_frame"],
                                 edit_frame=pose["edit_frame"], prompt=prompt))
        moments.append(dict(id=sid, pilot=sid == board["pilot"], canvas=tv.shot_canvas(board, raw),
                            refs=ref, roles={k: v["use"] for k,v in raw["refs"].items()},
                            stills=drawings, motion=dict(start=raw["start"], action=raw["action"],
                                end=raw["end"], camera=row["camera"], sound=raw["soundscape"],
                                method=raw["engine"]["mode"])))
    return dict(assets=jobs, shots=moments, note="按镜核对画面后再选用。路径可为计划位置。本清单未生成图或提交推理。")


def screenplay(report):
    """Clean text export from the checked beats, independent of the camera sheet."""
    out = []
    for beat in report["script"]["beats"]:
        a,b = beat["range"]
        out.extend([f"## {beat['id']}　{a/tv.FPS:.2f}–{b/tv.FPS:.2f} 秒", "",
                    _sentences(beat["cause"], beat["action"], beat["result"]), ""])
        if beat.get("sound"):
            out.extend(["声音　" + beat["sound"], ""])
        for line in beat["lines"]:
            out.extend([f"{line['speaker']}（{line['reading']}）　{line['text']}", ""])
        if beat["hold"]:
            out.extend([f"留 {beat['hold']/tv.FPS:.2f} 秒给反应。", ""])
    return "\n".join(out)
