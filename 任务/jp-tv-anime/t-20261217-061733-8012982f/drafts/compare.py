"""《风从海上来》五版同帧对照。全景、原片与补画版、同位置局部，各播放一遍。"""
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
OUT = TASK / "exports"
SOURCES = (
    TASK.parent / "t-20261217-051727-bdc02b02/exports/v001/film.mp4",
    TASK.parent / "t-20261217-055533-6a71f87b/results/artemis.mp4",
    OUT / "C.mp4", OUT / "D.mp4", OUT / "E.mp4",
)
NAMES = ("原片   /   V3.1", "Topaz   /   Artemis LQ", "Real-CUGAN",
         "Real-ESRGAN   /   AnimeVideo", "局部补画合成")
PASSES = ("五版同播", "全画面对照", "同位置局部")
SHOTS = ("转头   /   侧脸与刘海", "特写   /   眼睑与虹膜", "中景   /   发梢与围巾")
FRAMES, FPS, RATE = 248, 24, 48000
CUTS = (0, 54, 177, FRAMES)
# Top-left coordinates in the common 2048 × 1152 space. Keep 4:2:0 chroma aligned.
CROPS = ((514, 8), (672, 0), (140, 144))
W, H, SIDE, FOOT = 1920, 960, 24, 76
PW, PH, DETAIL = 928, 522, 750
BG, PANEL, FG, DIM, LINE = "#0C1D28", "#122B39", "#F6F6EF", "#ACC1CA", "#384C57"
SEA, SUN = "#8CE4D8", "#FFC79A"
TINT = (SEA, "#ABD6FF", "#C5C1FE", "#A2DBBF", SUN)
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
BOLD, REG, LATIN = "msyhbd.ttc", "msyh.ttc", "segoeuib.ttf"
CMD = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-filter_complex_threads", "2"]


def check(path, width, height, frames, *, sound=False):
    if not path.is_file():
        raise FileNotFoundError(path)
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-threads", "2", "-count_frames",
                                   "-show_streams", "-of", "json", str(path)])
    streams = json.loads(raw)["streams"]
    v, = [s for s in streams if s["codec_type"] == "video"]
    if ((v["width"], v["height"], int(v["nb_read_frames"])) != (width, height, frames)
            or any(Fraction(v[k]) != FPS for k in ("avg_frame_rate", "r_frame_rate"))
            or v.get("color_space", "bt709") != "bt709" or v.get("color_range", "tv") != "tv"):
        raise ValueError(f"需要 {width}×{height}，{frames} 帧，24 fps，BT.709 视频范围，收到 {path}")
    if sound:
        a, = [s for s in streams if s["codec_type"] == "audio"]
        if (int(a["sample_rate"]) != RATE or a["channels"] != 2
                or abs(float(a["duration"]) - frames / FPS) > .024):
            raise ValueError(f"需要与画面等长的 48 kHz 立体声，收到 {path}")


def panels(phase):
    if phase == 0:
        return [(i, SIDE + i % 3 * 632, 134 + i // 3 * 408, 608, 342) for i in range(5)]
    y, h = (190, PH) if phase == 1 else (134, DETAIL)
    return [(0, SIDE, y, PW, h), (4, W - SIDE - PW, y, PW, h)]


@lru_cache(maxsize=24)
def font(file, size):
    return ImageFont.truetype(str(FONTS / file), size)


def artwork(phase):
    """Only the type and graphics are supersampled. No film pixels pass through Pillow."""
    canvas = Image.new("RGB", (2 * W, 2 * (H - FOOT)), BG)
    pen = ImageDraw.Draw(canvas)

    def label(x, y, s, size=23, color=FG, file=REG, anchor="lm"):
        pen.text((2*x, 2*y), s, fill=color, font=font(file, 2*size), anchor=anchor)

    def line(points, color=LINE, width=2):
        pen.line([(2*x, 2*y) for x, y in points], fill=color, width=2*width, joint="curve")

    def box(x, y, w, h, color, r=8):
        pen.rounded_rectangle((2*x, 2*y, 2*(x+w), 2*(y+h)), fill=color, radius=2*r)

    for y, c in ((32, SEA), (43, DIM)):
        line([(SIDE+i/2, y-4*math.sin(i*.096)) for i in range(91)], c, 3)
    label(86, 36, "风从海上来", 32, FG, BOLD)
    line([(271, 23), (271, 51)])
    label(298, 37, "V3.1   /   高清与动作对照", 23, DIM)
    for i, name in enumerate(PASSES):
        x = 1320 + 206*i
        c = (SEA, FG, SUN)[i] if i == phase else DIM
        box(x, 21, 32, 32, c if i == phase else LINE, 16)
        label(x+16, 36, str(i+1), 21, BG if i == phase else DIM, LATIN, "mm")
        label(x+44, 36, name, 22, c, BOLD if i == phase else REG)
        if i < 2:
            line([(x+168, 37), (x+188, 37)])
    line([(SIDE, 72), (W-SIDE, 72)], width=1)

    for i, x, y, w, h in panels(phase):
        cy = y - (33 if phase != 1 else 52)
        box(x, cy-17, 36, 36, TINT[i])
        label(x+18, cy, "ABCDE"[i], 25, BG, LATIN, "mm")
        label(x+50, cy, NAMES[i], 24 if phase == 0 else 29, FG, BOLD)
        if phase == 2:
            note = "Lanczos  2×   /   同位置裁切" if i == 0 else "原像素   /   1:1"
        else:
            note = "1024 × 576" if i == 0 else "2048 × 1152"
        label(x+w, cy+1, note, 20 if phase == 0 else 23, DIM, REG, "rm")
        line([(x, y-2), (x+w-1, y-2)], TINT[i], 3)

    if phase == 0:
        x, y = 1288, 542
        label(x, y-33, "播放顺序", 24, FG, BOLD)
        label(x+608, y-32, "24 fps   /   31 s", 20, DIM, REG, "rm")
        box(x, y, 608, 342, PANEL)
        for n, (time, title, note) in enumerate((
                ("00:00.0", "五版同播", "A – E   /   全画面"),
                ("00:10.3", "原片与补画合成", "A 与 E   /   全画面"),
                ("00:20.7", "人物局部", "A 与 E   /   同位置裁切"))):
            cy = y+57+114*n
            c = (SEA, FG, SUN)[n]
            label(x+32, cy, time, 28, c, "consolab.ttf")
            label(x+204, cy-17, title, 26, c, BOLD)
            label(x+204, cy+20, note, 21, DIM)
            if n < 2:
                line([(x+32, cy+57), (x+576, cy+57)], width=1)
    elif phase == 1:
        # The diagrams preview the exact crops of the next pass without drawing on the film.
        for i, (cx, cy) in enumerate(CROPS):
            x = SIDE + 632*i
            box(x, 752, 608, 126, PANEL)
            box(x+23, 770, 160, 90, LINE, 2)
            box(x+23+cx*160/2048, 770+cy*90/1152, PW*160/2048, DETAIL*90/1152, SUN, 2)
            label(x+210, 793, SHOTS[i], 24, FG, BOLD)
            label(x+210, 836, f"下段局部    F{CUTS[i]:03} – F{CUTS[i+1]-1:03}", 20, DIM)
    return canvas.resize((W, H-FOOT), Image.Resampling.LANCZOS)


def footer(phase, frame):
    s = int(frame >= CUTS[1]) + int(frame >= CUTS[2])
    strip = Image.new("RGB", (W, FOOT), BG)
    pen = ImageDraw.Draw(strip)
    tint = (SEA, FG, SUN)[phase]
    pen.text((SIDE, 48), f"0{s+1}    {SHOTS[s]}", font=font(BOLD, 24), fill=FG, anchor="lm")
    note = ("五版同步   /   原声", "全画面   /   928 × 522", "同位置裁切   /   928 × 750")[phase]
    pen.text((1268, 49), note, font=font(REG, 22), fill=tint, anchor="rm")
    sec, tick = divmod(frame, FPS)
    pen.text((1518, 50), f"00:{sec:02}:{tick:02}", font=font("consola.ttf", 26), fill=FG, anchor="rm")
    pen.line((1559, 34, 1559, 64), LINE, 2)
    pen.text((1592, 49), "原帧", font=font(REG, 23), fill=DIM, anchor="lm")
    pen.text((W-SIDE, 50), f"F{frame:03} / F{FRAMES-1:03}", font=font("consolab.ttf", 28),
             fill=FG, anchor="rm")

    def position(t):
        return SIDE + round((W-2*SIDE) * t / FRAMES)

    x = position(frame+1)
    pen.line((SIDE, 16, W-SIDE, 16), LINE, 3)
    pen.line((SIDE, 16, x, 16), tint, 3)
    for cut in CUTS[1:-1]:
        p = position(cut)
        pen.line((p, 10, p, 22), DIM, 2)
    pen.ellipse((x-5, 11, x+5, 21), tint)
    return strip.tobytes()


def filters(phase):
    convert = "scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p"
    graph = [f"[0:v]{convert},loop=loop=-1:size=1:start=0,settb=1/24,setpts=N[ui]",
             f"[1:v]{convert},settb=1/24,setpts=N[bar]",
             "[ui][bar]vstack=inputs=2:shortest=1[base0]"]

    def axis(k):
        a, b, c = (xy[k] for xy in CROPS)
        return f"'if(lt(n,{CUTS[1]}),{a},if(lt(n,{CUTS[2]}),{b},{c}))'"

    for j, (i, x, y, w, h) in enumerate(panels(phase)):
        ops = ["settb=1/24", "setpts=N"]
        if phase != 2 or i == 0:
            sw, sh = (2048, 1152) if phase == 2 else (w, h)
            ops.append(f"scale={sw}:{sh}:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709"
                       ":in_range=tv:out_range=tv")
        if phase == 2:
            ops.append(f"crop={w}:{h}:x={axis(0)}:y={axis(1)}")
        graph.append(f"[{2+j}:v]{','.join(ops)},setsar=1,format=yuv420p[tile{j}]")
        graph.append(f"[base{j}][tile{j}]overlay={x}:{y}:format=yuv420:shortest=1[base{j+1}]")
    graph.append(f"[base{len(panels(phase))}]setsar=1,settb=1/24,setpts=N[out]")
    return ";".join(graph)


def render(phase, folder):
    sheet = folder / f"sheet{phase}.png"
    artwork(phase).save(sheet)
    args = [*CMD, "-framerate", str(FPS), "-i", str(sheet),
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{FOOT}",
            "-framerate", str(FPS), "-i", "pipe:0"]
    for i, *_ in panels(phase):
        args += ["-threads", "2", "-i", str(SOURCES[i])]
    # Bound the bitrate per pass so the combined file fits below the delivery limit.
    args += ["-filter_complex", filters(phase), "-map", "[out]", "-an", "-c:v", "libx264",
             "-threads", "4", "-preset", "fast", "-crf", "13", "-maxrate", "20M", "-bufsize", "20M",
             "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
             "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "24000",
             str(folder / f"part{phase}.mp4")]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for f in range(FRAMES):
            proc.stdin.write(footer(phase, f))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(f"画面生成失败，{PASSES[phase]}")


def build():
    dest = OUT / "compare.mp4"
    if dest.exists():
        raise FileExistsError(dest)
    for i, path in enumerate(SOURCES):
        check(path, 2048 if i else 1024, 1152 if i else 576, FRAMES, sound=i == 0)
    with TemporaryDirectory(prefix="five-", dir=OUT) as tmp:
        folder = Path(tmp)
        for i, name in enumerate(PASSES):
            print(f"{i+1} / {len(PASSES)}   {name}", flush=True)
            render(i, folder)
        playlist = folder / "parts.ffconcat"
        entries = [f"file part{i}.mp4\nduration {FRAMES/FPS:.12f}\n" for i in range(len(PASSES))]
        playlist.write_text("ffconcat version 1.0\n" + "".join(entries), encoding="ascii")
        samples = FRAMES * RATE // FPS
        audio = (f"[1:a]atrim=end_sample={samples},asetpts=PTS-STARTPTS,apad=whole_len={samples},"
                 f"aloop=loop={len(PASSES)-1}:size={samples},atrim=end_sample={samples*len(PASSES)},"
                 "asetpts=N/SR/TB[sound]")
        output = folder / "compare.mp4"
        subprocess.run([*CMD, "-f", "concat", "-safe", "1", "-i", str(playlist), "-i", str(SOURCES[0]),
                        "-filter_complex", audio, "-map", "0:v", "-map", "[sound]", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(output)], check=True)
        check(output, W, H, FRAMES*len(PASSES), sound=True)
        if output.stat().st_size >= 95_000_000:
            raise ValueError("对照片超过 95 MB 交付上限")
        output.rename(dest)
    print(f"{dest}   {dest.stat().st_size/1e6:.2f} MB   744 帧   31 秒")


if __name__ == "__main__":
    build()
