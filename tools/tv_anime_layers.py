"""Photograph independent PNG layers or move a crop across one still for a silent External shot."""
from __future__ import annotations

import argparse
import functools
import hashlib
import io
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def header(spec, schema):
    tv.require(spec.get("schema") == schema, f"需要 {schema}")
    frames, canvas = spec["frames"], spec["canvas"]
    tv.require(type(frames) is int and frames > 0, "frames 需要正整数")
    tv.require(isinstance(canvas, list) and len(canvas) == 2 and all(
        type(n) is int and 32 <= n <= 4096 and n % 32 == 0 for n in canvas),
        "画幅边长须为 32 的倍数且不超过 4096")
    return frames, canvas


def point(pair, label):
    tv.require(isinstance(pair, list) and len(pair) == 2 and
               all(type(n) in (int, float) and math.isfinite(n) for n in pair),
               f"{label} 需要两个有限数")
    return pair


def track(keys, frames, label):
    """Piecewise linear world-space motion. Hold the first/last point outside the keys."""
    tv.require(isinstance(keys, list) and keys, f"{label} 需要至少一个轨迹点")
    values = []
    previous = -1
    for row in keys:
        tv.require(isinstance(row, list) and len(row) == 3 and
                   type(row[0]) is int and previous < row[0] < frames,
                   f"{label} 按 [帧,x,y] 严格递增，帧号从 0 起且不能越界")
        frame = row[0]
        xy = point(row[1:], label)
        if previous < 0:
            values.extend([xy] * frame)
        else:
            start = values[-1]
            for f in range(previous + 1, frame):
                t = (f - previous) / (frame - previous)
                values.append([a + (b - a) * t for a, b in zip(start, xy)])
        values.append(xy)
        previous = frame
    return values + [values[-1]] * (frames - len(values))


def new_file(root, name, suffix):
    path = tv.asset(root, name)
    tv.require(path.suffix.lower() == suffix and not path.exists(), f"请给未使用的 {suffix} 路径 {name}")
    return path


def save_new(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def movie(path, images, canvas, frames):
    """Stream one frame at a time. Only remove a failed output created by this call."""
    w, h = canvas
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    try:
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-y",
               "-f", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(tv.FPS),
               "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
               "-c:v", "libx264", "-threads", "2", "-crf", "11", "-pix_fmt", "yuv420p",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-movflags", "+faststart", str(path)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            for image in images:
                tv.require(image.size == (w, h), "合成帧尺寸错误")
                encoder.stdin.write(image.convert("RGB").tobytes())
            encoder.stdin.close()
            tv.require(encoder.wait() == 0, "FFmpeg 编码失败")
        return tv.external_source(path, canvas, frames)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def framing(keys, n, canvas):
    """One rigid plate, one uniform crop. Coordinates are in original plate pixels."""
    w, h = canvas
    tv.require(isinstance(keys, list) and keys, "framing 缺少取景窗")
    boxes = []
    previous = -1
    for key in keys:
        tv.require(isinstance(key, list) and len(key) == 4 and type(key[0]) is int
                   and previous < key[0] < n and (previous >= 0 or key[0] == 0),
                   "framing 从 0 起按 [格,左,上,取景宽] 严格递增")
        f, x, y, width = key
        tv.require(all(type(v) in (int, float) and math.isfinite(v) for v in key[1:]) and
                   min(x, y) >= 0 and width >= w, "取景窗不得越界或放大低分辨率画面")
        box = [x, y, x + width, y + width * h / w]
        if previous >= 0:
            start = boxes[-1]
            for i in range(previous + 1, f):
                t = (i - previous) / (f - previous)
                u = t * t * (3 - 2 * t)
                boxes.append([a + (b - a) * u for a, b in zip(start, box)])
        boxes.append(box)
        previous = f
    return boxes + [boxes[-1]] * (n - len(boxes))


def plan(root, sheet, spec):
    n, canvas = header(spec, "tv-layers/1")
    tv.require(spec.keys() <= {"schema", "canvas", "frames", "camera", "layers", "framing"},
               "摄影表只支持逐层曝光、平移和单底取景")
    camera = track(spec.get("camera", [[0, 0, 0]]), n, "camera")
    tv.require(isinstance(spec["layers"], list) and spec["layers"], "请从底到顶列出画层")
    assets, layers = {}, {}
    for layer in spec["layers"]:
        tv.described(layer, "id role", "画层")
        name = layer["id"]
        tv.require(name not in layers and layer["role"] in ("background", "character", "prop", "effect"),
                   f"{name} 画层重复或类型有误")
        tv.require(layer.keys() <= {"id", "role", "cells", "track"},
                   f"{name} 只支持逐格原画和平移，不能变形或拉伸")
        path = track(layer.get("track", [[0, 0, 0]]), n, name)
        screen = [[round(x - cx), round(y - cy)] for (x, y), (cx, cy) in zip(path, camera)]
        exposures = []
        tv.require(isinstance(layer["cells"], list), f"{name} 需要曝光表 cells")
        for cell in layer["cells"]:
            tv.require(isinstance(cell, list) and len(cell) == 2 and type(cell[1]) is int and
                       0 < cell[1] <= n - len(exposures), f"{name} 需要 [PNG,连续帧数] 且不可超长")
            file, hold = cell
            if file is not None:
                tv.require(isinstance(file, str) and file.lower().endswith(".png"), "分层原画须用 PNG")
                if file not in assets:
                    assets[file] = tv.digest(tv.asset(root, file))
            exposures.extend([file] * hold)
        tv.require(len(exposures) == n and any(exposures), f"{name} 至少一张实图，曝光须填满 {n} 帧")
        layers[name] = dict(role=layer["role"], exposures=exposures, screen=screen)
    record = dict(schema="tv-layers-record/1", sheet=sheet, sheet_signature=tv.signature(spec),
                  canvas=canvas, frames=n, fps=tv.FPS, assets=assets, camera=camera,
                  order=list(layers), layers=layers)
    if "framing" in spec:
        plate = spec["layers"][0]
        tv.require(len(layers) == 1 and plate["role"] == "background" and len(plate["cells"]) == 1
                   and "track" not in plate and "camera" not in spec,
                   "单底取景只能用一张完整底图，不叠加画层平移或第二条机位轨迹")
        record["framing"] = framing(spec["framing"], n, canvas)
        with Image.open(tv.asset(root, plate["cells"][0][0])) as image:
            tv.require(all(x <= image.width and y <= image.height for _, _, x, y in record["framing"]),
                       "取景窗越出底图，请补边或缩短运动")
    return record


def composite(root, record):
    @functools.lru_cache(maxsize=8)
    def load(file, overlay):
        data = tv.asset(root, file).read_bytes()
        tv.require(hashlib.sha256(data).hexdigest() == record["assets"][file], f"原画已变更 {file}")
        with Image.open(io.BytesIO(data)) as im:
            tv.require(im.format == "PNG" and im.n_frames == 1 and im.mode in ("RGB", "RGBA"),
                       f"{file} 需要单张 RGB 或 RGBA PNG")
            rgba = im.convert("RGBA")
            low, high = rgba.getchannel("A").getextrema()
            tv.require(high and (not overlay or low < 255), f"{file} 请核对画层内容与透明背景")
            return rgba

    w, h = record["canvas"]
    for f in range(record["frames"]):
        image = Image.new("RGBA", (w, h))
        for name in record["order"]:
            layer = record["layers"][name]
            file = layer["exposures"][f]
            if file is None:
                continue
            cel = load(file, layer["role"] != "background")
            if "framing" in record:
                cel = cel.resize((w, h), Image.Resampling.LANCZOS, box=record["framing"][f])
            x, y = layer["screen"][f]
            if x < w and y < h and x + cel.width > 0 and y + cel.height > 0:
                image.alpha_composite(cel, dest=(x, y))
        tv.require(image.getchannel("A").getextrema()[0] == 255, f"F{f} 合成后漏底，请核对背景余量")
        yield image


def render(root, sheet, source, *, verify=False):
    output = tv.asset(root, source)
    tv.require(output.suffix.lower() == ".mp4", "分层源片请用 MP4")
    sidecar = tv.asset(root, str(Path(source).with_suffix(".layers.json")))
    info = plan(root, sheet, tv.READ(tv.asset(root, sheet)))
    if verify:
        media = tv.external_source(output, info["canvas"], info["frames"])
    else:
        tv.require(not sidecar.exists(), "溯源文件已存在，请另用新版路径")
        media = movie(output, composite(root, info), info["canvas"], info["frames"])
    info.update(source=source, sha256=tv.digest(output), media=media)
    if verify:
        tv.require(info == tv.READ(sidecar), "分层摄影表、原画、源片或溯源记录已变更")
    else:
        save_new(sidecar, info)
    return info


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="分层摄影并核验无声 External 源片，不改工作板")
    parser.add_argument("task")
    parser.add_argument("sheet", help="任务内 tv-layers/1 摄影表")
    parser.add_argument("source", help="任务内新版本 MP4 路径")
    parser.add_argument("--verify", action="store_true", help="只核对已有源片、画层与溯源文件")
    args = parser.parse_args()
    try:
        info = render(tv.project(args.task), args.sheet, args.source, verify=args.verify)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    tv.tasks.emit({key: info[key] for key in ("source", "canvas", "frames", "fps", "sha256", "media")})


if __name__ == "__main__":
    main()
