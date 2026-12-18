"""Compare archived 24 fps cuts, locating motion changes for review without scoring them."""
from __future__ import annotations

import argparse
import json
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


def exposure(source, keys, start):
    skips = [dict(frame=start+i, before=prev, after=cur)
             for i, (prev, cur) in enumerate(zip(keys, keys[1:]), 1)
             if cur < prev or cur - prev > 1]
    return dict(source=source, unique=len(set(keys)), skips=skips, **motion.holds(keys, start))


def analyze(changes, spans, cuts, mapping):
    """Split before looking for a pause between two large steps. Revisit *every* join."""
    segments, joins, pauses = [], [], []
    last_edges, reuse = {}, []
    owners = [sid for sid, (a, b) in spans.items() for _ in range(b-a)]
    for a, b in zip(cuts, cuts[1:] + [len(changes)]):
        sid = owners[a]
        if a:
            left = segments[-1]
            joins.append(dict(frame=a, left=left["id"], right=sid,
                              change=round(changes[a], 5),
                              review=[max(left["range"][0], a-tv.FPS), min(b, a+tv.FPS)]))
        steps = changes[a+1:b]
        peak = a + 1 + int(np.argmax(steps)) if steps else None
        segment = dict(id=sid, range=[a, b], peak_frame=peak,
                       peak_change=round(changes[peak], 5) if steps else None,
                       near_still_pairs=sum(d < STILL for d in steps))
        if sid in mapping:
            source, keys = mapping[sid]
            offset = spans[sid][0]
            selected = keys[a-offset:b-offset]
            segment["exposure"] = exposure(source, selected, a)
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
    data = analyze(gray_changes(movie, count), spans, starts, mapping)
    tv.require(tv.digest(movie) == sha and all(tv.digest(tv.asset(root, s)) == digest
               for s, digest in hashes.items()), "检测期间成片或输入发生变化")
    return dict(task=root.name, version=version, sha256=sha, inputs=hashes, frames=count,
                fps=tv.FPS, canvas=[width, height], timing=timing, **data)


def summary(data):
    return dict(task=data["task"], version=data["version"], frames=data["frames"],
                cuts=len(data["joins"]), pause_counts=data["pause_counts"],
                reused_edges=len(data["edge_reuse"]),
                strong_frames=[p["frame"] for p in data["pauses"] if p["threshold"] == STEPS[-1]])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("version")
    parser.add_argument("--timing", help="剪入后的上游曝光表，路径相对本任务")
    parser.add_argument("--cuts", help="附加切点数组，含 0，路径相对本任务")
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
                  metrics=dict(gray=[WIDTH, HEIGHT], still_below=STILL, adjacent_above=STEPS),
                  note="逐格 change[i] 为 F(i-1) 到 Fi 的平均灰差。切点另列，区间含头不含尾。"
                       "曝光来自可选上游表，未提供的镜段不推算源姿势。仅作定位，按实际动作对齐复看。",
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
