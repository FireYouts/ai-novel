"""按镜接入已经实审的 FL2VA 原画。不会采样、修图、代审或登记任务进度。

py -3 .../drafts/keys/bind.py <实审单.json>             只校验，打印候选凭证
py -3 .../drafts/keys/bind.py <实审单.json> --apply     校验通过才保存，留 revisions/keys/vNNN/prepare.json

实审单路径相对当前目录，图片路径相对任务目录。每次列本批镜号及各镜的完整选图。
首批含 S50，此后可省略未变的样镜。替换 S50 须重填 review。示意（非批准记录）：
{"pilot":"S50","review":"样镜与相邻动作的实审结论","shots":[
 {"id":"S50","keys_ok":false,"key_review":"本镜线色、接触、接镜的实看依据","keys":[
   {"frame":0,"file":"inputs/keys/v001/S50-00.png","pose":"首格所见"},
   {"frame":22,"file":"inputs/keys/v001/S50-22.png","pose":"接触所见",
    "phase":"contact","contact":"受力、遮挡及松指顺序"}]}]}
实审人须明确设置 keys_ok 为 true。key 可附 slot 和 sha256，实审单可附 board_hash
及 production_hash 锁定实审版本。格号为选段相对格，按源片端点推导 first/guide/last。
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parents[2] / "tools"))
import tv_anime as tv
import tv_anime_art as art
import tv_anime_plan as plan


def indexed(rows):
    tv.require(isinstance(rows, list), "shots 应为列表")
    out = {}
    for row in rows:
        tv.described(row, "id", "原画镜号")
        sid = row["id"]
        tv.require(sid not in out, f"重复镜号 {sid}")
        out[sid] = row
    return out


def check_picture(root, name, slot, canvas, label, expected):
    path = tv.asset(root, name)
    sha = tv.digest(path)
    tv.require(expected is None or expected == sha, f"{label} 图像与实审指纹不一致 {name}")
    with Image.open(path) as im:
        w, h = canvas
        tol = 3 if slot == "guide" else 2
        tv.require(im.format == "PNG" and im.mode == "RGB" and im.n_frames == 1
                   and im.width >= w and im.height >= h and abs(im.width*h/w - im.height) <= tol,
                   f"{label} {name} 是 {im.width}×{im.height} {im.mode} {im.format}，"
                   f"{slot} 需单帧 RGB PNG，至少 {w}×{h}，按宽度算高度容差 {tol} 像素。"
                   "请另存匹配画幅的版本，重新目检再登记。")
        im.load()
    return sha


def stage_shot(root, board, shot, row, sheets):
    sid = row["id"]
    tv.require(shot["engine"]["mode"] == "FL2VA" and shot["use"][0] == 0,
               f"{sid} 此工具只接本片从源片 0 格剪入的 FL2VA 镜头")
    tv.require(row.get("keys_ok") is True, f"{sid} 尚无明确实审通过记录")
    tv.described(row, "key_review", sid)
    keys = row.get("keys")
    tv.require(isinstance(keys, list) and keys, f"{sid} 缺少选图")
    poses, bindings = [], []
    for key in keys:
        tv.described(key, "file pose", sid)
        f = key.get("frame")
        tv.require(type(f) is int and 0 <= f < shot["use"][1] and (not poses or f > poses[-1]["frame"]),
                   f"{sid} frame 须从选段第 0 格起、严格递增且不越界")
        slot = "first" if f == 0 else "last" if f == shot["frames"]-1 else "guide"
        label = f"{sid} F{f}"
        tv.require(key.get("slot", slot) == slot, f"{label} 应接 {slot}")
        name = key["file"].replace("\\", "/")
        tv.require(name not in sheets, f"{label} 不可把设定母图作为原画")
        sha = check_picture(root, name, slot, tv.shot_canvas(board, shot), label, key.get("sha256"))
        poses.append({k: key[k] for k in ("frame", "pose", "phase", "contact") if k in key})
        bindings.append(dict(frame=f, slot=slot, file=name, sha256=sha))
    tv.require(bindings[0]["slot"] == "first", f"{sid} 缺少首格 F0")
    # 本次提交覆盖该镜所有条件。不得沿用旧版未重新目检的尾图或引导。
    for field in ("first", "last", "guides"):
        shot.pop(field, None)
    shot["poses"] = poses
    return dict(id=sid, keys=bindings)


def candidate(root, board, data, review):
    for field, doc in (("board_hash", board), ("production_hash", data)):
        tv.require(field not in review or review[field] == tv.signature(doc), f"{field} 版本已变")
    work = deepcopy(board)
    source = indexed(work["shots"])
    batch = indexed(review.get("shots"))
    tv.require(batch and set(batch) <= set(source), f"批次为空或镜号未知 {set(batch)-set(source)}")
    old = data.get("poses", {})
    pilot = board["pilot"]
    tv.require(review.get("pilot", pilot) == old.get("pilot", pilot) == pilot,
               f"样镜须与当前技术板一致 {pilot}")
    chosen = indexed(old.get("shots", []))
    tv.require(set(chosen) <= set(source), "已有原画与本版镜号不符")
    tv.require(pilot in batch or pilot in chosen, f"请先实审并登记 {pilot}")
    if pilot in batch:
        tv.described(review, "review", pilot)
    pilot_review = review["review"] if pilot in batch else old["review"]
    sheets = {file for asset in data["assets"] for file in [asset["file"], *asset.get("views", {}).values()]}
    ids = [sid for sid in source if sid in batch]
    for sid in ids:
        chosen[sid] = stage_shot(root, work, source[sid], batch[sid], sheets)
    poses = dict(pilot=pilot, review=pilot_review, shots=[chosen[s] for s in source if s in chosen])
    merged = dict(data, poses=poses)
    # assemble clears old approvals. Only copy the supplied decision after exact placement.
    changed = art.assemble(dict(work, shots=[source[s] for s in ids]),
                           dict(poses, shots=[chosen[s] for s in ids]))
    for shot in changed["shots"]:
        sid = shot["id"]
        shot.update(keys_ok=batch[sid]["keys_ok"], key_review=batch[sid]["key_review"])
        source[sid] = shot
    work["shots"] = list(source.values())
    return work, merged, ids


def stage_inputs(root, temp, data, board, ids):
    """prepare 通过 shot_files 重读磁盘。这里用独立候选目录，不改写正式板做试验。"""
    task = tv.READ(root / "task.json")
    steps = task["steps"]
    design = Path(steps["storyboard"]["output"])
    names = {"task.json", task["workflow_manifest"], steps["assets"]["output"],
             data["script_source"], data["novel_source"]}
    for folder in (design.parent, Path(plan.storyboard.EPISODE)):
        names.update(p.relative_to(root).as_posix() for p in tv.asset(root, folder).iterdir() if p.is_file())
    for asset in data["assets"]:
        names.add(asset["file"])
        names.update(asset.get("views", {}).values())
    if "scale_board" in data:
        names.add(data["scale_board"]["file"])
    for shot in board["shots"]:
        if shot["id"] in ids:
            names.update(ref["file"] for ref in shot["refs"].values() if "file" in ref)
            # 已选镜可能使用摄影表。候选 prepare 仍需核验其母片及原始审片依据。
            if "correction" in shot:
                base = f"results/{shot['id']}/{shot['correction']['parent']}"
                names.update(f"{base}/{item}" for item in ("input.json", "media.json", "take.mp4", "review.json"))
                names.update(cell for cell in tv.cels().timeline(shot) if isinstance(cell, str))
    for row in data["poses"]["shots"]:
        if row["id"] in ids:
            names.update(key["file"] for key in row["keys"])
    for name in names:
        dst = tv.asset(temp, name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tv.asset(root, name), dst)
    tv.WRITE(temp / plan.BOARD, board)
    tv.WRITE(temp / plan.DOC, data)


def verify(root, board, data, changed):
    selected = data["poses"]
    chosen = indexed(selected["shots"])
    shots = indexed(board["shots"])
    # Validate the complete edit, then the ordered subset that actually has approved keys.
    cut = plan.inspect(root, "board", data=data, board=board)
    starts = {s["id"]: s["start"] for s in cut["shots"]}
    art_report = art.check_poses(root, selected, data,
                                 dict(board, shots=[s for k, s in shots.items() if k in chosen]))
    for sid, row in chosen.items():
        for key in row["keys"]:
            if "sha256" in key:
                tv.require(tv.digest(tv.asset(root, key["file"])) == key["sha256"],
                           f"{sid} 已选文件有变化，请重新实审 {key['file']}")
    if len(chosen) == len(shots):
        plan.inspect(root, "keys", data=data, board=board)
    ids = list(dict.fromkeys([selected["pilot"], *changed]))
    records = []
    with TemporaryDirectory(prefix="tv-keycheck-") as folder:
        temp = Path(folder)
        stage_inputs(root, temp, data, board, ids)
        for sid in ids:
            shot = shots[sid]
            # Same entry points as tv_anime.py prepare; no shoot, model or external calls.
            ready = tv.prepare(temp, board, shot)
            mapped = art_report["shots"][sid]
            for pos, key in zip(mapped, chosen[sid]["keys"], strict=True):
                name = pos["file"]
                sha = ready["sha256"][name]
                tv.require(sha == key.get("sha256", sha) == tv.digest(tv.asset(root, name)),
                           f"{sid} 校验时文件发生变化 {name}")
                with Image.open(tv.asset(root, name)) as im:
                    pos.update(edit_frame=starts[sid]+pos["frame"], size=list(im.size), sha256=sha)
            records.append(dict(id=sid, use=shot["use"], source_frames=shot["frames"],
                                engine=shot["engine"], canvas=ready["canvas"], keys=mapped,
                                input_hash=tv.signature(ready)))
    return dict(task=root.name, board_hash=tv.signature(board), production_hash=tv.signature(data),
                pilot=selected["pilot"], changed=changed, bound=len(chosen), total=len(shots),
                through="keys" if len(chosen) == len(shots) else "partial",
                prepared=records, sampled=False)


def run(root, review, apply=False):
    original_board = tv.READ(root / plan.BOARD)
    original_data = plan.read_plan(root)
    board, data, changed = candidate(root, original_board, original_data, review)
    receipt = verify(root, board, data, changed)
    receipt.update(review_hash=tv.signature(review), previous_board_hash=tv.signature(original_board),
                   previous_production_hash=tv.signature(original_data), applied=False)
    if not apply:
        return receipt
    tv.require(tv.READ(root / plan.BOARD) == original_board and plan.read_plan(root) == original_data,
               "核对期间正式文件已改动，请按新版重试")
    folder = tv.version(root, "revisions/keys")
    tv.WRITE(folder / "board.before.json", original_board)
    tv.WRITE(folder / "production.before.json", original_data)
    tv.WRITE(folder / "review.json", review)
    try:
        tv.WRITE(root / plan.DOC, data)
        tv.WRITE(root / plan.BOARD, board)
        live = tv.READ(root / plan.BOARD)
        tv.require(live == board and plan.read_plan(root) == data, "保存后工作板与候选不同")
        slots = indexed(live["shots"])
        for record in receipt["prepared"]:
            sid = record["id"]
            actual = tv.prepare(root, live, slots[sid])
            tv.require(tv.signature(actual) == record["input_hash"], f"{sid} 实际 prepare 与候选输入不一致")
        receipt.update(applied=True, file=(folder/"prepare.json").relative_to(root).as_posix())
        tv.WRITE(folder / "prepare.json", receipt)
    except BaseException:
        tv.WRITE(root / plan.BOARD, original_board)
        tv.WRITE(root / plan.DOC, original_data)
        raise
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("review", type=Path, help="本批实审单 JSON 文件")
    parser.add_argument("--apply", action="store_true", help="保存已实审的批次和准备凭证，默认只检查")
    args = parser.parse_args()
    with tv.tasks.edit_lock(ROOT) if args.apply else nullcontext():
        result = run(ROOT, tv.READ(args.review), args.apply)
    if args.apply:
        tv.tasks.emit({k: result[k] for k in ("file", "changed", "bound", "total", "through", "board_hash")})
    else:
        tv.tasks.emit(result)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, LookupError, ValueError, TypeError, RuntimeError) as exc:
        sys.exit(f"原画接入失败：{exc}")
