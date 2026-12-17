"""Read one editing decision list and its existing director packets without changing a review."""
from __future__ import annotations

import argparse
import json
import re
import sys

if __package__:
    from . import tv_anime as tv, tv_anime_director as director
else:
    import tv_anime as tv, tv_anime_director as director


def load_packet(root, target, version, expected):
    movie, media, record, _, use = director.source(root, target, version)
    folder = tv.asset(root, f"revisions/inspect/{target}/{version}")
    choices = [p for p in folder.iterdir() if re.fullmatch(r"v\d{3,}", p.name)
               and (p / "director.json").is_file()]
    tv.require(choices, f"{target} 缺少审片包，请先 pack")
    path = max(choices, key=lambda p: int(p.name[1:])) / "director.json"
    raw = tv.READ(tv.asset(root, path.relative_to(root).as_posix()))
    index = tv.READ(tv.asset(root, (path.parent/"index.json").relative_to(root).as_posix()))
    name = movie.relative_to(root).as_posix()
    tv.require(raw["source"] == index["source"] == name and raw["media"] == media
               and index["sha256"] == media["sha256"] and raw["use"] == use, f"{target} 包已失效，重做 pack")
    if target == "film":
        tv.require("finish" not in record, "补画版本请用原剪辑版汇总，另查 finish 和 geometry 记录")
        tv.require(record == expected and raw["edit"] == record["shots"], "成片剪辑依据变化")
    else:
        tv.require(raw["shot"] == record["shot"] and raw["look"] == record["look"]
                   and raw["shot"]["id"] == target and expected["use"] == use
                   and media["sha256"] == expected["sha256"], f"{target} 原镜或选段已变")
        tv.require(raw["diagnostic"] == director.diagnose(movie, use), f"{target} 诊断记录变动")
    for key in ("images", "audio"):
        p = tv.asset(root, path.parent.relative_to(root).as_posix() + "/" + raw[key])
        tv.require(p.is_file() and p.stat().st_size, f"{target} 缺少 {key}，重做 pack")
    return path.relative_to(root).as_posix(), raw


def collect(root, version):
    board = tv.READ(tv.asset(root, "drafts/board.json"))
    tv.check(board)
    edit = tv.edl(root, board)
    files = dict(load_packet(root, row["id"], row["version"], row) for row in edit["shots"])
    files.update([load_packet(root, "film", version, edit)])
    tv.require(len(files) == len(edit["shots"]) + 1, "缺少镜头")
    return files


def unique_shot(shot):
    """Drop only exact echoes. Keep special refs, dialogue, unique descriptions and action intent."""
    result = dict(shot)
    if "description" in result and result["description"] == shot.get("layout", "") + shot.get("action", ""):
        result.pop("description")
    if "refs" in result:
        refs = dict(result["refs"])
        for key, echo in [("action", shot.get("action")), ("continuity", shot.get("start","")+shot.get("end",""))]:
            if echo and refs.get(key) == {"use": echo}:
                refs.pop(key)
        if refs:
            result["refs"] = refs
        else:
            result.pop("refs")
    return result


def shared(records):
    if not records:
        return {}
    return {k: v for k, v in records[0].items() if all(k in x and x[k] == v for x in records[1:])}


def brief(files):
    packets = list(files.values())
    takes, film = packets[:-1], packets[-1]
    tv.require(takes and len(takes) == len(film["edit"]), "成片与镜头数不一致")
    shots = [unique_shot(t["shot"]) for t in takes]
    common = shared(shots)
    for k in ("id", "frames", "use"):
        common.pop(k, None)
    fields = ("departments", "questions", "range_note")
    rules = shared([{k: p[k] for k in fields} for p in packets])
    styles = [t["look"] for t in takes]
    base = styles[0]
    first = takes[0]["diagnostic"]["note"]
    media = [{k:v for k,v in p["media"].items() if k not in ("sha256","frames")} for p in packets]
    spec = shared(media)
    result = dict(schema="tv-batch/1", source=film["source"], frames=film["media"]["frames"],
                  spec=spec, rules=rules, look=base, common=common, diagnostic=first,
                  note="cut 为全片区间，use 和峰值为镜内帧。区间左闭右开。完整包按剧集顺序排列，最后一份是成片。仍须看听原片。")
    rows, offset = [], 0
    for i, (pkt, shot, edit) in enumerate(zip(takes, shots, film["edit"])):
        a,b = pkt["use"]
        tv.require(edit["id"] == shot["id"] and edit["use"] == [a,b] and b > a, "镜号或取帧不匹配")
        row = {k:v for k,v in shot.items() if k not in common}
        row.update(version=edit["version"], use=[a,b], cut=[offset,offset+b-a])
        diag = pkt["diagnostic"]
        row.update(mean_delta=diag["mean_delta"], peaks=[[p["frame"],p["delta"]] for p in diag["peaks"]])
        if styles[i] != base:
            row["look"] = styles[i]
        if diag["note"] != first:
            row["diagnostic_note"] = diag["note"]
        rows.append(row)
        offset += b-a
    tv.require(offset == result["frames"], "选段总长与成片不一致")
    changes = [{**{k:p[k] for k in fields if k not in rules},
                **{k:v for k,v in m.items() if k not in spec}} for p,m in zip(packets, media)]
    if any(changes):
        result["overrides"] = changes
    result.update(shots=rows, packets=list(files))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("version")
    parser.add_argument("--full", action="store_true", help="回传完整逐镜与成片审片包")
    args = parser.parse_args()
    root = tv.project(args.task)
    files = collect(root, args.version)
    print(json.dumps(files if args.full else brief(files), ensure_ascii=False, separators=(",",":")))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, LookupError, ValueError, TypeError, RuntimeError) as exc:
        sys.exit(f"TV batch: {exc}")
