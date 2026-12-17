"""Read-only exposure and luminance audit for one or more archived TV animation cuts."""
from __future__ import annotations

import argparse
from itertools import groupby
import json
import re
import subprocess
import sys

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def sources(root, item):
    """Resolve the selected frames against this take's records, never the current board."""
    sid, version = item["id"], item["version"]
    tv.require(re.fullmatch(r"S[0-9]{2,}", sid) and re.fullmatch(r"v[0-9]{3,}", version),
               "镜号或素材版本无效")
    folder = f"results/{sid}/{version}"
    render = tv.READ(tv.asset(root, f"{folder}/render.json"))
    start, end = item["use"]
    if render.get("mode") == "External":
        # V3 imports record the source in render.json and the decoded take in media.json.
        count = tv.READ(tv.asset(root, f"{folder}/media.json"))["frames"]
        tv.require("frames" not in render or render["frames"] == count,
                   f"{folder} 导入帧数与实测不符")
    else:
        count = render["frames"]
    tv.require(type(start) is type(end) is type(count) is int and 0 <= start < end <= count,
               f"{folder} 选段越界")
    if "exposures" not in render:
        tv.require(render.get("mode") not in ("cel_correction", "motion_repair"), f"{folder} 缺少修正曝光表")
        return [("frame", folder, n) for n in range(start, end)]
    sheet = render["exposures"]
    tv.require(isinstance(sheet, list) and len(sheet) == count, f"{folder} 曝光表长度错误")
    path = tv.asset(root, f"{folder}/input.json")
    hashes = tv.READ(path).get("sha256", {}) if path.is_file() else {}
    parent = render["parent"]
    tv.require(re.fullmatch(r"results/S[0-9]{2,}/v[0-9]{3,}", parent), "曝光来源版本无效")
    result = []
    for key in sheet[start:end]:
        if type(key) is int:
            tv.require(0 <= key < count, f"{folder} 原帧索引越界")
            result.append(("frame", parent, key))
        elif isinstance(key, list) and render.get("mode") == "motion_repair":
            tv.require(len(key) == 4 and all(type(v) is int for v in key)
                       and 0 <= key[0] < key[1] < count and 0 < key[2] < key[3], "补帧依据有误")
            result.append(("bridge", parent, *key))
        else:
            tv.require(isinstance(key, str) and key.lower().endswith(".png"), "曝光项须为原帧或 PNG")
            result.append(("png", hashes.get(key) or key.replace("\\", "/")))
    return result


def holds(keys, offset=0):
    """Count extra exposures, keeping the earliest longest run on ties."""
    n = len(keys)
    tv.require(n > 0, "选段中没有帧")
    repeats = longest = 0
    start = offset
    for _, group in groupby(keys):
        length = sum(1 for _ in group)
        repeats += length - 1
        if length > longest:
            longest = length
            start = offset
        offset += length
    return dict(frames=n, repeats=repeats, repeat_ratio=round(repeats / n, 6),
                longest_hold=longest, film_range=[start, start+longest])


def luma(movie, lengths):
    """One CPU decode. Drop the first delta at each cut and suppress tiny pixel fluctuations."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-hwaccel", "none", "-threads", "2",
           "-filter_threads", "1", "-i", str(movie), "-map", "0:v:0", "-vf", "scale=96:54:flags=area",
           "-pix_fmt", "gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    size = 96 * 54
    stats = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        for count in lengths:
            prev, diffs = None, []
            for _ in range(count):
                frame = proc.stdout.read(size)
                tv.require(len(frame) == size, "实际解码帧数少于剪辑表")
                if prev is not None:
                    diffs.append(sum(max(abs(a-b)-2, 0) for a, b in zip(frame, prev)) / size)
                prev = frame
            diffs.sort()
            stats.append([round(diffs[(len(diffs)*p-1)//100], 4) for p in (10, 50, 90)]
                         if diffs else None)
        tv.require(not proc.stdout.read(1), "实际解码帧数多于剪辑表")
        tv.require(proc.wait() == 0, "视频解码失败")
    return stats


def audit(root, version):
    tv.require(re.fullmatch(r"v[0-9]{3,}", version), "请指定 v005 等成片版本")
    folder = f"exports/{version}"
    edit = tv.READ(tv.asset(root, f"{folder}/edit.json"))
    movie = tv.asset(root, f"{folder}/film.mp4")
    media_path = tv.asset(root, f"{folder}/media.json")
    if media_path.is_file():
        media = tv.READ(media_path)
        tv.require(media["frames"] == edit["frames"] and media["sha256"] == tv.digest(movie),
                   f"{version} 成片与封存记录不符")
    sequence, shots, joins = [], [], []
    for row in edit["shots"]:
        keys = sources(root, row)
        if sequence and sequence[-1] == keys[0]:
            joins.append(dict(frame=len(sequence), left=shots[-1]["id"], right=row["id"]))
        shots.append(dict(id=row["id"], take=row["version"], bridges=sum(k[0] == "bridge" for k in keys),
                          **holds(keys, len(sequence))))
        sequence.extend(keys)
    tv.require(len(sequence) == edit["frames"] > 0, f"{version} 总帧数与选段不符")
    for join in joins:
        pos = join["frame"]
        a, b = pos-1, pos+1
        while a and sequence[a-1] == sequence[pos]:
            a -= 1
        while b < len(sequence) and sequence[b] == sequence[pos]:
            b += 1
        join.update(hold=b-a, film_range=[a, b])
    for shot, stats in zip(shots, luma(movie, [s["frames"] for s in shots])):
        shot["luma_p10_p50_p90"] = stats
    return dict(version=version, **holds(sequence), same_source_joins=joins, shots=shots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("versions", nargs="+")
    args = parser.parse_args()
    root = tv.project(args.task)
    return dict(task=args.task,
                method="同源 PNG 或同一版本同帧连用 L 帧算 L−1 次额外曝光。占比按总帧，整片包含同源切口。"
                       "film_range 为最长保持段的成片帧号，从 0 起，右端不含。不同来源不保证姿势不同。",
                luma="镜内相邻帧 96×54 灰度差绝对值减 2 后负数归零、取像素均值与分位数。"
                     "不含镜头首帧及切点。仅反映亮度变化，不能判定动作质量。",
                versions=[audit(root, v) for v in args.versions])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(main(), ensure_ascii=False, separators=(",", ":")))
    except (OSError, LookupError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"TV motion: {exc}")
