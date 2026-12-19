"""V3.16 editorial decisions. Read existing timings, never generate or approve a performance."""
from __future__ import annotations

from . import core as tv


FILE = "drafts/directing.json"
SCHEMA = "tv-directing/1"
METHODS = {"hold": "留画", "camera": "单图摄影", "local": "局部表演", "action": "连续作画"}


def duration(shot):
    if "use" in shot:
        a, b = shot["use"]
        return b - a
    return shot["end"] - shot["start"]


def outline(shots):
    """An empty worksheet, including valid local time bounds only."""
    return dict(schema=SCHEMA, look=dict(line="", light="", simplify=""),
                scenes=[dict(through=shots[-1]["id"], change="", omit="", color="")],
                shots=[dict(id=s["id"], frames=duration(s), focus="", method="", fixed=[],
                            moving=[], beats=[[0, ""]], cut="", sound="") for s in shots])


def validate(data, shots):
    tv.require(isinstance(data, dict) and data.get("schema") == SCHEMA, f"{FILE} 需要 {SCHEMA}")
    tv.described(data.get("look"), "line light simplify", "线与影、光源、细节取舍")
    ids = [s["id"] for s in shots]
    scenes = data.get("scenes")
    tv.require(ids and len(ids) == len(set(ids)) and isinstance(scenes, list) and scenes,
               "请按非重复镜号排场次")
    cursor = 0
    for part in scenes:
        tv.described(part, "through change omit color", "场次变化、省略与色调")
        tv.require(part["through"] in ids[cursor:], "场次止镜必须依次向后")
        cursor = ids.index(part["through"]) + 1
    tv.require(cursor == len(ids), "场次未覆盖末镜")
    rows = data.get("shots")
    tv.require(isinstance(rows, list) and len(rows) == len(ids), "演出表与分镜数量不符")
    for source, row in zip(shots, rows, strict=True):
        sid, n = source["id"], duration(source)
        tv.described(row, "id focus method cut sound", sid + " 注意点、做法、切点与声音")
        tv.require(row["id"] == sid and type(row.get("frames")) is int and row["frames"] == n,
                   f"{sid} 演出表镜序或镜长变化，请按剪辑段重排")
        method = row["method"]
        tv.require(method in METHODS, f"{sid} method 从 {list(METHODS)} 选")
        for name in ("fixed", "moving"):
            values = row.get(name)
            tv.require(isinstance(values, list) and all(isinstance(v, str) and v.strip() for v in values),
                       f"{sid} {name} 请列具体部位")
        fixed, moving = ({v.strip() for v in row[key]} for key in ("fixed", "moving"))
        tv.require(fixed and not fixed.intersection(moving), f"{sid} 缺稳定参照或动静冲突")
        tv.require(bool(moving) == (method in ("local", "action")),
                   f"{sid} 留画和单图摄影无画内表演，局部或连续作画须明确运动部位")
        if method == "camera":
            tv.described(row, "reveal", sid + " 运镜终点带来的新信息")
        if method == "action":
            tv.described(row, "why", sid + " 必须亲眼看到的过程")
        beats = row.get("beats")
        tv.require(isinstance(beats, list) and len(beats) >= (1 if method == "hold" else 2),
                   f"{sid} 缺读图时点或运动前后状态")
        last = -1
        for pair in beats:
            tv.require(isinstance(pair, list) and len(pair) == 2 and type(pair[0]) is int
                       and last < pair[0] < n and (last >= 0 or pair[0] == 0)
                       and isinstance(pair[1], str) and pair[1].strip(),
                       f"{sid} beats 从镜内 0 起按 [格,画面或声音变化] 递增，须小于 {n}")
            last = pair[0]
    return data


def read(root, shots):
    path = tv.asset(root, FILE)
    tv.require(path.is_file(), f"缺 {FILE}，请先生成导演空表并填写逐镜演出")
    return validate(tv.READ(path), shots)


def notes(data):
    lines = ["# 导演分镜表", "", "每镜从 0 计格，按剪辑段 24 fps。", ""]
    look = data["look"]
    lines += [look["line"], "", look["light"], "", look["simplify"], ""]
    scenes = iter(data["scenes"])
    scene = None
    for row in data["shots"]:
        sid = row["id"]
        if scene is None:
            scene = next(scenes)
            lines += [f"## {sid} 至 {scene['through']}　{scene['change']}", "",
                      scene["omit"], "", scene["color"], ""]
        lines += [f"### {sid}　{METHODS[row['method']]} · {row['frames']} 格", "", row["focus"], "",
                  "保持　" + "、".join(row["fixed"]), "",
                  "画内变化　" + ("、".join(row["moving"]) or "无"), ""]
        lines += [f"- F{f}　{what}" for f, what in row["beats"]]
        lines += ["", row["sound"], "", row["cut"], ""]
        for key in ("reveal", "why"):
            if row.get(key):
                lines += [row[key], ""]
        if sid == scene["through"]:
            scene = None
    return "\n".join(lines)
