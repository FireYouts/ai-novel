"""Locate frames for manual review in a 24 fps cut. Never approve or edit footage."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess as sp
import sys

import numpy as np


TILE = 16


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rounded_mp4_duration(movie, stream, frames, tick):
    """An MP4 edit list can round the end to milliseconds before rescaling to track ticks."""
    if Path(movie).suffix.lower() != ".mp4" or tick >= Fraction(1, 1000):
        return False
    length = Fraction(len(frames), 24)
    rounded = Fraction(round(length * 1000), 1000)
    if (int(stream["duration_ts"]) != round(rounded / tick) or
            any(int(f.get("duration", 0)) * tick != Fraction(1, 24) for f in frames)):
        return False
    # Confirm the unedited track itself contains exactly the expected sample duration.
    raw = sp.run(["ffprobe", "-v", "error", "-ignore_editlist", "1", "-select_streams", "v:0",
                  "-show_entries", "stream=time_base,nb_frames,duration_ts", "-of", "json", str(movie)],
                 capture_output=True, check=True)
    tracks = json.loads(raw.stdout).get("streams", [])
    return (not raw.stderr and len(tracks) == 1 and tracks[0].get("time_base") == stream["time_base"]
            and int(tracks[0].get("nb_frames", 0)) == len(frames)
            and int(tracks[0].get("duration_ts", 0)) * tick == length)


def probe(movie):
    """Validate the presentation timeline, allowing for container clock rounding."""
    entries = ("stream=time_base,nb_frames,duration_ts:"
               "frame=best_effort_timestamp,duration,width,height,pix_fmt,color_range,color_space")
    result = sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
                     "-show_entries", entries, "-of", "json", str(movie)],
                    capture_output=True, check=True)
    if result.stderr:
        raise ValueError("ffprobe 解码报错")
    data = json.loads(result.stdout)
    frames = data.get("frames")
    if not frames:
        raise ValueError("未找到视频帧")
    stream = data["streams"][0]
    tick = Fraction(stream["time_base"])
    count = len(frames)
    if tick <= 0 or tick > Fraction(1, 24) or int(stream.get("nb_frames", count)) != count:
        raise ValueError("时间基或总帧数不符")
    if "duration_ts" in stream:
        error = abs(int(stream["duration_ts"])*tick - Fraction(count, 24))
        if error > min(tick, Fraction(1, 48)) and not rounded_mp4_duration(movie, stream, frames, tick):
            raise ValueError("视频轨时长与总帧数不符")
    keys = ("width", "height", "pix_fmt", "color_range", "color_space")
    if len({tuple(f.get(k) for k in keys) for f in frames}) != 1:
        raise ValueError("画面格式变化")
    previous = -1
    for i, frame in enumerate(frames):
        pts = int(frame["best_effort_timestamp"])
        if abs(pts*tick - Fraction(i, 24)) > tick/2 or pts <= previous:
            raise ValueError(f"F{i} 时间戳不符，要求从零起算、恒定 24 fps")
        previous = pts
    return count, frames[0]["width"], frames[0]["height"]


def validate_cuts(cuts, count):
    if (not isinstance(cuts, list) or not cuts or any(type(i) is not int for i in cuts)
            or cuts[0] != 0 or cuts != sorted(set(cuts)) or cuts[-1] >= count):
        raise ValueError("--cuts 须为从 0 开始、严格递增且在片内的镜头起帧整数数组")


def decode(movie, count, width, height):
    args = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-noautorotate", "-i", str(movie),
            "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "yuv444p", "-f", "rawvideo", "-"]
    size = 3*width*height
    with sp.Popen(args, stdout=sp.PIPE) as proc:
        try:
            for i in range(count):
                buf = proc.stdout.read(size)
                if len(buf) != size:
                    raise ValueError(f"F{i} 帧数据不足")
                yield np.frombuffer(buf, np.uint8).reshape(3, height, width)
            if proc.stdout.read(1) or proc.wait():
                raise ValueError("解码帧数多于预期或解码失败")
        finally:
            if proc.poll() is None:
                proc.kill()


def focus(y):
    """Mean squared luminance Laplacian, measured at source resolution."""
    y = y.astype(np.int16)
    lap = 4*y[1:-1, 1:-1] - y[:-2, 1:-1] - y[2:, 1:-1] - y[1:-1, :-2] - y[1:-1, 2:]
    return float(np.square(lap, dtype=np.int32).mean())


def tiles(delta):
    """Mean per-pixel max absolute Y/U/V change, including partial border tiles."""
    h, w = delta.shape[1:]
    change = np.abs(delta).max(axis=0)
    xs, ys = np.arange(0, w, TILE), np.arange(0, h, TILE)
    sums = np.add.reduceat(change, xs, axis=1, dtype=np.int32)
    sums = np.add.reduceat(sums, ys, axis=0, dtype=np.int32)
    area = np.minimum(h-ys[:, None], TILE) * np.minimum(w-xs, TILE)
    return sums / area


def neighborhood(grid):
    """A 3 × 3 tile neighborhood, including edge tiles without wrapping."""
    return np.lib.stride_tricks.sliding_window_view(np.pad(grid, 1, mode="edge"), (3, 3))


def isolate_pulses(rows, pulses):
    """Keep a single-frame return well above nearby residuals in the same tile."""
    nearby = [neighborhood(p).max(axis=(-2, -1)) for p in pulses]
    for k, pulse in enumerate(pulses):
        near = nearby[max(0, k-2):k] + nearby[k+1:k+3]
        baseline = np.median(near, axis=0) if near else np.zeros_like(pulse)
        isolated = np.where(pulse > 2.5*baseline, pulse, 0)
        y, x = np.unravel_index(isolated.argmax(), isolated.shape)
        peak = float(isolated[y, x])
        rows[k+1].update(pulse=peak, pulse_raw=float(pulse.max()),
                         pulse_xy=[int(x)*TILE, int(y)*TILE] if peak else None)


def measure(pictures, cuts):
    rows = []
    starts = set(cuts)
    start, pulses = 0, []
    for i, frame in enumerate(pictures):
        row = dict(frame=i, focus=focus(frame[0]), change=None, peak=None,
                   pulse=None, pulse_raw=None, pulse_xy=None, flags=[])
        if i in starts:
            isolate_pulses(rows[start:], pulses)
            start, pulses = i, []
            last_delta = None
        else:
            delta = np.subtract(frame, previous, dtype=np.int16)
            grid = tiles(delta)
            row.update(change=float(np.abs(delta).mean()), peak=float(grid.max()))
            if last_delta is not None:
                # A → B → A requires two large steps and a near-return to A.
                step = np.minimum(last_grid, grid)
                net = tiles(last_delta + delta)
                # A moving contour can cross a whole tile in one exposure.
                # Verify that the surrounding picture also comes back to rest.
                stable = neighborhood(net).mean(axis=(-2, -1)) <= 2
                pulse = np.where(stable & (net <= np.minimum(3, .15*step)), step-net, 0)
                pulses.append(pulse.astype(np.float32))
            last_delta, last_grid = delta, grid
        rows.append(row)
        previous = frame
    isolate_pulses(rows[start:], pulses)
    return rows


def locate(rows, cuts):
    """Relative baselines and padded [start, stop) review windows never cross a cut."""
    windows = []
    for start, stop in zip(cuts, cuts[1:] + [len(rows)]):
        for i in range(start, stop):
            row = rows[i]
            near = rows[max(start, i-3):i] + rows[i+1:min(stop, i+4)]
            focus_ref = median([r["focus"] for r in near] or [0])
            step_ref = median([r["change"] for r in near if r["change"] is not None] or [0])
            row.update(focus_ref=focus_ref, change_ref=step_ref)
            flags = row["flags"]
            if focus_ref >= 4 and row["focus"] < .55*focus_ref:
                flags.append("focus_drop")
            if row["pulse"] is not None and row["pulse"] >= 8:
                flags.append("local_pulse")
            if row["change"] is not None:
                if row["change"] > max(5, 3*step_ref):
                    flags.append("jump")
                if row["change"] <= .15 and row["peak"] <= 1:
                    flags.append("hold")
            if flags:
                left, right = max(start, i-2), min(stop, i+3)
                if windows and windows[-1][0] >= start and windows[-1][1] >= left:
                    windows[-1][1] = right
                else:
                    windows.append([left, right])
    return windows


def scan(movie, out, cuts=None):
    if out.exists():
        raise FileExistsError(out)
    sha256 = digest(movie)
    count, width, height = probe(movie)
    if min(width, height) < 3:
        raise ValueError("画幅过小，无法计算清晰度")
    starts = [0] if cuts is None else json.loads(cuts.read_text(encoding="utf-8-sig"))
    validate_cuts(starts, count)
    rows = measure(decode(movie, count, width, height), starts)
    if len(rows) != count or digest(movie) != sha256:
        raise ValueError("逐帧覆盖不足或检测时源片已变化")
    windows = locate(rows, starts)
    types = Counter(flag for r in rows for flag in r["flags"])
    risks = sum(bool(r["flags"]) for r in rows)
    summary = dict(frames=count, risk_frames=risks, types=types, window_count=len(windows),
                   manual_review_required=True)
    report = dict(**summary, sha256=sha256, fps=24, canvas=[width, height], cuts=starts,
                  tile_px=TILE, windows=windows, rows=rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf8") as stream:
        json.dump(report, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
    return dict(**summary, windows=windows[:12], report=str(out))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="新的逐帧报告路径")
    parser.add_argument("--cuts", type=Path, help="镜头起帧 JSON 数组 [0, ...]，省略时视为单镜")
    args = parser.parse_args()
    print(json.dumps(scan(args.movie.resolve(), args.out, args.cuts), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, sp.SubprocessError) as e:
        sys.exit(f"扫描失败，请复查原片。{e}")
