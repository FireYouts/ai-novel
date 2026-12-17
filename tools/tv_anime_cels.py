"""Repair selected exposures at 24 fps. Optional RIFE bridges only on motion takes."""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def timeline(shot):
    spec = shot["correction"]
    tv.described(spec, "parent reason", "修正表")
    sat = spec.get("source_saturation", 1)
    tv.require(type(sat) in (int, float) and 0.5 <= sat <= 1.5, "原片饱和度倍率需在 0.5 到 1.5 之间")
    tv.require(re.fullmatch(r"v[0-9]{3,}", spec["parent"]), "指定来源版本")
    frames = shot["frames"]
    sequence = list(range(frames))
    previous = 0
    windows = spec.get("windows", [])
    bridges = spec.get("bridges", [])
    tv.require(isinstance(windows, list) and isinstance(bridges, list) and (windows or bridges),
               "请列出修正区间")
    for row in windows:
        start, stop = row["range"]
        tv.require(type(start) is type(stop) is int and previous <= start < stop <= frames,
                   "修正区间须按序、互斥且不越界")
        previous = stop
        replacement = []
        for item, hold in row["cells"]:
            tv.require(type(hold) is int and 0 < hold <= stop-start, "停格帧数不合法")
            if isinstance(item, str):
                tv.asset(Path("."), item)
                tv.require(item.lower().endswith(".png"), "补画须用 PNG")
            else:
                tv.require(type(item) is int and 0 <= item < frames, "取用原帧越界")
            replacement.extend([item] * hold)
            tv.require(len(replacement) <= stop-start, "摄影表超过修正区间")
        tv.require(len(replacement) == stop-start, "摄影表须恰好填满修正区间")
        sequence[start:stop] = replacement
    scale = spec.get("bridge_scale", 1)
    tv.require(type(scale) in (float, int) and scale in (0.5, 1) and (bridges or "bridge_scale" not in spec),
               "bridge_scale 仅限短区间补帧，取 0.5 或 1")
    if bridges:
        tv.require(all(type(k) is int for k in sequence) and sat == 1,
                   "短区间补帧只接受同一实拍源，调色在 master.source_rgb 完成")
        previous = 0
        for pair in bridges:
            tv.require(isinstance(pair, list) and len(pair) == 2 and all(type(k) is int for k in pair),
                       "补帧需要两端曝光帧号")
            a, b = pair
            tv.require(previous <= a and a+2 <= b <= min(a+5, frames-1), "补帧区间须按序，不重叠且间隔 2–5 帧")
            left, right = sequence[a], sequence[b]
            tv.require(0 < right-left <= 8, "需要同向的短动作")
            for n in range(a+1, b):
                sequence[n] = [left, right, n-a, b-a]
            previous = b
    tv.require(sequence != list(range(frames)), "修正前后完全相同")
    return sequence


def basis(root, board, shot):
    from PIL import Image

    sequence = timeline(shot)
    sid = shot["id"]
    folder = f"results/{sid}/{shot['correction']['parent']}"
    parent = tv.asset(root, folder)
    raw = tv.READ(parent / "input.json")
    original = {k: v for k, v in shot.items() if k != "correction"}
    raw["shot"]["use"] = original["use"]
    tv.require(tv.prepare(root, board, original) == raw, "原拍摄输入已更换，请从对应的原始版本修正")
    media = tv.READ(parent / "media.json")
    tv.require(media["frames"] == shot["frames"] and media["canvas"] == tv.shot_canvas(board, shot)
               and tv.digest(parent / "take.mp4") == media["sha256"], "原片已更换")
    review = tv.READ(parent / "review.json")
    tv.review(parent / "review.json", media, tv.TAKE_CHECKS, use=review["use"], verdict=review["verdict"])
    # Git may check out JSON with CRLF on Windows. Hash the same LF bytes on every host.
    review_bytes = (parent / "review.json").read_bytes().replace(b"\r\n", b"\n")
    hashes = {folder + "/take.mp4": media["sha256"], folder + "/review.json": hashlib.sha256(review_bytes).hexdigest()}
    w, h = tv.shot_canvas(board, shot)
    for name in sorted({k for k in sequence if isinstance(k, str)}):
        path = tv.asset(root, name)
        with Image.open(path) as im:
            tv.require(im.mode == "RGB" and im.format == "PNG" and im.n_frames == 1 and
                       im.width >= w and im.height >= h and abs(im.width*h/w-im.height) <= 3,
                       f"{name} 需同画幅、足够分辨率的单张 RGB PNG")
            im.load()
        hashes[name] = tv.digest(path)
    return hashes


def color_filter(rows):
    """Three RGB matrix rows, each with a byte-domain lift as its fourth value."""
    tv.require(isinstance(rows, list) and len(rows) == 3 and all(
        isinstance(row, list) and len(row) == 4 and
        all(type(x) in (float, int) and abs(x) <= 2 for x in row[:3]) and
        type(row[3]) in (int, float) and abs(row[3]) <= 50 for row in rows),
        "调色需三行 RGB 系数与亮度偏移")
    matrix = ":".join(f"{k}{c}={v:.7f}" for k, row in zip("rgb", rows)
                      for c, v in zip("rgb", row[:3]))
    lift = ":".join(f"{k}=val{row[3]:+.6f}" for k, row in zip("rgb", rows))
    return f"format=gbrp,colorchannelmixer={matrix},lutrgb={lift}"


def expose(root, board, shot, output, *, canvas=None, color=None):
    """FFmpeg decodes and encodes the video. The exposure sheet chooses whole frames."""
    sequence = timeline(shot)
    w, h = canvas or tv.shot_canvas(board, shot)
    folder = f"results/{shot['id']}/{shot['correction']['parent']}"
    parent = tv.asset(root, folder + "/take.mp4")
    if shot["correction"].get("bridges"):
        if __package__:
            from . import tv_anime_vfi
        else:
            import tv_anime_vfi
        tv.require(canvas is None and color is None, "短区间补帧须在工作画幅生成，母版直接取选片")
        result = tv_anime_vfi.render(parent, output, w, h, sequence,
                                     scale=shot['correction'].get('bridge_scale', 1))
        return dict(mode="motion_repair", parent=folder, frames=len(sequence), exposures=sequence,
                    sound="reference_only", reason=shot["correction"]["reason"], **result)
    base = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
    size = w*h*3

    def decode(path):
        return subprocess.check_output([*base, "-i", str(path), "-an", "-vf", f"scale={w}:{h}:flags=lanczos",
                                        "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])

    # Stay bounded even with large canvases. Only save frames actually requested again.
    grade = f"eq=saturation={shot['correction'].get('source_saturation', 1)}"
    if color is not None:
        grade += "," + color_filter(color)
    if canvas:
        grade += f",scale={w}:{h}:flags=lanczos"
    with subprocess.Popen([*base, "-i", str(parent), "-an", "-vf", grade, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                          stdout=subprocess.PIPE) as reader, subprocess.Popen([
            *base, "-f", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(tv.FPS),
            "-i", "-", "-i", str(parent), "-map", "0:v", "-map", "1:a:0", "-c:a", "copy",
            "-c:v", "libx264", "-crf", "11", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(output)], stdin=subprocess.PIPE) as writer:
        wanted = {x for x in sequence if isinstance(x, int)}
        cache = {}
        cursor = 0
        for index, item in enumerate(sequence):
            if isinstance(item, int):
                while cursor <= item:
                    data = reader.stdout.read(size)
                    tv.require(len(data) == size, "原片提前结束")
                    if cursor in wanted:
                        cache[cursor] = data
                    cursor += 1
            elif item not in cache:
                cache[item] = decode(tv.asset(root, item))
            tv.require(len(cache[item]) == size, "帧字节数不符")
            writer.stdin.write(cache[item])
            if item not in sequence[index+1:]:
                del cache[item]
        while reader.stdout.read(size):
            pass
        writer.stdin.close()
        tv.require(reader.wait() == writer.wait() == 0, "曝光合成失败")
    return dict(mode="cel_correction", parent=folder, frames=len(sequence), exposures=sequence,
                sound="reference_only", grade=grade, reason=shot["correction"]["reason"])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        raise SystemExit("py -3 tools/tv_anime_cels.py TASK S01")
    root = tv.project(sys.argv[1])
    with tv.tasks.edit_lock(root):
        board = tv.READ(root / "drafts/board.json")
        shot = tv.check(board)[sys.argv[2]]
        tv.require("correction" in shot, "未指定修正表")
        tv.tasks.emit(tv.shoot(root, board, shot, correction=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"TV cels: {exc}")
