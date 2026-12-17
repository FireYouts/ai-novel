"""《风从海上来》同步对照。用法为 py -3 compare.py E.mp4 新版.mp4 输出目录。

compare.mp4 是全景，compare-face.mp4 保留原像素。两片均完整播放 248 帧。
"""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont


PAN, HEADER, FPS, COUNT = 960, 60, 24, 248
EXPORTS = {"compare.mp4": 540, "compare-face.mp4": 960}
# Fixed, even offsets in the 2048 × 1152 source. Only move the crop on shot cuts.
ORIGINS = ((444, 0), (650, 154), (122, 46))
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
FF = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-n"]


def check(path, size):
    """Check each presentation time, not just the container's nominal rate."""
    fields = ("stream=width,height,pix_fmt,time_base,color_space,color_range,color_primaries,"
              "color_transfer:frame=best_effort_timestamp")
    data = json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-threads", "2", "-select_streams", "v:0",
        "-show_entries", fields, "-show_frames", "-of", "json", str(path)]))
    video, = data["streams"]
    times = [int(f["best_effort_timestamp"])*Fraction(video["time_base"]) for f in data["frames"]]
    if times != [Fraction(i, FPS) for i in range(COUNT)]:
        raise ValueError(f"需要从零开始的 {COUNT} 帧、24 fps 连续画面，收到 {path}")
    tags = tuple(video.get(k) for k in ("pix_fmt", "color_space", "color_range",
                                         "color_primaries", "color_transfer"))
    if ((video["width"], video["height"]) != size or
            tags != ("yuv420p", "bt709", "tv", "bt709", "iec61966-2-1")):
        raise ValueError(f"尺寸或颜色标记与母版不一致，收到 {path}  {tags}")
    stream = sp.check_output([*FF, "-i", str(path), "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-"])
    if not stream:
        raise ValueError(f"缺少原声，收到 {path}")
    return hashlib.sha256(stream).hexdigest()


def headers():
    """The labels and source frame number stay entirely above the footage."""
    scale = 3
    sheet = Image.new("RGB", (2*PAN*scale, HEADER*scale), "#111E26")
    draw = ImageDraw.Draw(sheet)
    face = ImageFont.truetype(str(FONTS / "msyhbd.ttc"), 27*scale)
    counter = ImageFont.truetype(str(FONTS / "consola.ttf"), 21*scale)
    for x, version, name, tint in ((PAN//2, "E 版", "GPT Image", "#B4D8D6"),
                                   (PAN+PAN//2, "V3.2", "本机 Qwen", "#E3C9B4")):
        label = version+"  ·  "+name
        start = x*scale - face.getlength(label)/2
        draw.text((start, 29*scale), label, font=face, anchor="lm", fill="#F3F2EC")
        draw.text((start, 29*scale), version, font=face, anchor="lm", fill=tint)
    for side in (-1, 1):
        draw.line([((PAN+side*d)*scale, HEADER*scale//2) for d in (48, 82)],
                  fill="#526672", width=scale)
    for n in range(COUNT):
        image = sheet.copy()
        ImageDraw.Draw(image).text((PAN*scale, 30*scale), f"F{n:03}", font=counter,
                                   fill="#ADC0C7", anchor="mm")
        yield image.resize((2*PAN, HEADER), Image.Resampling.LANCZOS).tobytes()


def filters():
    def axis(k):
        a, b, c = (point[k] for point in ORIGINS)
        return f"'if(lt(n,54),{a},if(lt(n,177),{b},{c}))'"

    # Both inputs remain in limited-range YUV. Only the title strip starts out RGB.
    tags = "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=iec61966-2-1"
    graph = ["[2:v]scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,"
             f"format=yuv420p,{tags},settb=1/24,setpts=N,split=2[bar0][bar1]"]
    for i in (0, 1):
        graph += [
            f"[{i}:v:0]settb=1/24,setpts=N,setsar=1,split=2[a{i}][b{i}]",
            f"[a{i}]scale={PAN}:540:flags=lanczos:in_range=tv:out_range=tv:"
            f"in_color_matrix=bt709:out_color_matrix=bt709[full{i}]",
            f"[b{i}]crop={PAN}:{PAN}:x={axis(0)}:y={axis(1)}[face{i}]",
        ]
    for i, name in enumerate(("full", "face")):
        graph += [
            f"[{name}0][{name}1]hstack=shortest=1[row{i}]",
            f"[bar{i}][row{i}]vstack=shortest=1,setsar=1,{tags}[out{i}]",
        ]
    return ";".join(graph)


def build(old: Path, new: Path, folder: Path):
    for name in EXPORTS:
        path = folder/name
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    digest = check(old, (2048, 1152))
    if check(new, (2048, 1152)) != digest:
        raise ValueError("两版原声的 AAC 码流不一致，请检查输入")
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="paired-", dir=folder) as tmp:
        staging = Path(tmp)
        args = [*FF, "-filter_complex_threads", "2"]
        for path in (old, new):
            args += ["-hwaccel", "none", "-threads", "2", "-i", str(path)]
        args += ["-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{2*PAN}x{HEADER}",
                 "-framerate", str(FPS), "-i", "pipe:0", "-filter_complex", filters()]
        for i, name in enumerate(EXPORTS):
            args += ["-map", f"[out{i}]", "-map", "0:a:0", "-c:a", "copy",
                     "-c:v", "libx264", "-threads", "3", "-preset", "fast", "-crf", "12",
                     "-pix_fmt", "yuv420p", "-fps_mode", "passthrough", "-video_track_timescale", "24000",
                     "-movflags", "+faststart", str(staging/name)]
        with sp.Popen(args, stdin=sp.PIPE) as proc:
            for strip in headers():
                proc.stdin.write(strip)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("同步对照编码失败")
        for name, height in EXPORTS.items():
            if check(staging/name, (2*PAN, HEADER+height)) != digest:
                raise ValueError(f"{name} 原声音轨校验失败")
        for name in EXPORTS:
            (folder/name).hardlink_to(staging/name)
            print(folder/name)
    print(f"{COUNT} 帧   {FPS} fps   AAC SHA-256  {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path, help="E 版 GPT Image 视频路径")
    parser.add_argument("new", type=Path, help="V3.2 本机 Qwen 视频路径")
    parser.add_argument("folder", type=Path, help="两条对照片的输出目录，已有同名文件不覆盖")
    options = parser.parse_args()
    build(options.old, options.new, options.folder)
