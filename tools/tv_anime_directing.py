"""V3.16 editorial decisions. Read existing timings, never generate or approve a performance."""
from __future__ import annotations

import argparse
import json
import sys

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


FILE = "drafts/directing.json"
SCHEMA = "tv-directing/1"
METHODS = {"hold": "留画", "camera": "单图摄影", "local": "局部表演", "action": "连续作画"}


def enabled(root):
    path = tv.asset(root, "workflow.snapshot.json")
    if not path.is_file():
        return False
    config = tv.READ(path).get("natural_direction", {}).get("directing")
    if config is None:
        return False
    tv.require(isinstance(config, dict) and config.get("schema") == SCHEMA, "不支持的分镜演出版本")
    return True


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
    tv.require(path.is_file(), f"缺 {FILE}，请按导演分镜指南排戏，可用 tv_anime_directing.py 任务ID --outline")
    return validate(tv.READ(path), shots)


def transfer(data, shots):
    """Check the delivery route, including supplied shots with nonzero source in-points."""
    validate(data, shots)
    for row, s in zip(data["shots"], shots, strict=True):
        method, sid = row["method"], row["id"]
        d = s["direction"]
        if method in ("hold", "camera"):
            tv.require(d["route"] == "External", f"{sid} 留画或单图摄影请用 External，避免重绘全帧")
            tv.require(not d.get("weight_bearing") and d["risk"] != "body",
                       f"{sid} 动态承重不能用静画替代，请复核演出和受力")
        if method == "local" and d["route"] != "External":
            tv.described(d, "lock_test", f"{sid} 局部表演改用整镜生成，记录如何核查固定区与分层对照")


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("--outline", action="store_true", help="仅打印空表，不覆盖任务文件")
    args = parser.parse_args()
    root = tv.project(args.task)
    plan = tv.planning()
    data = plan.read_plan(root)
    tv.require(data and enabled(root), "仅用于启用导演分镜的新制片任务")
    if data["entry"] == "script":
        sb = plan.storyboard
        settings = dict(sb._settings(sb._read(root, f"{sb.EPISODE}/视觉设定.md")))
        shots, _ = sb._shots(sb._read(root, f"{sb.EPISODE}/分镜.md"), settings)
    else:
        shots = tv.READ(tv.asset(root, plan.BOARD))["shots"]
    print(json.dumps(outline(shots), ensure_ascii=False, indent=2) if args.outline else notes(read(root, shots)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, LookupError, TypeError, ValueError) as exc:
        sys.exit(f"导演分镜：{exc}")
