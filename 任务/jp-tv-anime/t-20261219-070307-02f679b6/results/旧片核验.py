"""从仓库根运行，仅读取 V3.14 原任务及其已有审片记录，向标准输出打印 JSON。"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from tools import tv_anime as tv, tv_anime_acting as acting, tv_anime_animatic as animatic
from tools import tv_anime_plan as plan, tv_anime_supplied as supplied


def audit():
    root = tv.project("t-20261218-125013-dbf32f11")
    read = lambda name: tv.READ(tv.asset(root, name))
    task, flow = read("task.json"), read("workflow.snapshot.json")
    tv.require("V3.14" in flow["title"] and not tv.natural(root), "原任务快照已变更")
    archive, cut = "revisions/cut/source/board.json", "drafts/board.json"
    original, current = read(archive), read(cut)
    shots = tv.check(original)
    tv.check(current)
    steps = {}
    for item in flow["steps"]:
        key = item["id"]
        record = task["steps"][key]
        steps[key] = dict(status=record["status"])
        if "output" in record:
            output = tv.asset(root, record["output"])
            tv.require(output.is_file() and output.stat().st_size, f"{key} 缺少登记文件")
            steps[key]["output"] = record["output"]

    data = plan.read_plan(root)
    sources = supplied.sources(root, data)
    steps["intake"].update(entry=data["entry"], sources=sources)
    design = plan.check_storyboard(root, task, data)
    steps["storyboard"].update(shots=len(design["shots"]), frames=design["frames"],
                               speech=len(design["speech"]), warnings=design["warnings"])
    assets = plan.inspect(root, "assets")
    supplied.check_registration(root, task["steps"]["assets"], assets)
    steps["assets"].update(selected=len(assets["art"]["selected"]), files=len(assets["files"]))
    steps["acting"].update(archive=acting.status_for_board(root, original),
                           cut=acting.status_for_board(root, current))
    steps["animatic"].update(archive=animatic.status_for_board(root, original),
                             cut=animatic.status_for_board(root, current))
    checked = plan.inspect(root, "keys", board=original)
    keys = [k["file"] for s in data["poses"]["shots"] for k in s["keys"]]
    steps["keys"].update(board=archive, shots=len(checked["shots"]), slots=len(keys),
                         distinct=len(set(keys)), outside_cut=checked["outside_cut"])
    pilot = tv.selected(root, original, shots[original["pilot"]])
    steps["pilot"].update(board=archive, shot=pilot["id"], version=pilot["version"])

    # edl 会逐镜调用 selected，核对选片的输入、样片及已有审片记录。
    edit = tv.edl(root, current)
    selected = [s["id"] for s in edit["shots"]]
    outside = [sid for sid in shots if sid not in selected]
    steps["takes"].update(board=cut, selected=len(selected), first=selected[0], last=selected[-1],
                          outside=outside, failed=[sid for sid in outside if
                          any((root / "results" / sid).glob("v*/failure.json"))],
                          without_take=[sid for sid in outside if
                          not any((root / "results" / sid).glob("v*/take.mp4"))])
    export = tv.asset(root, steps["cut"]["output"]).parent
    tv.require(edit == tv.READ(export / "edit.json"), "剪辑依据不一致")
    media = tv.probe(export / "film.mp4", edit["master"]["canvas"], edit["frames"])
    tv.require(media == tv.READ(export / "media.json"), "剪辑片记录不一致")
    saved = tv.review(export / "review.json", media, tv.FILM_CHECKS)
    steps["cut"].update(board=cut, edit_matches=True, media=media, archived_verdict=saved["verdict"])
    steps["finish"].update(in_edit="finish" in edit)
    steps["delivery"].update(receipt=(export / "delivery.json").is_file())
    return dict(task=task["id"], snapshot=flow["title"], archive=archive, cut=cut,
                board_differences=sorted(k for k in original.keys() | current.keys()
                                         if original.get(k) != current.get(k)),
                scope="只读核对原快照、登记、选片和剪辑媒体。审片结论取自旧记录，未重新评片或签发交付。",
                steps=steps)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
