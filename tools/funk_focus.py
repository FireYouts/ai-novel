"""Shot-aware review of verified Funk exports. Measurements never certify artistic quality."""
from bisect import bisect_left
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from tools import funk_review, funk_sync, novel_tasks as tasks
from tools.funk_cut import integer, require, seconds

FFMPEG = funk_review.FFMPEG
PAGE = 12
W, H = 192, 108


def anchors(plan, edit, old_plan=None, old_edit=None):
    """Include both sides of cuts and distinct planned exposures around important actions."""
    labels = defaultdict(set)
    for shot in plan["shots"]:
        a, b = shot["start"], shot["end"] - 1
        for f, name in ((a, "入"), ((a+b)//2, "中"), (b, "出")):
            labels[f].add(name)
    for beat in edit["beats"]:
        labels[beat["frame"]].add(beat["event"])
        if "action_frame" not in beat:
            continue
        n = beat["action_frame"]
        labels[n].add("动作标记")
        shot = next(s for s in plan["shots"] if s["start"] <= n < s["end"])
        indices = shot["indices"]
        for step in (-1, 1):
            i = n - shot["start"]
            j = i + step
            while 0 <= j < len(indices) and indices[j] == indices[i]:
                j += step
            if 0 <= j < len(indices):
                labels[shot["start"] + j].add("相邻源画")
    for seg in edit["music"][1:]:
        for n in (seg["frame"]-1, seg["frame"]):
            labels[n].add("拼曲")
    reverse = []
    if old_plan is not None:
        # A deleted shot may have no matching cut or beat in the selected version.
        cuts = {s["start"] for s in plan["shots"][1:]}
        for point in funk_review.windows(old_plan, old_edit, plan, edit):
            if "切镜" not in point["labels"]:
                continue
            here = point["baseline"]
            if here and here["frame"] in cuts:
                continue
            frame = here["frame"] if here else None
            reverse.append(dict(old_frame=point["frame"], frame=frame,
                                song_s=round(point["song_s"], 7), reason=point.get("unmatched")))
            if frame is not None:
                labels[frame].add("对照版切点")
                if frame:
                    labels[frame-1].add("对照版切前")
    return labels, reverse


def blocks(plan):
    """Partition the movie once, preferring nearby cuts. Boundaries are half-open."""
    start, fps, total = 0, plan["fps"], plan["frames"]
    cuts = [s["start"] for s in plan["shots"]]
    result = []
    while start < total:
        if total-start <= 6*fps:
            end = total
        else:
            goal = start + 4*fps
            nearby = [x for x in cuts if abs(x-goal) <= fps]
            end = min(nearby, key=lambda x: abs(x-goal), default=goal)
        result.append(dict(first=start, stop=end, start_s=round(start/fps, 7), end_s=round(end/fps, 7)))
        start = end
    return result


def coverage(data, plan, seen):
    """Report gaps in supplied observations, never assume that requests were fulfilled."""
    cur = data["current"]
    require(seen["sha256"] == cur["sha256"], "实看记录不是这份导出")
    if seen.get("pages"):
        require(seen.get("index_sha256") == _index_hash(data), "使用组图页号时需匹配本次取样索引")
    frames = set()
    for number in seen.get("pages", []):
        require(integer(number) and 1 <= number <= len(data["pages"]), "实看页号越界")
        frames.update(data["pages"][number-1]["frames"])
    for f in seen.get("frames", []):
        require(integer(f) and 0 <= f < cur["frames"], "实看画格越界")
        frames.add(f)
    ordered = sorted(frames)
    duration = round(cur["frames"]/cur["fps"], 7)
    audio = []
    joint = []
    for key in ("audio_s", "joint_s"):
        for a, b in seen.get(key, []):
            require(seconds(a) and seconds(b) and a < b <= duration, "实听时间越界")
            audio.append((a, b))
            if key == "joint_s":
                joint.append((a, b))
    until, gaps = 0, []
    for a, b in sorted(audio):
        if a > until:
            gaps.append([until, a])
        until = max(until, b)
    if until < duration:
        gaps.append([until, duration])
    unseen = [s["id"] for s in plan["shots"]
              if bisect_left(ordered, s["start"]) == bisect_left(ordered, s["end"])]
    markers = {n for w in data["windows"] for beat in w["beats"]
               for n in (beat["frame"], beat.get("action_frame", beat["frame"]))}
    return dict(reported_frames=len(frames), unseen_shots=unseen, audio_gaps_s=gaps,
                missing_samples=[row["frame"] for row in data["samples"] if row["frame"] not in frames],
                markers_outside_joint_s=[n for n in sorted(markers) if not any(
                    a <= round(n/cur["fps"], 7) < b for a, b in joint)])


def _selection(frames):
    # A flat list of hundreds of additions exceeds FFmpeg's expression depth.
    def group(values):
        if len(values) <= 12:
            return "+".join(f"eq(n,{f})" for f in values)
        mid = len(values)//2
        return f"if(lt(n,{values[mid]}),{group(values[:mid])},{group(values[mid:])})"
    return "select='" + group(frames) + "',"


def _filter(path, expression):
    if len(expression) < 20000:
        return ["-vf", expression]
    path.write_text(expression, encoding="ascii")
    return ["-/filter:v", path]


def _gray(path, temp, frames=None):
    vf = _filter(temp/"gray.filter", (_selection(frames) if frames else "") +
                 f"scale={W}:{H}:flags=area,format=gray")
    cmd = [*FFMPEG, "-noautorotate", "-i", path, "-map", "0:V:0", *vf,
           "-fps_mode", "passthrough"]
    if frames:
        cmd += ["-frames:v", str(len(frames))]
    with subprocess.Popen([*cmd, "-f", "rawvideo", "pipe:1"], stdout=subprocess.PIPE) as proc:
        while buf := proc.stdout.read(W*H):
            require(len(buf) == W*H, "亮度取样帧不完整")
            yield np.frombuffer(buf, np.uint8).reshape(H, W)
        require(proc.wait() == 0, f"无法取样 {path.name}")


def _grid(image, rect, width, height):
    x, y, w, h = rect
    cols = ((x + (np.arange(64)+.5)*w/64) * W/width).astype(int)
    rows = ((y + (np.arange(36)+.5)*h/36) * H/height).astype(int)
    return image[np.ix_(rows, cols)].astype(np.float32)


def _aperture(shot, plan):
    width, height = plan["width"], plan["height"]
    w, h = shot["rect"][2:]
    scale = min(width/w, height/h)
    return ((width-w*scale)/2, (height-h*scale)/2, w*scale, h*scale)


def picture(root, movie, media, plan, labels, temp):
    """Find within-shot jumps, then compare selected output frames to approximate crops."""
    frames = {}
    previous = None
    shots = iter(plan["shots"])
    shot = next(shots)
    peaks = {}
    count = 0
    for f, image in enumerate(_gray(movie, temp)):
        if f >= shot["end"]:
            shot = next(shots, None)
            require(shot is not None, "导出多出画面")
        if f in labels:
            frames[f] = image
        if f > shot["start"]:
            delta = float(np.abs(image.astype(np.int16)-previous).mean())
            if delta > peaks.get(shot["id"], (0,))[0]:
                peaks[shot["id"]] = (delta, f, previous, image)
        previous = image
        count += 1
    require(count == plan["frames"], "取样帧数与核验报告不符")
    # Prioritize changes inside shots, independent of the editor's intended beat list.
    changes = []
    for delta, f, before, after in sorted(peaks.values(), reverse=True)[:8]:
        changes.append(dict(frame=f, delta=round(delta, 2)))
        frames[f-1], frames[f] = before, after
        labels[f-1].add("变化前")
        labels[f].add("变化后")
    sources = defaultdict(lambda: defaultdict(list))
    samples = []
    for f in sorted(labels):
        p = funk_review._point(plan, {"beats": []}, f)
        shot = plan["shots"][p["shot"]-1]
        sample = dict(frame=f, shot=shot["id"], src=shot["src"], source_frame=p["source_frame"],
                      labels=sorted(labels[f]))
        samples.append(sample)
        sources[shot["src"]][p["source_frame"]].append(sample)
    for key, nodes in sources.items():
        source = media["videos"][key]
        indices = sorted(nodes)
        stream = _gray(root/source["path"], temp, indices)
        for idx, image in zip(indices, stream, strict=True):
            for row in nodes[idx]:
                shot = plan["shots"][row["shot"]-1]
                ref = _grid(image, shot["rect"], source["width"], source["height"])
                actual = _grid(frames[row["frame"]], _aperture(shot, plan), plan["width"], plan["height"])
                row["luma_mae"] = round(float(np.abs(actual-ref).mean()), 2)
    return samples, changes


def _sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def _audio_hash(path):
    pcm = subprocess.check_output([*FFMPEG, "-i", path, "-map", "0:a:0", "-ac", "2", "-ar", "48000",
                                   "-af", "asetpts=N/SR/TB", "-f", "f32le", "pipe:1"])
    require(pcm, "对照版缺少解码声音")
    return hashlib.sha256(pcm).hexdigest()


def _pages(movie, samples, plan, staging, temp):
    # Keep the entire canvas visible, including mattes and the edges of the crop.
    w, h = plan["width"], plan["height"]
    scale = min(384/w, 240/h)
    width, height = max(2, round(w*scale/2)*2), max(2, round(h*scale/2)*2)
    frames = [s["frame"] for s in samples]
    vf = _filter(temp/"tile.filter", _selection(frames) + f"scale={width}:{height}:flags=lanczos,"
                 "setsar=1,tile=3x4:padding=2:color=0x202020")
    subprocess.run([*FFMPEG, "-noautorotate", "-i", movie, "-map", "0:V:0",
                    *vf, "-fps_mode", "passthrough", "-q:v", "2",
                    staging/"frames-%03d.jpg"], check=True)
    pages = []
    for i in range(0, len(frames), PAGE):
        file = f"frames-{i//PAGE+1:03d}.jpg"
        pages.append(dict(file=file, frames=frames[i:i+PAGE], sha256=_sha(staging/file)))
    return pages


def _index_hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def markdown(data):
    cur = data["current"]
    fps = cur["fps"]
    lines = [f"# 逐镜复核 · {cur['version']} · {data['mode']}", "",
             f"原速听看 `{cur['file']}`，{fps} fps。以下是定位与机器测量，实看范围另记。", "",
             f"成片 SHA-256 `{cur['sha256']}` · 取样索引校验 `{_index_hash(data)}`", "",
             "## 连续听看区间", "", "按秒左闭右开。可整片读完时无需另切文件。", "",
             "　".join(f"{b['start_s']:.4f}–{b['end_s']:.4f}" for b in data["blocks"]), "",
             "## 先找意料之外的变化", "",
             "镜内亮度变化较大的相邻帧，按每镜峰值选取。请先描述看到和听到的变化，再核对镜表。", "",
             "　".join(f"f{p['frame']-1}→{p['frame']}" for p in data["changes"]) or "未检出亮度变化", "",
             "原片按等比取景近似比对。下列各镜取样中亮度偏差较大的位置可能来自调色、题字、闪白、错片或画框差异。", ""]
    worst = {}
    for row in data["samples"]:
        if row["luma_mae"] > worst.get(row["shot"], {}).get("luma_mae", -1):
            worst[row["shot"]] = row
    for s in sorted(worst.values(), key=lambda x: -x["luma_mae"])[:8]:
        lines.append(f"- 第 {s['shot']} 镜 · f{s['frame']} ↔ {s['src']} 源帧 {s['source_frame']} · 灰阶均差 {s['luma_mae']}")
    sync = data["sync"]
    lines += ["", "## 声音", "",
              f"按计划音源对照解码采样。{len(sync['windows'])} 个区间中有 {sync['reliable_windows']} 个可估计偏移。"
              "正值表示成片偏晚。容器起点另看技术报告，仍要听拟音、音色和余响。", ""]
    lines.append("各窗详见 focus.json。以下单列有偏移或无法估计的区间。")
    for row in sync["windows"]:
        if row["lag_samples"] == 0:
            continue
        desc = row["reason"] or f"{row['lag_ms']:+.3f} ms"
        lines.append(f"- {row['start_s']:.3f}–{row['end_s']:.3f} 秒 · {desc}")
    if data["baseline"]:
        sound = "一致" if data["same_pcm"] else "不同，听感可能受音轨影响，比较剪法时另用同一混音"
        lines += ["", "## 对照版独有或无法唯一映射的切点", "",
                  f"对照 {data['baseline']['version']}，两版完整音轨解码为 48 kHz 双声道后{sound}。", ""]
        for row in data["reverse"]:
            dest = row["reason"] or f"本版 f{row['frame']}"
            lines.append(f"- 对照 f{row['old_frame']} → {dest}")
    lines += ["", "## 实际导出组图", "",
              "从左到右、从上到下。空格是末页补位。逐帧来源和动作标记见 [focus.json](focus.json)。", ""]
    for i, p in enumerate(data["pages"], 1):
        lines.append(f"- [第 {i} 页]({p['file']})　" + "、".join(str(n) for n in p["frames"]))
    lines += ["", "## 计划落点", "", "先从导出确认所听所见，再查下表。实际偏移另记。切点明细在 focus.json。", ""]
    for p in data["windows"]:
        if p["beats"] or "拼曲" in p["labels"]:
            lines.append(f"- {'、'.join(p['labels'])} · {funk_review._location(p)}")
    for info in (cur, data["baseline"]):
        if info:
            lines.extend(f"- {info['version']} · {warning}" for warning in info["warnings"])
    return "\n".join(lines) + "\n"


def write_focus(root, target, data, media, plan, edit, old_plan=None, old_edit=None):
    if target.exists():
        existing = tasks.read_json(tasks.local_path(target, target/"focus.json"))
        require(all(existing[k] == v for k, v in data.items())
                and existing["pages"] and all(
                    _sha(tasks.local_path(target, target/f"frames-{i:03d}.jpg")) == page["sha256"]
                    and page["file"] == f"frames-{i:03d}.jpg"
                    for i, page in enumerate(existing["pages"], 1))
                and tasks.local_path(target, target/"focus.md").read_text(encoding="utf8") == markdown(existing),
                "已有逐镜复核文件变化，请保留原件并核对版本")
        return existing
    movie = root/data["current"]["file"]
    labels, reverse = anchors(plan, edit, old_plan, old_edit)
    with TemporaryDirectory(dir=target.parent, prefix=".focus-") as tmp:
        temp = Path(tmp)
        staging = temp/"pack"
        staging.mkdir()
        samples, changes = picture(root, movie, media, plan, labels, temp)
        result = dict(data, blocks=blocks(plan), reverse=reverse, samples=samples, changes=changes,
                      sync=funk_sync.measure(root, movie, plan),
                      pages=_pages(movie, samples, plan, staging, temp))
        if data["baseline"]:
            result["same_pcm"] = _audio_hash(movie) == _audio_hash(root/data["baseline"]["file"])
        tasks.write_json(staging/"focus.json", result)
        (staging/"focus.md").write_text(markdown(result), encoding="utf8")
        staging.rename(target)
    return result
