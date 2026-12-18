"""Selected model sheets and acting poses for a single tv-cel/2 production.

No network, task writes, automatic approval, or generation backend here. The
director checks the images. We check the bindings that actually reach the shot.
"""
from __future__ import annotations

from copy import deepcopy
from math import isfinite
from pathlib import Path

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def templates() -> dict:
    """Unapproved example for the 48-frame sleeve shot in the camera plan."""
    return {
        "assets": [
            {"id": "sleeve", "kind": "character", "file": "inputs/sleeve.png",
             "limited": "画内只有小雨的右腕和袖口，给出掌背和袖缘受压的样子。",
             "scale": "以腕宽为基准，袖口宽约一腕半。", "review": ""},
            {"id": "boat", "kind": "prop", "file": "inputs/boat.png",
             "scale": "船身长两腕，尖端朝画右。", "review": ""}
        ],
        "poses": {"pilot": "S01", "review": "", "shots": [
            {"id": "S01", "keys": [
                {"frame": 0, "file": "inputs/S01/00.png", "slot": "first"},
                {"frame": 18, "file": "inputs/S01/18.png", "slot": "guide"},
                {"frame": 47, "file": "inputs/S01/47.png", "slot": "guide"}
            ]}
        ]}
    }


def _rows(data, key, where):
    rows = data.get(key) if isinstance(data, dict) else None
    tv.require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows),
               f"{where} 需要 {key} 对象列表")
    return rows


def _index(rows, label):
    index = {}
    for row in rows:
        tv.described(row, "id", label)
        idx = row["id"]
        tv.require(idx not in index, f"{label} 重复编号 {idx}")
        index[idx] = row
    return index


def _read(root, name, images):
    """Read selected files only. A decoded single frame is required even for references."""
    from PIL import Image

    tv.require(isinstance(name, str) and name.strip(), "需要任务内的实际选用图路径")
    file = tv.asset(root, name)
    if name not in images:
        try:
            with Image.open(file) as im:
                # Pillow omits n_frames on single-frame formats such as JPEG.
                tv.require(getattr(im, "n_frames", 1) == 1, f"{name} 需要单张选用图")
                im.load()
                images[name] = (im.width, im.height, im.format, im.mode)
        except (OSError, Image.DecompressionBombError) as exc:
            raise ValueError(f"无法读取选用图 {name}，请检查文件和格式") from exc
    return images[name]


def _positive(x, *, zero=False):
    return type(x) in (int, float) and isfinite(x) and (x >= 0 if zero else x > 0)


def _measure(root, chart, assets, images):
    """Check final-image ruler readings within one shared scale plane."""
    tv.described(chart, "file review", "比例总览")
    w, h, *_ = _read(root, chart["file"], images)
    marks = _rows(chart, "marks", "比例总览")
    unit, length = chart.get("unit_px"), chart.get("unit_cm")
    tv.require(marks and _positive(unit) and _positive(length) and unit <= max(w, h),
               "比例总览需要实际标尺 unit_px、unit_cm 和最终图量测 marks")
    errors = {}
    for idx, mark in _index(marks, "比例量测").items():
        tv.require(idx in assets, f"比例总览含未知资产 {idx}")
        axis, span = mark.get("axis", "y"), mark.get("px")
        cm, tol = mark.get("cm"), mark.get("tolerance_px")
        tv.require(axis in ("x", "y") and isinstance(span, list) and len(span) == 2
                   and all(type(p) is int for p in span)
                   and 0 <= span[0] < span[1] <= (w if axis == "x" else h)
                   and _positive(cm) and _positive(tol, zero=True),
                   f"{idx} 需在比例图内填写起止像素、目标 cm 和允许误差 tolerance_px")
        delta = span[1] - span[0] - cm * unit / length
        tv.require(abs(delta) <= tol + 1e-8, f"{idx} 比例差 {delta:.2f} px 超出 {tol} px")
        errors[idx] = round(delta, 4)
    return errors


def check_assets(root: Path, data: dict, plan: dict | None = None) -> dict:
    """Validate the chosen art and the shot-to-asset references, not the candidate bin."""
    assets = _index(_rows(data, "assets", "美术设定"), "资产")
    images, bindings = {}, {}
    for idx, row in assets.items():
        tv.described(row, "kind file review", idx)
        kind = row["kind"]
        tv.require(kind in ("character", "prop", "scene", "effect", "style"), f"{idx} 素材类别不明")
        if kind in ("character", "scene", "prop"):
            tv.described(row, "scale", idx)
        _read(root, row["file"], images)
        views = row.get("views", {})
        tv.require(isinstance(views, dict), f"{idx} views 需要按角度或状态分配选用图")
        if kind == "character" and not {"front", "side", "back"} <= views.keys():
            tv.described(row, "limited", f"{idx} 未集齐正侧背三视图，请说明可见范围")
        for view, file in views.items():
            tv.require(isinstance(view, str) and view.strip(), f"{idx} 缺少视角名")
            _read(root, file, images)
    errors = {}
    if "scale_board" in data:
        errors = _measure(root, data["scale_board"], assets, images)
    if plan is not None:
        for sid, shot in _index(_rows(plan, "shots", "分镜"), "分镜").items():
            ids = shot.get("assets", [])
            tv.require(isinstance(ids, list) and all(isinstance(i, str) for i in ids)
                       and len(ids) == len(set(ids)), f"{sid} 资产编号必须逐一列明且不重复")
            for idx in ids:
                tv.require(idx in assets, f"{sid} 未选用资产 {idx}")
            bindings[sid] = {i: assets[i]["file"] for i in ids}
    by_asset = {i: sorted({r["file"], *r.get("views", {}).values()}) for i, r in assets.items()}
    return dict(files=sorted(images), files_by_asset=by_asset, selected={i: r["file"] for i, r in assets.items()},
                bindings=bindings, scale_error_px=errors)


def _pairs(board, poses):
    shots = _index(_rows(board, "shots", "分镜"), "分镜")
    chosen = _index(_rows(poses, "shots", "原画"), "原画")
    tv.require(shots and list(shots) == list(chosen), "原画镜号及顺序需与当前分镜一致")
    for sid, shot in shots.items():
        mode = shot["engine"].get("mode") if isinstance(shot.get("engine"), dict) else None
        tv.require(mode in ("FL2VA", "Ref2VA", "External"), f"{sid} 缺少动画路线")
        use, count = shot.get("use"), shot.get("frames")
        tv.require(isinstance(use, list) and len(use) == 2 and type(count) is int
                   and all(type(n) is int for n in use) and 0 <= use[0] < use[1] <= count,
                   f"{sid} 需填写有效的 use 和 frames")
        keys = _rows(chosen[sid], "keys", sid)
        prev = -1
        for key in keys:
            tv.described(key, "file", sid)
            tv.asset(Path("."), key["file"])
            if "picture" in key:
                tv.require(key.get("slot") == "ref_image" and type(key["picture"]) is int
                           and 1 <= key["picture"] <= 9, f"{sid} 按实际 Picture 序号填写 picture")
            f = key.get("frame")
            tv.require(type(f) is int and prev < f < use[1] - use[0],
                       f"{sid} 原画 frame 需按选段内相对帧递增且不越界")
            prev = f
        yield sid, shot, chosen[sid], mode


def _put(shot, key, mode):
    """Place a single explicit binding without changing technical route or text."""
    target, file = key.get("slot"), key["file"]
    f = shot["use"][0] + key["frame"]
    n, sid = shot["frames"], shot["id"]
    if target in (None, "study"):
        return
    if target == "render":
        tv.require(mode == "External", f"{sid} 仅 External 可用 render")
        return
    if target in ("first", "last"):
        tv.require(mode == "FL2VA" and f == (0 if target == "first" else n - 1),
                   f"{sid} {target} 必须对应 FL2VA 源片端点")
        shot[target] = file
    elif target == "guide":
        tv.require(mode == "Ref2VA" or (mode == "FL2VA" and 0 < f < n - 1),
                   f"{sid} 源帧 {f} 无法接入 guide")
        guides = shot.setdefault("guides", [])
        for item in guides:
            if item["frame"] == f:
                item["file"] = file
                return
        guides.append(dict(frame=f, file=file))
        guides.sort(key=lambda item: item["frame"])
    elif target == "ref_image":
        tv.require(mode == "Ref2VA", f"{sid} ref_image 仅用于 Ref2VA")
        inputs = shot.setdefault("ref_images", [])
        if "picture" in key:
            number = key["picture"]
            tv.require(number <= len(inputs) + 1, f"{sid} Picture {number} 不能跳过中间编号")
            inputs[number-1:number] = [file]
        elif file not in inputs:
            tv.require(len(inputs) < 9, f"{sid} 多参图已满，请指定要改的 picture")
            inputs.append(file)
    elif isinstance(target, str) and target.startswith("refs.") and target[5:] in tv.ROLES:
        ref = shot.get("refs", {}).get(target[5:])
        tv.described(ref, "use", f"{sid} {target}")
        ref["file"] = file
    else:
        raise ValueError(f"{sid} 未识别的接入位置 {target}")


def assemble(board: dict, poses: dict) -> dict:
    """Return a candidate board. Changing a shot always invalidates its previous key review."""
    candidate = deepcopy(board)
    for sid, shot, row, mode in _pairs(candidate, poses):
        before = deepcopy(shot)
        for key in row["keys"]:
            _put(shot, key, mode)
        if shot != before:
            shot["keys_ok"] = False
            shot.pop("key_review", None)
    return candidate


def _positions(shot, mode):
    """Exact H3 source frames and un-timed artistic/numbered references."""
    anchors = {}
    for field, f in (("first", 0), ("last", shot["frames"] - 1)):
        if field in shot:
            tv.require(mode == "FL2VA", f"{shot['id']} {field} 只用于 FL2VA")
            anchors[f] = (field, shot[field])
    if mode == "FL2VA":
        tv.require(0 in anchors, f"{shot['id']} 缺少 FL2VA first")
    if "guides" in shot:
        for frame, file in tv.h3._guides(mode, shot["frames"], shot["guides"]):
            anchors[frame] = ("guide", file.as_posix())
    refs = {"refs." + role: ref["file"] for role, ref in shot.get("refs", {}).items()
            if role in tv.ROLES and "file" in ref}
    return anchors, refs


def _slot(shot, key, mode, anchors, refs):
    file, target = key["file"], key.get("slot")
    source = shot["use"][0] + key["frame"]
    matches = []
    if source in anchors and file == anchors[source][1]:
        matches.append(anchors[source][0])
    if mode == "Ref2VA" and file in shot.get("ref_images", []):
        n = key.get("picture")
        if n is None or (n <= len(shot["ref_images"]) and shot["ref_images"][n-1] == file):
            matches.append("ref_image")
    matches.extend(name for name, path in refs.items() if file == path)
    label = f"{shot['id']} 源帧 {source}"
    if target == "study":
        tv.described(key, "reason", label + " 仅用于预演")
        tv.require(source not in anchors, label + " 实际条件图不能登记为仅预演")
    elif target == "render":
        tv.require(mode == "External", label + " 仅 External 可用 render")
    else:
        tv.require(matches and (target is None or target in matches),
                   label + " 选图与实际接入位置不符，请核对 use、首尾图、guides 或参考输入")
        target = target or matches[0]
    if source in anchors:
        tv.require(file == anchors[source][1], label + " 与实际条件图冲突")
    return dict(frame=key["frame"], source_frame=source, file=file, slot=target)


def check_poses(root: Path, data: dict, assets: dict, board: dict) -> dict:
    """Compare selected artwork with the real camera sheet. Never starts a render."""
    art = check_assets(root, assets, board)
    tv.described(data, "pilot review", "原画样镜")
    tv.require(data["pilot"] in art["bindings"], "样镜编号不在本次分镜内")
    images, files_by_shot, mapped = {}, {}, {}
    overview = assets.get("scale_board", {}).get("file")
    sheets = {r["file"] for r in assets["assets"] if r["kind"] == "character"
              and all(r.get("views", {}).get(v) == r["file"] for v in ("front", "side", "back"))}
    for sid, shot, row, mode in _pairs(board, data):
        tv.require(shot.get("keys_ok") is True, f"{sid} 原画尚未目检核准")
        tv.described(shot, "key_review", sid)
        keys = row["keys"]
        if not keys:
            tv.require(mode == "External" and not shot.get("assets"), f"{sid} 缺少逐镜选用原画")
            tv.described(row, "render", sid + " 纯程序镜的预演依据")
        else:
            poses = _rows(shot, "poses", sid) if "poses" in shot else []
            frames = {k["frame"] for k in keys}
            for pose in poses:
                f = pose.get("frame")
                tv.require(type(f) is int and f in frames, f"{sid} 尚缺分镜承诺的姿势 F{f}")
        anchors, refs = _positions(shot, mode)
        files = {file for idx in art["bindings"][sid] for file in art["files_by_asset"][idx]}
        mapped[sid] = []
        for key in keys:
            slot = _slot(shot, key, mode, anchors, refs)
            file = key["file"]
            tv.require(file != overview and file not in sheets, f"{sid} 不可把比例总览或三视图作为原画")
            _read(root, file, images)
            files.add(file)
            mapped[sid].append(slot)
        # Trimmed-off endpoints are still conditioning images, even outside the cut.
        a, b = shot["use"]
        for f, (target, file) in anchors.items():
            tv.require(not a <= f < b or any(k["frame"] == f-a for k in keys),
                       f"{sid} 源帧 {f} 的条件图未登记，检查是否遗留上一版引导")
            tv.require(file != overview and file not in sheets, f"{sid} 条件图不可使用总览或三视图")
            w, h, fmt, channels = _read(root, file, images)
            width, height = tv.shot_canvas(board, shot)
            tolerance = 3 if target == "guide" else 2
            tv.require(fmt == "PNG" and channels == "RGB" and w >= width and h >= height
                       and abs(w * height / width - h) <= tolerance,
                       f"{sid} {file} 应为匹配画幅的 RGB PNG 原画")
            files.add(file)
        if mode == "Ref2VA":
            for file in shot.get("ref_images", []):
                tv.require(_read(root, file, images)[3] == "RGB",
                           f"{sid} {file} 需为单张 RGB 多参图")
                files.add(file)
        files_by_shot[sid] = sorted(files)
    return dict(files=sorted(set(art["files"]) | images.keys()), files_by_shot=files_by_shot,
                files_by_asset=art["files_by_asset"], shots=mapped, pilot=data["pilot"])
