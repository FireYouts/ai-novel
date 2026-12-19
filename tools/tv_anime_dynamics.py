"""Compare archived 24 fps cuts, locating motion changes for review without scoring them."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import PureWindowsPath
import re
import subprocess
import sys

import numpy as np

if __package__:
    from . import tv_anime as tv, tv_anime_motion as motion, tv_anime_scan as scan
else:
    import tv_anime as tv, tv_anime_motion as motion, tv_anime_scan as scan


# Keep these aligned with the published comparison of the six Astra shorts.
WIDTH, HEIGHT = 224, 112
STILL = .1
STEPS = (2.5, 5, 10)
LONG_HOLD = 4
CUT_STEP = 30
CUT_FACTOR = 3


def gray_changes(movie, count):
    """Index i measures i-1 -> i, including the transition at a cut."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-threads", "4", "-i", str(movie),
           "-map", "0:v:0", "-vf", f"scale={WIDTH}:{HEIGHT}", "-fps_mode", "passthrough",
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    result, previous = [None], None
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            for i in range(count):
                raw = proc.stdout.read(WIDTH * HEIGHT)
                tv.require(len(raw) == WIDTH * HEIGHT, f"缺少画面 F{i}")
                image = np.frombuffer(raw, dtype=np.uint8).astype(np.int16)
                if previous is not None:
                    result.append(float(np.abs(image - previous).mean()))
                previous = image
            tv.require(not proc.stdout.read(1) and proc.wait() == 0, "帧数或解码异常")
        finally:
            if proc.poll() is None:
                proc.kill()
    return result


def layout(edit, count, extra_cuts):
    """Use the selected edit, not the possibly changed board or untrimmed take."""
    tv.require(type(edit["frames"]) is int and edit["frames"] == count > 0, "剪辑总帧数不符")
    spans = {}
    start = 0
    for row in edit["shots"]:
        sid = row["id"]
        tv.require(re.fullmatch(r"S[0-9]{2,}", sid) and sid not in spans, "镜号格式无效或重复")
        begin, end = row["use"]
        tv.require(type(begin) is type(end) is int and 0 <= begin < end, f"{sid} 选段无效")
        stop = start + end - begin
        spans[sid] = (start, stop)
        start = stop
    tv.require(start == count, "选段长度之和与成片不符")
    if extra_cuts is not None:
        scan.validate_cuts(extra_cuts, count)
    cuts = sorted({a for a, _ in spans.values()}.union(extra_cuts or []))
    return spans, cuts


def read_timing(table, spans):
    """One user-supplied source key per composited frame. Source names are opaque."""
    mapping = {}
    for name, item in table.items():
        sid = f"S{int(name):02}" if name.isdecimal() else name
        tv.require(sid in spans and sid not in mapping, f"曝光表镜号重复或未剪入 {name}")
        a, b = spans[sid]
        source, keys = item["source"], item["frames"]
        tv.require(isinstance(source, str) and source.strip(), f"{sid} 需要上游来源")
        tv.require(isinstance(keys, list) and len(keys) == b - a and
                   all(type(k) is int and k >= 0 for k in keys), f"{sid} 源帧号或剪入长度不符")
        mapping[sid] = (source, keys)
    return mapping


def _holds(keys, start, cuts):
    # A declared cut ends an exposure even when the two sides use the same drawing.
    if cuts:
        part = 0
        separated = []
        for i, key in enumerate(keys, start):
            if i in cuts:
                part += 1
            separated.append((part, key))
        keys = separated
    return motion.holds(keys, start)


def exposure(source, keys, start, cuts=()):
    skips = [dict(frame=start+i, before=prev, after=cur)
             for i, (prev, cur) in enumerate(zip(keys, keys[1:]), 1)
             if start+i not in cuts and (cur < prev or cur - prev > 1)]
    return dict(source=source, unique=len(set(keys)), skips=skips, **_holds(keys, start, cuts))


def _cell(parent, item, count, allow_bridge):
    """Return (source, frame number or interpolation, drawing). Do not infer order from art names."""
    if type(item) is int:
        tv.require(0 <= item < count, "摄影表中的母片帧号越界")
        return parent, item, None
    if allow_bridge and isinstance(item, list):
        tv.require(len(item) == 4 and all(type(n) is int for n in item)
                   and 0 <= item[0] < item[1] < count and 0 < item[2] < item[3], "补帧依据有误")
        return parent, tuple(item), None
    tv.require(isinstance(item, str) and item.lower().endswith(".png")
               and not PureWindowsPath(item).anchor and ".." not in PureWindowsPath(item).parts,
               "摄影表需要原帧号或任务内 PNG")
    png = item.replace("\\", "/")
    take = re.fullmatch(r"inputs/takes/(S[0-9]{2,}/v[0-9]{3,})/F([0-9]+)\.png", png)
    if take:
        return f"results/{take[1]}/take.mp4", int(take[2]), png
    legacy = re.fullmatch(r"(inputs/takes/S[0-9]{2,})/F([0-9]+)\.png", png)
    if legacy:
        return legacy[1], int(legacy[2]), png
    return "drawing", None, png


def _origin(cell):
    source, number, png = cell
    result = dict(source=source)
    if png:
        result["png"] = png
    if isinstance(number, tuple):
        result["bridge"] = list(number)
    elif number is not None:
        result["frame"] = number
    return result


def exposure_risks(render, *, use=None, timing=None, changes=None, planned_cuts=(),
                   offset=0, source="take"):
    """Pure, one shot. timing maps output to take frames, overriding the default range(*use).

    changes is optional [None, delta1, ...] in output order. offset and planned_cuts are
    output frame coordinates. All intervals are half open. Findings are review cues only.
    """
    count = render["frames"]
    tv.require(type(count) is int and count > 0 and type(offset) is int and offset >= 0,
               "帧数或起帧无效")
    a, b = use if use is not None else (0, count)
    tv.require(type(a) is type(b) is int and 0 <= a < b <= count, "曝光选段越界")
    keys = list(range(a, b)) if timing is None else list(timing)
    tv.require(keys and all(type(k) is int and a <= k < b for k in keys), "剪辑曝光帧号越界")
    cuts = set(planned_cuts)
    tv.require(all(type(i) is int and offset <= i < offset+len(keys) for i in cuts),
               "计划切点不在选段内")
    if changes is not None:
        tv.require(len(changes) == len(keys) and all(
            isinstance(d, (int, float)) and math.isfinite(d) and d >= 0 for d in changes[1:]),
            "灰差长度或数值错误")
    mode = render.get("mode")
    if mode in ("cel_correction", "motion_repair") or "exposures" in render:
        sheet, parent = render.get("exposures"), render.get("parent")
        tv.require(isinstance(sheet, list) and len(sheet) == count, "修正拍次曝光表长度错误")
        tv.require(isinstance(parent, str) and re.fullmatch(r"results/S[0-9]{2,}/v[0-9]{3,}", parent),
                   "母拍次路径无效")
        cells = [_cell(parent+"/take.mp4", sheet[k], count, mode == "motion_repair") for k in keys]
    else:
        cells = [(source, k, None) for k in keys]
    risks = []
    hold = 1
    for i in range(1, len(keys)):
        frame = offset+i
        left, right = cells[i-1], cells[i]
        if frame in cuts:
            hold = 1
            continue
        delta = changes[i] if changes is not None else None
        kinds = []
        if left[0] != right[0]:
            kinds.append("source_switch")
        elif type(left[1]) is type(right[1]) is int and right[1]-left[1] not in (0, 1):
            kinds.append("source_skip")
        if left != right and hold >= LONG_HOLD:
            if delta is None:
                kinds.append("long_hold")
            elif delta >= STEPS[-1]:
                kinds.append("hold_jump")
        if delta is not None and delta >= CUT_STEP:
            # Isolated large step, not an extended pan. Never compare across a planned edit.
            adjacent = [changes[j] for j in (i-1, i+1)
                        if 0 < j < len(keys) and offset+j not in cuts]
            if delta >= CUT_FACTOR * max(adjacent, default=0):
                kinds.append("possible_cut")
        if kinds:
            risks.append(dict(frame=frame, take_frame=keys[i], kinds=kinds, hold=hold,
                              change=round(delta, 5) if delta is not None else None,
                              before=_origin(left), after=_origin(right)))
        hold = hold+1 if left == right else 1
    return dict(manual_review_required=True, planned_cuts=sorted(cuts),
                exposure=exposure(source, keys, offset, cuts),
                source_exposure=dict(unique=len(set(cells)), **_holds(cells, offset, cuts)),
                risks=risks)


def _archived_sources(root, edit, spans, mapping, hashes):
    """Use the edit's frozen take versions. Never substitute the live board or latest selection."""
    plan = edit.get("master", {}).get("cut_plan", {}).get("exposures", {})
    renders, planned = {}, set()
    for row in edit["shots"]:
        sid, version = row["id"], row.get("version")
        if not version:
            continue  # Legacy EDL with opaque sources.
        tv.require(re.fullmatch(r"v[0-9]{3,}", version), "拍次版本无效")
        folder = f"results/{sid}/{version}"
        source = folder+"/take.mp4"
        if sid not in mapping:
            a, b = row["use"]
            keys = plan.get(sid, list(range(a, b)))
            tv.require(isinstance(keys, list) and len(keys) == b-a and
                       all(type(k) is int and a <= k < b for k in keys), f"{sid} 剪辑摄影表无效")
            mapping[sid] = (source, keys)
        elif mapping[sid][0].replace("\\", "/") != source:
            continue  # An explicit unrelated table is still valid, but not a take index.
        # The take may start later in this edit or have been retimed. Map a declared
        # cut to the first appearance of its incoming frame, never to a repeat.
        name = folder+"/input.json"
        path = tv.asset(root, name)
        if path.is_file():
            hashes[name] = tv.digest(path)
            direction = tv.READ(path).get("shot", {}).get("direction")
            if isinstance(direction, dict) and "cuts" in direction:
                declared = direction["cuts"]
                tv.require(isinstance(declared, list) and all(type(i) is int and i >= 0 for i in declared),
                           f"{sid} 镜内切点无效")
                keys = mapping[sid][1]
                planned.update(spans[sid][0]+keys.index(i) for i in declared if i in keys)
        name = folder+"/render.json"
        path = tv.asset(root, name)
        if not path.is_file():
            continue
        hashes[name] = tv.digest(path)
        render = tv.READ(path)
        if render.get("mode") == "External" and "frames" not in render:
            name = folder+"/media.json"
            path = tv.asset(root, name)
            if path.is_file():
                hashes[name] = tv.digest(path)
                render["frames"] = tv.READ(path)["frames"]
        if "frames" in render or render.get("mode") in ("cel_correction", "motion_repair"):
            renders[sid] = render
    return renders, planned


def _totals(segments, field):
    rows = [s for s in segments if field in s]
    return dict(shots=len({s["id"] for s in rows}),
                repeated_shots=len({s["id"] for s in rows if s[field]["repeats"]}),
                frames=sum(s[field]["frames"] for s in rows),
                repeats=sum(s[field]["repeats"] for s in rows),
                longest_hold=max((s[field]["longest_hold"] for s in rows), default=0))


def analyze(changes, spans, cuts, mapping, renders=None):
    """Split before looking for a pause between two large steps. Revisit *every* join."""
    segments, joins, pauses, risks = [], [], [], []
    last_edges, reuse = {}, []
    owners = [sid for sid, (a, b) in spans.items() for _ in range(b-a)]
    for a, b in zip(cuts, cuts[1:] + [len(changes)]):
        sid = owners[a]
        if a:
            left = segments[-1]
            joins.append(dict(frame=a, left=left["id"], right=sid, planned_inside_shot=left["id"] == sid,
                              change=round(changes[a], 5),
                              review=[max(left["range"][0], a-tv.FPS), min(b, a+tv.FPS)]))
        steps = changes[a+1:b]
        peak = a + 1 + int(np.argmax(steps)) if steps else None
        segment = dict(id=sid, range=[a, b], peak_frame=peak,
                       peak_change=round(changes[peak], 5) if steps else None,
                       near_still_pairs=sum(d < STILL for d in steps))
        offset = spans[sid][0]
        source, keys = mapping.get(sid, ("unknown", range(spans[sid][1]-offset)))
        selected = keys[a-offset:b-offset]
        render = (renders or {}).get(sid)
        # Unknown sources can still be checked for visual jumps. Do not invent drawing counts.
        findings = exposure_risks(render if render is not None else dict(frames=max(selected)+1),
                                  source=source, timing=selected, changes=changes[a:b], offset=a)
        risks.extend(dict(id=sid, **item) for item in findings["risks"])
        if render is not None:
            segment["source_exposure"] = findings["source_exposure"]
        if sid in mapping:
            segment["exposure"] = findings["exposure"]
            # Compare the last frame of a prior shot even when a cutaway intervened.
            previous = last_edges.get((source, selected[0]))
            if previous is not None:
                reuse.append(dict(source=source, key=selected[0], before=previous, after=a))
            last_edges[source, selected[-1]] = b - 1
        segments.append(segment)
        for i in range(a+2, b-1):
            before, middle, after = changes[i-1:i+2]
            smaller = min(before, after)
            if middle < STILL and smaller > STEPS[0]:
                pauses.append(dict(frame=i, range=[i-2, i+2], id=sid,
                                   changes=[round(d, 5) for d in (before, middle, after)],
                                   threshold=max(t for t in STEPS if smaller > t)))
    counts = {str(t): sum(p["threshold"] >= t for p in pauses) for t in STEPS}
    return dict(segments=segments, joins=joins, edge_reuse=reuse, pauses=pauses, pause_counts=counts,
                exposure_totals={k: _totals(segments, k) for k in ("exposure", "source_exposure")},
                risks=risks, risk_counts=dict(Counter(k for item in risks for k in item["kinds"])),
                change=[None]+[round(v, 5) for v in changes[1:]])


def audit(root, version, timing=None, cuts=None):
    tv.require(re.fullmatch(r"v[0-9]{3,}", version), "成片版本示例 v001")
    base = f"exports/{version}"
    movie = tv.asset(root, f"{base}/film.mp4")
    files = [f"{base}/edit.json", f"{base}/media.json"] + [s for s in (timing, cuts) if s]
    hashes = {s: tv.digest(tv.asset(root, s)) for s in files}
    edit, media = (tv.READ(tv.asset(root, s)) for s in files[:2])
    sha = tv.digest(movie)
    tv.require(media["sha256"] == sha, "成片哈希与归档不符")
    count, width, height = scan.probe(movie)
    tv.require(media["frames"] == count and media["fps"] == tv.FPS and
               media["canvas"] == [width, height], "成片规格与归档不符")
    extra = json.loads(tv.asset(root, cuts).read_text(encoding="utf-8-sig")) if cuts else None
    tv.require(not cuts or isinstance(extra, list), "附加切点须为整数数组")
    spans, starts = layout(edit, count, extra)
    mapping = read_timing(tv.READ(tv.asset(root, timing)), spans) if timing else {}
    renders, planned = _archived_sources(root, edit, spans, mapping, hashes)
    data = analyze(gray_changes(movie, count), spans, sorted(planned.union(starts)), mapping, renders)
    tv.require(tv.digest(movie) == sha and all(tv.digest(tv.asset(root, s)) == digest
               for s, digest in hashes.items()), "检测期间成片或输入发生变化")
    return dict(task=root.name, version=version, sha256=sha, inputs=hashes, frames=count,
                fps=tv.FPS, canvas=[width, height], timing=timing, **data)


def summary(data):
    return dict(task=data["task"], version=data["version"], frames=data["frames"],
                cuts=len(data["joins"]), pause_counts=data["pause_counts"],
                exposure_totals=data["exposure_totals"], risk_counts=data["risk_counts"],
                reused_edges=len(data["edge_reuse"]),
                strong_frames=[p["frame"] for p in data["pauses"] if p["threshold"] == STEPS[-1]])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("version")
    parser.add_argument("--timing", help="可选的成片到拍次帧号表，缺省使用归档剪辑表，路径相对本任务")
    parser.add_argument("--cuts", help="已计划的镜内切点数组，含 0，路径相对本任务")
    parser.add_argument("--baseline", nargs=2, metavar=("TASK", "VERSION"))
    parser.add_argument("--baseline-timing", help="相对对照任务的曝光表")
    parser.add_argument("--baseline-cuts", help="相对对照任务的附加切点数组")
    parser.add_argument("--out", help="本任务内新 JSON，省略时只输出至终端")
    args = parser.parse_args(argv)
    tv.require(args.baseline or not (args.baseline_timing or args.baseline_cuts), "需提供 --baseline")
    root = tv.project(args.task)
    path = tv.asset(root, args.out) if args.out else None
    if path:
        tv.require(path.suffix.lower() == ".json" and not path.exists(), "报告需要新的 JSON 文件名")
    report = dict(schema="tv-dynamics/1", manual_review_required=True,
                  metrics=dict(gray=[WIDTH, HEIGHT], still_below=STILL, adjacent_above=STEPS,
                               hold_frames=LONG_HOLD, hold_jump=STEPS[-1], cut_step=CUT_STEP,
                               cut_factor=CUT_FACTOR),
                  note="逐格 change[i] 为 F(i-1) 到 Fi 的平均灰差。切点另列，区间含头不含尾。"
                       "exposure 统计剪辑帧号，source_exposure 追到归档母片帧、补帧或原画路径。"
                       "缺少可追溯记录时不统计底图。重复指相邻复用，不代表掉帧。"
                       "risks 标记换源、跳源、停格后大变和可能切镜，仅供按动作复看。",
                  current=audit(root, args.version, args.timing, args.cuts))
    if args.baseline:
        task, version = args.baseline
        report["baseline"] = audit(tv.project(task), version, args.baseline_timing, args.baseline_cuts)
        report["same_edit_ranges"] = (
            [(s["id"], s["range"]) for s in report["current"]["segments"]] ==
            [(s["id"], s["range"]) for s in report["baseline"]["segments"]])
    if not path:
        return report
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
    return dict(report=args.out, manual_review_required=True,
                **{k: summary(report[k]) for k in ("current", "baseline") if k in report})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(main(), ensure_ascii=False, allow_nan=False, separators=(",", ":")))
    except (OSError, TypeError, ValueError, LookupError, subprocess.SubprocessError) as exc:
        sys.exit(f"运动复核失败。{exc}")
