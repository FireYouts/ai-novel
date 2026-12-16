"""Prepare listening excerpts and timestamped viewing guides. No artistic verdicts."""
from collections import defaultdict
import filecmp
import hashlib
import math
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tools import novel_tasks as tasks
from tools.funk_cut import require

FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
RATE = 48000


def audition(source, folder, start, end, duration):
    require(0 <= start < end <= duration, f"回听范围应在原曲 0–{duration} 秒内")
    first, stop = round(start * RATE), round(end * RATE)
    require(stop > first, "回听区间不足一个采样")
    folder.mkdir(parents=True, exist_ok=True)
    output = tasks.local_path(folder, folder/f"{first}-{stop}.wav")
    with TemporaryDirectory(dir=folder) as tmp:
        wave = Path(tmp)/"listen.wav"
        subprocess.run([*FFMPEG, "-i", source, "-map", "0:a:0", "-af",
                        f"aresample={RATE},atrim=start_sample={first}:end_sample={stop},asetpts=N/SR/TB",
                        "-c:a", "pcm_s24le", wave], check=True)
        if output.exists():
            require(filecmp.cmp(wave, output, shallow=False), "同段回听文件已变化，请核对原件")
        else:
            os.link(wave, output)
    return output


def _matches(plan, edit, song_s):
    """Invert each piece independently. A repeated phrase may have several matches."""
    segments = edit["music"]
    hits = []
    for i, seg in enumerate(segments):
        start = seg["frame"]
        stop = segments[i+1]["frame"] if i+1 < len(segments) else plan["frames"]
        offset = (song_s - seg["song_s"]) * plan["fps"]
        if -1e-7 <= offset < stop - start - 1e-7:
            hits.append(min(stop - 1, start + math.floor(offset + .5)))
    return hits


def _point(plan, edit, frame):
    fps = plan["fps"]
    shot = next(s for s in plan["shots"] if s["start"] <= frame < s["end"])
    source = shot["indices"][frame - shot["start"]]
    beats = []
    for beat in edit["beats"]:
        if beat["frame"] == frame:
            event = dict(beat)
            if "action_frame" in beat:
                offset = beat["action_frame"] - frame
                event.update(offset_frames=offset, offset_ms=round(1000 * offset / fps, 3))
            beats.append(event)
    return dict(frame=frame, at_s=round(frame / fps, 7), song_s=plan["times"][frame],
                shot=shot["id"], title=shot["title"], src=shot["src"], source_frame=source,
                source_s=round(source / shot["source_fps"], 7), beats=beats)


def _align(pairs):
    # Preserve equal lead-in and tail even when one edit starts near the beat.
    before = min(1, *(p["frame"]/plan["fps"] for p, plan in pairs))
    after = min(1, *((plan["frames"]-p["frame"])/plan["fps"] for p, plan in pairs))
    for p, plan in pairs:
        fps = plan["fps"]
        start = p["frame"] - round(before * fps)
        stop = p["frame"] + max(1, round(after * fps))
        p.update(start_frame=start, end_frame=stop, start_s=round(start / fps, 7),
                 end_s=round(stop / fps, 7), clip_anchor_s=round((p["frame"] - start) / fps, 7))


def windows(plan, edit, old_plan=None, old_edit=None):
    labels = defaultdict(list)
    labels[0].append("开场")
    labels[plan["frames"] - 1].append("收尾")
    for shot in plan["shots"][1:]:
        labels[shot["start"]].append("切镜")
    for seg in edit["music"][1:]:
        labels[seg["frame"]].append("拼曲")
    for beat in edit["beats"]:
        labels[beat["frame"]].append(beat["event"])
        if "action_frame" in beat and beat["action_frame"] != beat["frame"]:
            labels[beat["action_frame"]].append(f"动作 · {beat['event']}")
    result = []
    for frame, events in sorted(labels.items()):
        point = _point(plan, edit, frame)
        point.update(labels=events, baseline=None)
        pairs = [(point, plan)]
        if old_plan is not None:
            hits = _matches(old_plan, old_edit, point["song_s"])
            if not hits:
                point["unmatched"] = "对照版未覆盖该原曲时刻"
            elif len(hits) > 1 or len(_matches(plan, edit, point["song_s"])) > 1:
                point["unmatched"] = "乐段重复，需人工定位"
            else:
                point["baseline"] = _point(old_plan, old_edit, hits[0])
                pairs.append((point["baseline"], old_plan))
        _align(pairs)
        result.append(point)
    return result


def _location(point):
    text = (f"{point['at_s']:.4f}s · 第 {point['frame']} 帧 · {point['title']} "
            f"({point['src']} / {point['source_frame']}) · "
            f"回看 {point['start_s']:.4f}–{point['end_s']:.4f}s")
    for beat in point["beats"]:
        text += f" · 标记原曲 {beat['song_s']:.5f}s"
        if "action_frame" in beat:
            text += f" · {beat['event']} 动作第 {beat['action_frame']} 帧 ({beat['offset_ms']:+.1f} ms)"
    if point.get("clip"):
        text += f" · [听看短窗]({point['clip']}) (落点 {point['clip_anchor_s']:.4f}s)"
    return text.replace("|", "｜").replace("\n", " ")


def markdown(data):
    lines = [f"# 声画复核 · {data['current']['version']} · {data['mode']}", "",
             "以下为镜表与技术报告生成的定位信息。先原速看听实际导出，再查短窗。"
             "在本版制作记录中填写实际覆盖、时间码、取舍与未验项。", ""]
    for key, label in (("current", "本版"), ("baseline", "对照")):
        info = data[key]
        if not info:
            continue
        lines.append(f"- {label} {info['version']} · {info['frames']} 帧 / {info['fps']} fps · `{info['file']}`")
        lines.extend(f"  - {warning}" for warning in info["warnings"])
    lines += ["", "源片定位为媒体编号 / 源帧。按本版原曲时刻匹配，拼接处另核对实际声音。"
              "动作偏移来自镜表标记，正数为晚于拍点。短窗为重编码试听件。", "",
              "| 事件 | 帧映射原曲秒 | 本版 | 对照版 |", "| --- | ---: | --- | --- |"]
    for item in data["windows"]:
        label = "、".join(item["labels"]).replace("|", "｜").replace("\n", " ")
        ref = _location(item["baseline"]) if item["baseline"] else item.get("unmatched", "—")
        lines.append(f"| {label} | {item['song_s']:.5f} | {_location(item)} | {ref} |")
    return "\n".join(lines) + "\n"


def _extract(movie, point, fps, target):
    first, stop = point["start_frame"], point["end_frame"]
    # Retain the native frame cadence and use the same time origin for both streams.
    start, end = first / fps, stop / fps
    subprocess.run([*FFMPEG, "-i", movie, "-map", "0:V:0", "-map", "0:a:0",
                    "-vf", f"trim=start_frame={first}:end_frame={stop},setpts=PTS-STARTPTS",
                    "-af", f"atrim=start={start:.9f}:end={end:.9f},asetpts=PTS-{start:.9f}/TB",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", target], check=True)


def _clip_hashes(folder, jobs):
    for _, point in jobs:
        path = tasks.local_path(folder, folder/point["clip"])
        with path.open("rb") as fh:
            point["clip_sha256"] = hashlib.file_digest(fh, "sha256").hexdigest()


def write_pack(root, target, data, *, clips):
    jobs = []
    if clips:
        for item in data["windows"]:
            if not item["beats"]:
                continue
            for key, point in (("current", item), ("baseline", item["baseline"])):
                if point:
                    info = data[key]
                    point["clip"] = f"{item['frame']:06d}-{info['version']}.mp4"
                    jobs.append((info, point))
        require(jobs, "镜表没有 beats。可省略 --clips 按切点回看，或在新版标拍")
    if target.exists():
        _clip_hashes(target, jobs)
        require(tasks.read_json(target/"review.json") == data
                and (target/"review.md").read_text(encoding="utf-8") == markdown(data),
                "已有复核包与本次不符或文件缺失，请保留原记录后排查")
        return
    with TemporaryDirectory(dir=target.parent, prefix=".review-") as tmp:
        staging = Path(tmp)/"pack"
        staging.mkdir()
        for info, point in jobs:
            _extract(root/info["file"], point, info["fps"], staging/point["clip"])
        _clip_hashes(staging, jobs)
        tasks.write_json(staging/"review.json", data)
        (staging/"review.md").write_text(markdown(data), encoding="utf-8")
        staging.rename(target)
