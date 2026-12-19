"""V3.15 shot direction, explicit route selection and representative takes.

Only a task's bound snapshot enables these checks. A plan describes artistic
decisions and dependencies, never whether an actual take looks right.
"""
from __future__ import annotations

from copy import deepcopy

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


FIELDS = "intensity focus camera_reason route route_reason risk pilot"
RISKS = ("simple", "body", "interaction", "camera", "effect")
ROUTES = ("FL2VA", "Ref2VA", "External")
ACCENTS = ("D", "E")


def enabled(snapshot):
    config = snapshot.get("natural_direction")
    return isinstance(config, dict) and config.get("schema") == "tv-natural/1"


def pending():
    """Do not guess motion, pick a renderer, or approve an imported shot."""
    return dict.fromkeys([*FIELDS.split(), "justification"], "")


def _direction(sid, decision):
    label = f"{sid} direction"
    tv.described(decision, FIELDS, label)
    tv.require(decision["intensity"] in ("A", "B", "C", *ACCENTS), f"{label}.intensity 需选 A 至 E")
    tv.require(decision["risk"] in RISKS, f"{label}.risk 需选 {'、'.join(RISKS)}")
    tv.require(decision["route"] in ROUTES, f"{label}.route 需选 {'、'.join(ROUTES)}")
    tv.require(type(decision.get("weight_bearing", False)) is bool, f"{label}.weight_bearing 应为布尔值")
    if decision.get("weight_bearing"):
        tv.require(decision["risk"] != "simple", f"{sid} 承重镜不能作为基础镜放行")
    reasons = ["focus", "camera_reason", "route_reason"]
    if decision["intensity"] in ACCENTS:
        tv.require(decision["risk"] != "simple", f"{sid} D/E 镜须列明具体风险，不能选 simple")
        tv.described(decision, "justification", label)
        reasons.append("justification")
    for key in reasons:
        tv.require(decision[key].strip().lower() not in ("待定", "待选", "待补", "todo", "tbd", "-"),
                   f"{label}.{key} 仍未确定")


def choose_route(shot, direction):
    """Return a working copy of a draft shot. Reference media still need actual paths."""
    sid = shot["id"]
    _direction(sid, direction)
    mode = direction["route"]
    tv.require("engine" not in shot or isinstance(shot["engine"], dict) and shot["engine"].get("mode") == mode,
               f"{sid} 已有不同的摄影输入，请另存并复核换路线后的素材")
    row = deepcopy(dict(shot, direction=direction))
    end = shot["use"][1]
    if mode == "External":
        row.setdefault("engine", dict(mode=mode))
        row.setdefault("frames", end)
        row.setdefault("source", f"inputs/{sid}/source.mp4")
    else:
        tv.require(end <= 362, f"{sid} 超过 H3 源格上限，请拆拍合成或选 External")
        minimum = 56 if mode == "FL2VA" else 124
        row.setdefault("frames", next(n for n in range(minimum, 363, 17) if n >= end))
        row.setdefault("engine", dict(mode=mode, sampler="standard", steps=20))
        if mode == "FL2VA":
            row.setdefault("first", f"inputs/{sid}/00.png")
    return row


def validate(board):
    """Each risk and route has one self-representing pilot. Simple shots may share the lead."""
    tv.described(board, "pilot", "工作板")
    tv.require(isinstance(board.get("shots"), list) and board["shots"], "请先提供镜头表")
    lead = board["pilot"]
    decisions, groups = {}, {}
    for shot in board["shots"]:
        tv.described(shot, "id", "镜号")
        sid, d = shot["id"], shot.get("direction")
        tv.require(sid not in decisions, f"重复镜号 {sid}")
        _direction(sid, d)
        tv.require(isinstance(shot.get("engine"), dict) and shot["engine"].get("mode") == d["route"],
                   f"{sid} direction.route 与实际 engine.mode 不一致")
        decisions[sid] = d
        key = (d["risk"], d["route"])
        pilot = groups.setdefault(key, d["pilot"])
        tv.require(d["pilot"] == pilot, f"{sid} 同类同路线镜头应共用代表试拍 {pilot}")
    tv.require(lead in decisions and decisions[lead]["pilot"] == lead, "主试拍须在板内且代表自身")
    for sid, d in decisions.items():
        pilot = d["pilot"]
        rep = decisions.get(pilot)
        tv.require(rep and rep["pilot"] == pilot, f"{sid} 代表试拍 {pilot} 缺失或未代表自身")
        if d["risk"] == "simple" and pilot == lead:
            continue
        tv.require((rep["risk"], rep["route"]) == (d["risk"], d["route"]),
                   f"{sid} 代表试拍 {pilot} 应与本镜风险类别及制作路线相同")
        if d["intensity"] in ACCENTS:
            tv.require(rep["intensity"] in ACCENTS, f"{sid} 需要 D/E 强度的代表试拍")


def pilots(board):
    """Return the main pilot first, then group pilots in editorial order on a validated board."""
    lead = board["pilot"]
    return [lead, *(s["id"] for s in board["shots"]
                    if s["id"] != lead and s["direction"]["pilot"] == s["id"])]


def dependencies(board, shot_id):
    """Return prior selections needed to shoot this shot on a validated board."""
    lead = board["pilot"]
    if shot_id == lead:
        return []
    for shot in board["shots"]:
        if shot["id"] == shot_id:
            rep = shot["direction"]["pilot"]
            return [lead] if rep in (lead, shot_id) else [lead, rep]
    raise ValueError(f"试拍计划没有镜头 {shot_id}")
