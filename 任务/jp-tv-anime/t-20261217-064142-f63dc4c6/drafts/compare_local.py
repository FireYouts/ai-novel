"""《风从海上来》E / F 补画对照，先看全片，再按原速回看两个头部局部。"""
import argparse
from fractions import Fraction
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont


TASK = Path(__file__).resolve().parents[1]
E = TASK.parent / "t-20261217-061733-8012982f/exports/E.mp4"
F = TASK / "exports/F.mp4"
OUTPUT = TASK / "exports/compare.mp4"
FPS, SR, TOTAL = 24, 48000, 248
# Half-open source frame ranges. The audio, video, counter and timeline share this edit.
FULL = ((0, TOTAL),)
DETAIL = ((0, 33), (177, TOTAL))
EDIT = FULL + DETAIL
LENGTH = sum(end-start for start, end in EDIT)
W, H, SIDE, PW, FOOT = 1920, 960, 24, 928, 76
PH, CH = 522, 750
CROPS = ((514, 8), (140, 144))
BG, PANEL, FG, DIM, LINE = "#0C1D28", "#122B39", "#F6F6EF", "#ACC1CA", "#384C57"
SEA, SUN = "#8CE4D8", "#FFC79A"
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
REG, BOLD, LATIN = "msyh.ttc", "msyhbd.ttc", "segoeuib.ttf"
CMD = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-filter_complex_threads", "2"]


def check(path, w, h, frames):
    if not path.is_file():
        raise FileNotFoundError(path)
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-threads", "2", "-count_frames",
                                   "-show_streams", "-of", "json", str(path)])
    streams = json.loads(raw)["streams"]
    video, = [s for s in streams if s["codec_type"] == "video"]
    audio, = [s for s in streams if s["codec_type"] == "audio"]
    if ((video["width"], video["height"], int(video["nb_read_frames"])) != (w, h, frames)
            or any(Fraction(video[k]) != FPS for k in ("avg_frame_rate", "r_frame_rate"))
            or video.get("color_space", "bt709") != "bt709" or video.get("color_range", "tv") != "tv"):
        raise ValueError(f"需要 {w}×{h}，{frames} 帧，24 fps，BT.709 视频范围，收到 {path}")
    if (int(audio["sample_rate"]) != SR or audio["channels"] != 2
            or abs(float(audio["duration"]) - frames/FPS) > .024):
        raise ValueError(f"需要与画面等长的 48 kHz 立体声，收到 {path}")


@lru_cache(maxsize=32)
def font(file, size):
    return ImageFont.truetype(str(FONTS / file), size)


def artwork(detail, model):
    """Static margins only. Both panels stay in FFmpeg's YUV pipeline."""
    canvas = Image.new("RGB", (W*2, (H-FOOT)*2), BG)
    pen = ImageDraw.Draw(canvas)

    def text(x, y, s, size=23, color=FG, file=REG, anchor="lm"):
        pen.text((x*2, y*2), s, fill=color, font=font(file, size*2), anchor=anchor)

    def line(points, color=LINE, width=2):
        pen.line([(2*x, 2*y) for x, y in points], fill=color, width=2*width, joint="curve")

    def box(x, y, w, h, color, r=8):
        pen.rounded_rectangle((2*x, 2*y, 2*(x+w), 2*(y+h)), fill=color, radius=2*r)

    for y, color in ((32, SEA), (43, DIM)):
        line([(SIDE+i/2, y-4*math.sin(i*.096)) for i in range(91)], color, 3)
    text(86, 36, "风从海上来", 32, FG, BOLD)
    line([(271, 23), (271, 51)])
    text(298, 37, "V3.1   /   人物补画对照", 23, DIM)
    for i, name in enumerate(("全片同播", "头部回看")):
        x = 1530 + i*224
        current = i == int(detail)
        color = (SEA, SUN)[i] if current else DIM
        box(x, 21, 32, 32, color if current else LINE, 16)
        text(x+16, 36, str(i+1), 21, BG if current else DIM, LATIN, "mm")
        text(x+44, 36, name, 23, color, BOLD if current else REG)
    line([(1692, 37), (1730, 37)])
    line([(SIDE, 72), (W-SIDE, 72)], width=1)
    y = 134 if detail else 190
    cy = y - (33 if detail else 52)
    for x, letter, title, color in (
            (SIDE, "E", "GPT Image 补画", SEA),
            (W-SIDE-PW, "F", f"本地补画   /   {model}", SUN)):
        box(x, cy-17, 36, 36, color)
        text(x+18, cy, letter, 25, BG, LATIN, "mm")
        size = 29
        while size > 17 and font(BOLD, 2*size).getlength(title) > 2*(PW-264):
            size -= 1
        if font(BOLD, 2*size).getlength(title) > 2*(PW-264):
            raise ValueError("请缩短 --model 模型名称，以便在画面内完整显示")
        text(x+50, cy, title, size, FG, BOLD)
        text(x+PW, cy+1, "1:1   /   原像素" if detail else "2048 × 1152", 23, DIM, REG, "rm")
        line([(x, y-2), (x+PW-1, y-2)], color, 3)
    if not detail:
        for i, (name, (start, end), (cx, cy)) in enumerate(zip(
                ("转头   /   侧脸与刘海", "中景   /   闭眼与发梢"), DETAIL, CROPS)):
            x = SIDE+1264*i
            box(x, 750, 608, 124, PANEL)
            box(x+23, 767, 160, 90, LINE, 2)
            box(x+23+cx*160/2048, 767+cy*90/1152, PW*160/2048, CH*90/1152, SUN, 2)
            text(x+210, 790, name, 24, FG, BOLD)
            text(x+210, 833, f"回看    F{start:03} – F{end-1:03}", 21, DIM)
        box(656, 750, 608, 124, PANEL)
        text(960, 790, "说话段沿用同一底片", 24, FG, BOLD, "mm")
        text(960, 833, "F054 – F176", 21, DIM, REG, "mm")
    return canvas.resize((W, H-FOOT), Image.Resampling.LANCZOS)


def bars(detail):
    ranges = DETAIL if detail else FULL
    frames = [n for a, b in ranges for n in range(a, b)]
    markers = (DETAIL[0][1],) if detail else (54, 177)
    tint = SUN if detail else SEA

    def position(t):
        return SIDE + round((W-2*SIDE)*t/len(frames))

    for i, n in enumerate(frames):
        image = Image.new("RGB", (W, FOOT), BG)
        pen = ImageDraw.Draw(image)
        shot = 0 if n < 54 else 1 if n < 177 else 2
        caption = ("01    转头   /   侧脸与刘海", "02    说话   /   沿用同一底片", "03    中景   /   闭眼与发梢")[shot]
        pen.text((SIDE, 48), caption, font=font(BOLD, 24), fill=FG, anchor="lm")
        note = "同位置裁切   /   928 × 750" if detail else "同帧原速   /   24 fps"
        pen.text((1268, 49), note, font=font(REG, 22), fill=tint, anchor="rm")
        sec, tick = divmod(n, FPS)
        pen.text((1518, 50), f"00:{sec:02}:{tick:02}", font=font("consola.ttf", 26), fill=FG, anchor="rm")
        pen.line((1559, 34, 1559, 64), LINE, 2)
        pen.text((1592, 49), "原帧", font=font(REG, 23), fill=DIM, anchor="lm")
        pen.text((W-SIDE, 50), f"F{n:03} / F{TOTAL-1:03}", font=font("consolab.ttf", 28),
                 fill=FG, anchor="rm")
        x = position(i+1)
        pen.line((SIDE, 16, W-SIDE, 16), LINE, 3)
        pen.line((SIDE, 16, x, 16), tint, 3)
        for cut in markers:
            pos = position(cut)
            pen.line((pos, 10, pos, 22), DIM, 2)
        pen.ellipse((x-5, 11, x+5, 21), tint)
        yield image.tobytes()


def video_filter(detail):
    convert = "scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p"
    graph = [f"[0:v]{convert},loop=loop=-1:size=1:start=0,settb=1/24,setpts=N[ui]",
             f"[1:v]{convert},settb=1/24,setpts=N[bar]",
             "[ui][bar]vstack=inputs=2:shortest=1[base0]"]
    if detail:
        # Crop on source indices, before dropping the intervening dialogue frames.
        (x0, y0), (x1, y1) = CROPS
        cut = DETAIL[1][0]
        keep = "+".join(f"between(n,{a},{b-1})" for a, b in DETAIL)
        op = (f"crop={PW}:{CH}:x='if(lt(n,{cut}),{x0},{x1})':y='if(lt(n,{cut}),{y0},{y1})',"
              f"select='{keep}'")
    else:
        op = (f"scale={PW}:{PH}:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709"
              ":in_range=tv:out_range=tv")
    for i, x in enumerate((SIDE, W-SIDE-PW)):
        graph.append(f"[{2+i}:v]{op},settb=1/24,setpts=N,setsar=1,format=yuv420p[panel{i}]")
        graph.append(f"[base{i}][panel{i}]overlay={x}:{134 if detail else 190}:"
                     f"format=yuv420:shortest=1[base{i+1}]")
    graph.append("[base2]setsar=1,settb=1/24,setpts=N[out]")
    return ";".join(graph)


def render(folder, detail, model, left, right):
    sheet = folder / f"sheet{int(detail)}.png"
    artwork(detail, model).save(sheet)
    args = [*CMD, "-framerate", str(FPS), "-i", str(sheet),
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{FOOT}",
            "-framerate", str(FPS), "-i", "pipe:0",
            "-threads", "2", "-i", str(left), "-threads", "2", "-i", str(right),
            "-filter_complex", video_filter(detail), "-map", "[out]", "-an",
            "-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "13",
            "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
            "-video_track_timescale", "24000", str(folder / f"part{int(detail)}.mp4")]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for frame in bars(detail):
            proc.stdin.write(frame)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("画面生成失败")


def audio_filter():
    # Cut the common E soundtrack at exact 2,000-sample boundaries. Encode only once.
    sources = "".join(f"[src{i}]" for i in range(len(EDIT)))
    graph = [f"[1:a:0]asplit={len(EDIT)}{sources}"]
    for i, (a, b) in enumerate(EDIT):
        graph.append(f"[src{i}]atrim=start_sample={a*SR//FPS}:end_sample={b*SR//FPS},"
                     f"asetpts=N/SR/TB[a{i}]")
    pieces = "".join(f"[a{i}]" for i in range(len(EDIT)))
    graph.append(f"{pieces}concat=n={len(EDIT)}:v=0:a=1,asetpts=N/SR/TB[sound]")
    return ";".join(graph)


def build(model, left=E, right=F, dest=OUTPUT):
    if dest.exists():
        raise FileExistsError(dest)
    for path in (left, right):
        check(path, 2048, 1152, TOTAL)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ef-", dir=dest.parent) as tmp:
        folder = Path(tmp)
        for detail in (False, True):
            render(folder, detail, model, left, right)
        playlist = folder / "parts.ffconcat"
        playlist.write_text(f"ffconcat version 1.0\nfile part0.mp4\nduration {TOTAL/FPS:.12f}\n"
                            "file part1.mp4\n", encoding="ascii")
        output = folder / "compare.mp4"
        subprocess.run([*CMD, "-f", "concat", "-safe", "1", "-i", str(playlist),
                        "-i", str(left), "-filter_complex", audio_filter(),
                        "-map", "0:v", "-map", "[sound]", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "256k", "-movflags", "+faststart", str(output)], check=True)
        check(output, W, H, LENGTH)
        output.rename(dest)
    print(f"{dest}   {dest.stat().st_size/1e6:.2f} MB   {LENGTH} 帧   {LENGTH/FPS:.3f} 秒")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="本机模型", help="F 版画面上的本地模型名称")
    build(parser.parse_args().model.strip() or "本机模型")
