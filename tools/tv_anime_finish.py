"""V3.3 • local, structure-checked repairs on a locked TV film."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess as sp
import sys
from pathlib import Path

if __package__:
    from . import tv_anime as tv, tv_anime_enhance as enhance, tv_anime_ink as ink, tv_anime_patch as patch
    from . import tv_anime_digest as digest
else:
    import tv_anime as tv, tv_anime_enhance as enhance, tv_anime_ink as ink, tv_anime_patch as patch
    import tv_anime_digest as digest


def geometry():
    # Keep doctor and legacy plans usable even without the CPU analysis dependencies.
    if __package__:
        from . import tv_anime_geometry
    else:
        import tv_anime_geometry
    return tv_anime_geometry


def matte_tools():
    if __package__:
        from . import tv_anime_matte
    else:
        import tv_anime_matte
    return tv_anime_matte

PLAN = "drafts/finish.json"
CHECKS = "eyelids skin registration holds"
MODELS = {"final": "qwen", "preview": "klein"}
LIDS = {
    "open": "Eyes open. Keep the original gaze, iris color, catchlights and lid height.",
    "half": "Half-open eyes. Partly cover the irises with lowered upper lids.",
    "closed": "Eyes fully shut. Only closed eyelash lines, no visible iris, pupil or highlight.",
    "keep": "Preserve the reference exactly outside the intended repair.",
}


def prompt(group):
    cells = group["cells"]
    grid = len(cells) == 4
    where = ["Upper left", "Upper right", "Lower left", "Lower right"] if grid else ["Frame"]
    layout = ("Keep exactly four equally sized animation frames in a 2 by 2 grid, no gaps or borders."
              if grid else "Keep one single animation frame.")
    return "\n".join([
        "Clean up damaged lines on the original Japanese TV animation cels. " + layout,
        "Preserve each pose, scale, face, mouth, warm skin tone, blush level, lighting and palette. "
        "Fine tapered outlines, flat cel colors. No new objects, text or camera changes.",
        group["prompt"],
        *(p + ". " + LIDS[c["eyes"]] for p, c in zip(where, cells)),
    ])


def exposure(board):
    """Map each shot's local exposure table onto the final, trimmed timeline."""
    cuts, holds = [], set()
    start = 0
    for shot in board["shots"]:
        a, b = shot["use"]
        if "correction" in shot:
            seq = tv.cels().timeline(shot)[a:b]
            holds.update(start+i for i in range(1, len(seq)) if seq[i] == seq[i-1])
        start += b-a
        cuts.append(start)
    return cuts, holds


def integers(row, n):
    return isinstance(row, list) and len(row) == n and all(type(x) is int for x in row)


def condition(group, folder):
    if "control" not in group:
        return {}
    args = dict(control=folder/"control.png", strength=group.get("strength", .85))
    if group.get("inpaint"):
        args["mask"] = folder/"mask.png"
    return args


def protection(root, group, mode, canvas):
    """A control hint only influences diffusion. The matte is enforced at compositing time."""
    if "control" in group:
        tv.require(group["control"] in ("canny", "lineart") and mode == "final" and "replacement" not in group,
                   "轮廓控制仅适用于定稿千问，填写 canny 或 lineart")
    if "strength" in group:
        k = group["strength"]
        tv.require("control" in group and type(k) in (int, float) and 0 < k <= 10, "无效轮廓控制强度")
    if "inpaint" in group:
        tv.require(type(group["inpaint"]) is bool and "control" in group and "matte" in group,
                   "局部重绘需要 control 和 matte")
    if "matte" in group:
        tv.described(group, "matte", "逐格蒙版")
        mask = tv.asset(root, group["matte"])
        matte_tools().validate(mask, group, canvas)
        group["matte_sha256"] = tv.digest(mask)
    if "matte" in group or "control" in group or "guard" in group:
        tv.require(group.get("guard", True) is True, "轮廓检查应开启")
        group["guard"] = True


def normalize(root, board, plan):
    tv.require(isinstance(plan, dict) and plan.keys() <= {"source", "mode", "base", "reference", "holds", "groups"},
               "finish.json 含未知字段")
    version = plan.get("source", "")
    tv.require(re.fullmatch(r"v[0-9]{3,}", version), "source 请填原剪辑版本，如 v001")
    mode, base = plan.get("mode", "final"), plan.get("base", "anime")
    tv.require(mode in MODELS and base in ("anime", "source"), "mode 仅 final/preview，base 仅 anime/source")
    groups = plan.get("groups", [])
    tv.require(isinstance(groups, list) and (groups or base == "anime" and mode == "final"),
               "仅全片超分可省略 groups")
    ref = plan.get("reference", "topaz" if groups and base == "anime" else "base")
    tv.require(ref == "base" or (groups and ref == "topaz" and base == "anime"),
               "reference 用 base 或双倍底片对应的 topaz")
    scale = 2 if base == "anime" else 1
    canvas = [v*scale for v in board.get("master", {}).get("canvas", board["canvas"])]
    cuts, holds = exposure(board)
    extra = plan.get("holds", [])
    tv.require(isinstance(extra, list) and all(type(f) is int and 0 < f < cuts[-1] and f not in cuts for f in extra),
               "停留帧号越界或跨切点")
    holds.update(extra)
    snapshot = tv.asset(root, "workflow.snapshot.json")
    auto_guard = snapshot.is_file() and tv.READ(snapshot).get("finish_geometry") is True
    rows = []
    for i, g in enumerate(groups, 1):
        tv.require(isinstance(g, dict) and g.keys() <= {"crop", "mask", "cells", "track", "prompt", "size",
                                                        "seed", "replacement", "reason", "artist", "guard",
                                                        "control", "strength", "matte", "inpaint", "shifts"}, f"第 {i} 组字段错误")
        tv.described(g, "prompt", f"第 {i} 组修画要求")
        tv.require(integers(g.get("crop"), 4) and all(k % 2 == 0 for k in g["crop"]), "crop 需四个偶数")
        w, h, x, y = g["crop"]
        tv.require(w > 0 and h > 0 and 0 <= x <= canvas[0]-w and 0 <= y <= canvas[1]-h, "补画裁区越界")
        if "mask" in g:
            tv.require(integers(g["mask"], 4), "mask 需中心和两半径")
            cx, cy, rx, ry = g["mask"]
            tv.require(0 < rx <= min(cx, w-cx) and 0 < ry <= min(cy, h-cy), "蒙版必须在裁区内")
        track = g.get("track", min(18, w//4, h//4))
        tv.require(type(track) is int and 0 <= track <= min(w, h), "无效跟踪半径")
        cells = g.get("cells")
        tv.require(isinstance(cells, list) and len(cells) in (1, 4), "每组单张或四宫格")
        if "shifts" in g:
            shifts = g["shifts"]
            tv.require("matte" in g and isinstance(shifts, list) and len(shifts) == len(cells) and
                       all(integers(p, 2) and abs(p[0]) < w and abs(p[1]) < h for p in shifts),
                       "shifts 仅用于逐格蒙版，每个姿势指定一个整数像素位移 [dx,dy]")
        last = None
        for c in cells:
            tv.require(isinstance(c, dict) and c.keys() == {"span", "frame", "eyes"}
                       and integers(c["span"], 2) and c["eyes"] in LIDS, "逐格指定 span、frame、eyes")
            a, b = c["span"]
            tv.require(type(c["frame"]) is int and 0 <= a <= c["frame"] < b <= cuts[-1]
                       and (last is None or last == a), "格子按原片帧号连续排列，参考帧须在本格内")
            tv.require(a not in holds and b not in holds, "不能在同源停留中间切换画稿")
            last = b
        start = cells[0]["span"][0]
        tv.require(not any(start < cut < last for cut in cuts), "补画组不能跨切点")
        ratio = math.sqrt(w/h)
        size = g.get("size", [max(1, round(32*r))*32 for r in (ratio, 1/ratio)])
        tv.require(integers(size, 2), "size 为整张输出图的宽高")
        row = dict(g, track=track, size=size, seed=g.get("seed", 42105))
        if auto_guard:
            row.setdefault("guard", True)
        protection(root, row, mode, canvas)
        if "replacement" in g:
            tv.require(mode == "final", "外部返修仅用于定稿")
            tv.described(g, "artist reason", "返修来源和原因")
            replacement = tv.asset(root, g["replacement"])
            check_png(replacement)
            row.update(model="external", replacement_sha256=tv.digest(replacement))
        else:
            row["model"] = MODELS[mode]
            row["graph"] = ink.graph(row["model"], prompt(row), *size, row["seed"], **condition(row, Path(".")))
        rows.append(row)
    return dict(source=version, mode=mode, base=base, reference=ref, groups=rows,
                canvas=canvas, holds=sorted(holds), cuts=cuts[:-1], frames=cuts[-1])


def check_png(path):
    from PIL import Image
    with Image.open(path) as im:
        tv.require(im.format == "PNG" and im.n_frames == 1, "补画必须是单张 PNG")
        im.verify()


def audio_hash(path):
    encoded = sp.check_output(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", path,
                               "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-"])
    return hashlib.sha256(encoded).hexdigest()


def timing(movie, count):
    """Verify actual presentation timestamps, not only the nominal frame rate."""
    out = sp.check_output(["ffprobe", "-v", "error", "-show_entries",
                           "stream=codec_type,start_time,codec_name,sample_rate,channels,duration:"
                           "frame=media_type,best_effort_timestamp_time", "-of", "json", movie])
    data = json.loads(out)
    streams = data["streams"]
    tv.require(sorted(x["codec_type"] for x in streams) == ["audio", "video"], "成片需一路图像、一路声音")
    for stream in streams:
        tv.require(abs(float(stream["start_time"])) < .00001 and
                   abs(float(stream["duration"])-count/tv.FPS) < .025, "音画起点或长度与原片不符")
        if stream["codec_type"] == "audio":
            tv.require((stream["codec_name"], stream["sample_rate"], stream["channels"]) == ("aac", "48000", 2),
                       "需保留 48 kHz 立体声 AAC")
    pts = [float(f["best_effort_timestamp_time"]) for f in data["frames"] if f["media_type"] == "video"]
    tv.require(len(pts) == count and all(abs(t-i/tv.FPS) < .00001 for i, t in enumerate(pts)), "原帧时间发生变化")


def basis(root, board, edit):
    spec = normalize(root, board, tv.READ(tv.asset(root, PLAN)))
    folder = tv.asset(root, f"exports/{spec['source']}")
    tv.require(tv.READ(folder/"edit.json") == edit, "需要当前剪辑的原始 cut，不能重复超分")
    media = tv.READ(folder/"media.json")
    movie = tv.asset(root, folder.relative_to(root)/"film.mp4")
    tv.require(media["sha256"] == tv.digest(movie) and media["frames"] == spec["frames"], "原片已经变化")
    return dict(plan=spec, source_sha256=media["sha256"], edit_hash=tv.signature(edit)), movie


def extract(reference, group, dest):
    w, h, x, y = group["crop"]
    indices = "+".join(f"eq(n,{c['frame']})" for c in group["cells"])
    layout = "tile=2x2," if len(group["cells"]) == 4 else ""
    filt = (f"select='{indices}',crop={w}:{h}:{x}:{y},"
            "scale=iw:ih:in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24,"+layout+"setsar=1")
    sp.run(["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-n", "-i", reference, "-vf", filt,
            "-frames:v", "1", "-update", "1", dest], check=True)
    check_png(dest)



def check_plate(movie, spec, audio):
    media = tv.probe(movie, spec["canvas"], spec["frames"])
    timing(movie, spec["frames"])
    tv.require(audio_hash(movie) == audio, "原片 AAC 码流发生变化")
    return media


def position(group, offsets):
    """Add measured cel corrections to the tracked motion, without warping or retiming."""
    if "shifts" not in group:
        return offsets
    start = group["cells"][0]["span"][0]
    placed = []
    for cell, (dx, dy) in zip(group["cells"], group["shifts"], strict=True):
        a, b = cell["span"]
        placed.extend([x+dx, y+dy] for x, y in offsets[a-start:b-start])
    return placed


def prepare(root, board):
    context, source = basis(root, board, tv.edl(root, board))
    spec = context["plan"]
    timing(source, spec["frames"])
    audio = audio_hash(source)
    work = tv.version(root, "revisions/finish")
    shutil.copyfile(tv.asset(root, PLAN), work/"finish.json")
    tv.WRITE(work/"plan.json", context)
    files, renders = {}, {}

    def plate(name, kind):
        path = work/name
        renders[name] = enhance.enhance(source, path, kind)
        files[name] = check_plate(path, spec, audio)["sha256"]
        return path

    base = plate("base.mp4", "anime") if spec["base"] == "anime" else source
    ref = plate("reference.mp4", "topaz") if spec["reference"] == "topaz" else base
    for i, group in enumerate(spec["groups"], 1):
        guide = work/f"g{i:03}"/"guide.png"
        guide.parent.mkdir()
        extract(ref, group, guide)
        files[guide.relative_to(work).as_posix()] = tv.digest(guide)
        if "control" in group:
            control = guide.with_name("control.png")
            geometry().control_map(guide, control, group["control"], math.isqrt(len(group["cells"])))
            files[control.relative_to(work).as_posix()] = tv.digest(control)
        if "matte" in group:
            mask = guide.with_name("mask.png")
            shutil.copyfile(tv.asset(root, group["matte"]), mask)
            tv.require(tv.digest(mask) == group["matte_sha256"], "蒙版已变化")
            files[mask.relative_to(work).as_posix()] = group["matte_sha256"]
    offsets = patch.register(ref, spec["groups"], spec["holds"])
    offsets = [position(g, xy) for g, xy in zip(spec["groups"], offsets, strict=True)]
    for i, (g, xy) in enumerate(zip(spec["groups"], offsets, strict=True), 1):
        if "matte" in g:
            matte_tools().validate(work/f"g{i:03}/mask.png", g, spec["canvas"], xy)
    tv.require(tv.digest(source) == context["source_sha256"], "处理时原片发生变化")
    record = dict(context=tv.signature(context), audio=audio, files=files, renders=renders, offsets=offsets)
    tv.WRITE(work/"prepared.json", record)
    return work


def prepared(root, board, edit, version):
    tv.require(re.fullmatch("v[0-9]{3,}", version), "指定补画工作版，如 v001")
    work = tv.asset(root, "revisions/finish/" + version)
    context, source = basis(root, board, edit)
    record = tv.READ(tv.asset(work, "prepared.json"))
    tv.require(tv.READ(tv.asset(work, "plan.json")) == context and record["context"] == tv.signature(context),
               "补画计划或原片已变化，请重新 prepare")
    spec = context["plan"]
    needed = {f"g{i+1:03}/guide.png" for i in range(len(spec["groups"]))}
    for i, g in enumerate(spec["groups"], 1):
        if "control" in g:
            needed.add(f"g{i:03}/control.png")
        if "matte" in g:
            needed.add(f"g{i:03}/mask.png")
    if spec["base"] == "anime":
        needed.add("base.mp4")
    if spec["reference"] == "topaz":
        needed.add("reference.mp4")
    tv.require(set(record["files"]) == needed and all(
        tv.digest(tv.asset(work, name)) == digest for name, digest in record["files"].items()),
        "底片、参照或导图发生变化，请另建工作版")
    tv.require(record["audio"] == audio_hash(source), "来源音轨不符")
    return work, source, spec, record


def sheet(root, work, i, group, record, *, render=False):
    folder = tv.asset(work, f"g{i:03}")
    dest, receipt = tv.asset(folder, "ink.png"), tv.asset(folder, "draw.json")
    guide = folder/"guide.png"
    if render and not receipt.exists():
        if group["model"] == "external":
            # Use the explicitly supplied sheet. No remote service is called.
            file = tv.asset(root, group["replacement"])
            with file.open("rb") as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            info = dict(model="external", artist=group["artist"], reason=group["reason"],
                        input_sha256=tv.digest(guide), sha256=tv.digest(dest))
        else:
            info = ink.generate(guide, dest, group["model"], prompt(group), *group["size"], group["seed"],
                                **condition(group, folder))
        if group.get("guard"):
            info["geometry"] = geometry().compare(guide, dest, math.isqrt(len(group["cells"])))
        tv.WRITE(receipt, dict(prepared=tv.signature(record), result=info))
    tv.require(receipt.is_file() and dest.is_file(), f"第 {i} 组尚未补画")
    entry = tv.READ(receipt)
    info = entry["result"]
    check_png(dest)
    for role in ("control", "mask"):
        if role in condition(group, folder):
            tv.require(info.get(role+"_sha256") == record["files"][f"g{i:03}/{role}.png"], "控制图或蒙版与生成记录不符")
    if group.get("guard"):
        tv.require("geometry" in info, "缺少画稿轮廓检查")
    tv.require(entry["prepared"] == tv.signature(record) and info["model"] == group["model"]
               and info["input_sha256"] == record["files"][f"g{i:03}/guide.png"]
               and info["sha256"] == tv.digest(dest) and info.get("graph") == group.get("graph")
               and info["sha256"] == group.get("replacement_sha256", info["sha256"]),
               f"第 {i} 组画稿或生成记录与依据不符")
    return dest, tv.signature(entry)


def draw(root, board, version, group=None):
    work, _, spec, record = prepared(root, board, tv.edl(root, board), version)
    groups = spec["groups"]
    tv.require(group is None or 1 <= group <= len(groups), "组号从 1 开始且不能越界")
    return [sheet(root, work, i, g, record, render=True)[0].relative_to(root).as_posix()
            for i, g in enumerate(groups, 1) if group is None or i == group]


def inputs(root, board, edit, version):
    work, source, spec, record = prepared(root, board, edit, version)
    rows = [sheet(root, work, i, g, record) for i, g in enumerate(spec["groups"], 1)]
    proof = dict(version=version, prepared=tv.signature(record), sheets=[sig for _, sig in rows])
    base = work/"base.mp4" if spec["base"] == "anime" else source
    return source, base, spec, record, [p for p, _ in rows], proof


def comparisons(base, film, spec):
    """Include the transition into and out of each repair, staying inside the shot."""
    rows = []
    for i, group in enumerate(spec["groups"], 1):
        cells = group["cells"]
        a, b = cells[0]["span"][0], cells[-1]["span"][1]
        frames = {a, b-1, *(cell["frame"] for cell in cells)}
        if a and a not in spec["cuts"]:
            frames.add(a-1)
        if b < spec["frames"] and b not in spec["cuts"]:
            frames.add(b)
        frames = sorted(frames)
        w, h, x, y = group["crop"]
        selects = "+".join(f"eq(n,{f})" for f in frames)
        scale = min(1, 340/max(w, h))
        filt = (f"select='{selects}',crop={w}:{h}:{x}:{y},"
                f"scale={max(1, round(w*scale))}:{max(1, round(h*scale))}:in_color_matrix=bt709:in_range=tv:out_range=full,"
                f"format=rgb24,tile={len(frames)}x1")
        graph = f"[0:v]{filt}[a];[1:v]{filt}[b];[a][b]vstack"
        dest = film.with_name(f"compare-{i:03}.png")
        sp.run(["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-n", "-i", base, "-i", film,
                "-filter_complex", graph, "-frames:v", "1", "-update", "1", dest], check=True)
        check_png(dest)
        rows.append(dict(group=i, file=dest.name, frames=frames, sha256=tv.digest(dest)))
    return rows


def audit_geometry(base, film, spec, offsets, mattes=None):
    """Compare the encoded repair against its own moving plate, including both joins."""
    held = set(spec.get("holds", []))

    def pairs(x, y, w, h, first, end, shifts, regions, details):
        # Do not materialize both HD films. A neighboring exposure can be outside
        # the mask but is still needed to test the transition back to the plate.
        readers = [patch._luma(path, *spec["canvas"], end) for path in (base, film)]
        for n, (original, drawn) in enumerate(zip(*readers, strict=True)):
            if n not in held or n == 0:
                exposed = original
            if n >= first:
                dx, dy = shifts[n-first]
                left = max(0, min(x+dx, spec["canvas"][0]-w))
                top = max(0, min(y+dy, spec["canvas"][1]-h))
                area = (slice(top, top+h), slice(left, left+w))
                if n in regions:
                    # The patch may be partly off screen. Match only the visible
                    # part of the matte, in its true position after tracking.
                    x0, y0 = max(0, x+dx), max(0, y+dy)
                    x1 = min(spec["canvas"][0], x+dx+w)
                    y1 = min(spec["canvas"][1], y+dy+h)
                    visible = regions[n][y0-y-dy:y1-y-dy, x0-x-dx:x1-x-dx]
                    detail = geometry().detail(exposed[y0:y1, x0:x1], drawn[y0:y1, x0:x1], visible)
                    details.append(dict(frame=n, **detail))
                yield exposed[area], drawn[area]

    checks = []
    for i, (g, placement) in enumerate(zip(spec["groups"], offsets, strict=True), 1):
        if not g.get("guard"):
            continue
        w, h, x, y = g["crop"]
        a, b = g["cells"][0]["span"][0], g["cells"][-1]["span"][1]
        first = a-1 if a and a not in spec["cuts"] else a
        end = b+1 if b < spec["frames"] and b not in spec["cuts"] else b
        shifts = [placement[0]]*(a-first) + placement + [placement[-1]]*(end-b)
        regions, details = {}, []
        if mattes and mattes[i-1] is not None:
            masks = matte_tools().cells(mattes[i-1], g)
            for c, mask in zip(g["cells"], masks, strict=True):
                regions.update(dict.fromkeys(range(*c["span"]), mask))
        report = geometry().compare_sequence(pairs(x, y, w, h, first, end, shifts, regions, details))
        if details:
            report.update(details=details, ok=report["ok"] and all(d["ok"] for d in details))
        tv.require(len(report["cells"]) == end-first, "轮廓检查未覆盖全部帧")
        checks.append(dict(group=i, first=first, end=end, **report))
    return dict(ok=bool(checks) and all(c["ok"] for c in checks), groups=checks)


def compose(root, board, version):
    edit = tv.edl(root, board)
    source, base, spec, record, sheets, proof = inputs(root, board, edit, version)
    work = tv.asset(root, "revisions/finish/"+version)
    guarded = any(g.get("guard") for g in spec["groups"])
    mattes = [work/f"g{i:03}/mask.png" if "matte" in g else None for i, g in enumerate(spec["groups"], 1)]
    out = tv.version(work, "checks") if guarded else tv.version(root, "exports")
    film = out/"film.mp4"
    if sheets or spec["holds"]:
        meta = patch.compose(base, source, film, spec["groups"], sheets, record["offsets"], spec["holds"],
                             mattes=mattes)
    else:
        shutil.copyfile(base, film)
        meta = dict(copy="base.mp4")
    media = check_plate(film, spec, record["audio"])
    if guarded:
        report = audit_geometry(base, film, spec, record["offsets"], mattes)
        tv.WRITE(out/"geometry.json", report)
        tv.require(report["ok"], f"轮廓检查未通过，候选片保留在 {out}。请检查 geometry.json，缩小蒙版或留用底片")
        meta["geometry_sha256"] = tv.digest(out/"geometry.json")
        meta["mattes"] = [tv.digest(m) if m else None for m in mattes]
        dest = tv.version(root, "exports")
        for path in (film, out/"geometry.json"):
            path.rename(dest/path.name)
        out.rmdir()
        out, film = dest, dest/"film.mp4"
    meta["comparisons"] = comparisons(base, film, spec)
    proof.update(composite=tv.signature(meta), sha256=media["sha256"], mode=spec["mode"])
    tv.WRITE(out/"composite.json", meta)
    tv.WRITE(out/"edit.json", dict(edit, finish=proof))
    tv.WRITE(out/"media.json", media)
    tv.WRITE(out/"review.json", tv.film_form(root, board, media, tv.FILM_CHECKS+" "+CHECKS, out.name))
    return out


def verify_inputs(root, board, edit, path, stored):
    version = stored["finish"]["version"]
    _, _, spec, record, _, proof = inputs(root, board, edit, version)
    tv.require(spec["mode"] == "final", "Klein 预览版不可用于正式交付")
    media = check_plate(path/"film.mp4", spec, record["audio"])
    meta = tv.READ(path/"composite.json")
    if any(g.get("guard") for g in spec["groups"]):
        report = tv.asset(path, "geometry.json")
        tv.require(meta.get("geometry_sha256") == tv.digest(report) and tv.READ(report)["ok"],
                   "轮廓验收记录缺失或变化")
    for row in meta["comparisons"]:
        tv.require(tv.digest(tv.asset(path, row["file"])) == row["sha256"], "审片对照图发生变化")
    proof.update(composite=tv.signature(meta), sha256=media["sha256"], mode="final")
    tv.require(stored == dict(edit, finish=proof), "补画、合成或剪辑依据已经变化")
    data = tv.review(path/"review.json", media, tv.FILM_CHECKS+" "+CHECKS)
    for i, g in enumerate(spec["groups"], 1):
        a, b = g["cells"][0]["span"][0], g["cells"][-1]["span"][1]
        tv.require(any(a <= e["frame"] < b for e in data["evidence"]), f"第 {i} 组缺少区间内的审片证据")
    return media, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    for name in ("plan", "prepare", "draw", "compose"):
        sub = commands.add_parser(name)
        sub.add_argument("task")
        if name == "plan":
            digest.add_options(sub)
        if name in ("draw", "compose"):
            sub.add_argument("version")
        if name == "draw":
            sub.add_argument("--group", type=int)
    args = parser.parse_args()
    if args.command == "doctor":
        from importlib.util import find_spec
        tools = {m: ink.doctor(m) for m in MODELS.values()}
        tools.update({m: enhance.doctor(m) for m in ("anime", "topaz")})
        missing = [m for m in ("PIL", "numpy", "scipy") if find_spec(m) is None]
        missing += [m for m in ("ffmpeg", "ffprobe") if not shutil.which(m)]
        ok = not missing and all(t["ok"] for t in tools.values())
        tv.tasks.emit(dict(ok=ok, missing=missing, tools=tools, optional_control=ink.doctor("qwen", control=True)))
        return 0 if ok else 1
    root = tv.project(args.task)
    with tv.tasks.edit_lock(root.parent), tv.tasks.edit_lock(root):
        board = tv.READ(tv.asset(root, "drafts/board.json"))
        tv.check(board)
        if args.command == "plan":
            result, _ = basis(root, board, tv.edl(root, board))
        elif args.command == "prepare":
            result = dict(work=prepare(root, board).relative_to(root).as_posix())
        elif args.command == "draw":
            result = dict(sheets=draw(root, board, args.version, args.group))
        else:
            result = dict(film=(compose(root, board, args.version)/"film.mp4").relative_to(root).as_posix())
    brief = args.command == "plan" and digest.compact(root, args.review_output)
    digest.emit(args.command, result, brief)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, sp.CalledProcessError) as error:
        sys.exit(f"TV finish: {error}")
