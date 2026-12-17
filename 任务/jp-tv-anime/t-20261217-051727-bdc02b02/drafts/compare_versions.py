"""风从海上来 · 两轮原声和三段局部回看。直接运行，另存请指定 --out 文件名。"""
import argparse
from dataclasses import dataclass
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
OLD = TASK.parent / "t-20261217-043606-a0316586/exports/v001/film.mp4"
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
TOTAL, FPS, SR = 248, 24, 48000
W, TOP, BOTTOM = 1920, 140, 94
SIDE, PW, PH = 24, 928, 522
BG, FG, DIM, LINE = "#0C1D28", "#F6F6EF", "#ACC1CA", "#384C57"
SEA, SUN = "#8CE4D8", "#FFC79A"
CMD = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-filter_complex_threads", "2"]


@dataclass(frozen=True)
class Pass:
    phase: int
    start: int = 0
    stop: int = TOTAL
    crop: str = ""
    caption: str = ""

    @property
    def repeats(self):
        return 2 if self.crop else 1

    @property
    def length(self):
        return self.repeats * (self.stop - self.start)


EYES = "576:324:286:24"
PASSES = (
    Pass(0), Pass(1),
    Pass(2, 16, 44, "672:378:124:20", "转头  ·  侧脸到正面的轮廓"),
    Pass(2, 54, 85, EYES, "眼神  ·  问候时的视线落点"),
    Pass(2, 108, 169, EYES, "眼神  ·  睁眼与视线移动"),
)


def check(path, width, height, frames):
    if not path.is_file():
        raise FileNotFoundError(path)
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-threads", "2",
                                   "-count_frames", "-show_streams", "-of", "json", str(path)])
    streams = json.loads(raw)["streams"]
    video, = [s for s in streams if s["codec_type"] == "video"]
    audio, = [s for s in streams if s["codec_type"] == "audio"]
    if ((video["width"], video["height"], int(video["nb_read_frames"])) != (width, height, frames)
            or any(Fraction(video[k]) != FPS for k in ("avg_frame_rate", "r_frame_rate"))):
        raise ValueError(f"视频规格不符，预期 {width}×{height}，{frames} 帧，{FPS} fps，收到 {path}")
    if (int(audio["sample_rate"]) != SR or audio["channels"] != 2
            or abs(float(audio["duration"]) - frames / FPS) > .002):
        raise ValueError(f"需要与画面等长的 48 kHz 立体声，收到 {path}")


@lru_cache(maxsize=12)
def font(file, size):
    return ImageFont.truetype(str(FONTS / file), size)


def labels(phase, caption):
    """Draw just the margins at double resolution. FFmpeg handles the two videos."""
    sheet = Image.new("RGB", (2*W, 2*(TOP+BOTTOM)), BG)
    pen = ImageDraw.Draw(sheet)

    def title(x, y, s, size=23, color=FG, file="msyh.ttc", anchor="lm"):
        pen.text((2*x, 2*y), s, fill=color, font=font(file, 2*size), anchor=anchor)

    def line(points, color=LINE, width=2):
        pen.line([(2*x, 2*y) for x, y in points], fill=color, width=2*width, joint="curve")

    def box(x, y, w, h, color, r=8):
        pen.rounded_rectangle((2*x, 2*y, 2*(x+w), 2*(y+h)), fill=color, radius=2*r)

    for y, c in ((32, SEA), (43, DIM)):
        line([(SIDE+i/2, y-4*math.sin(i*.096)) for i in range(91)], c, 3)
    title(86, 36, "风从海上来", 32, FG, "msyhbd.ttc")
    line([(271, 23), (271, 51)])
    title(298, 37, "人物表演对照", 23, DIM)
    for i, name in enumerate(("听原版", "听新版", "局部回看")):
        x = 1388 + 182*i
        active = i == phase
        color = (SEA, SUN, FG)[i] if active else DIM
        box(x, 21, 32, 32, color if active else LINE, 16)
        title(x+16, 36, str(i+1), 21, BG if active else DIM, "segoeuib.ttf", "mm")
        title(x+44, 36, name, 22, color, "msyhbd.ttc" if active else "msyh.ttc")
        if i < 2:
            line([(x+126, 37), (x+164, 37)])
    line([(SIDE, 72), (W-SIDE, 72)], width=1)
    for i, (x, mark, name, version, color) in enumerate((
            (SIDE, "A", "原版", "3.0", SEA),
            (W-PW-SIDE, "B", "新版", "3.1", SUN))):
        active = phase == i
        box(x, 87, 41, 39, color)
        title(x+20, 105, mark, 27, BG, "segoeuib.ttf", "mm")
        title(x+58, 105, name, 28, FG, "msyhbd.ttc")
        title(x+129, 106, f"V{version}", 25, DIM, "segoeui.ttf")
        if active:
            box(x+PW-174, 86, 174, 40, color, 20)
            for n, h in enumerate((5, 12, 21, 10, 16, 7)):
                box(x+PW-153+n*5, 106-h/2, 3, h, BG, 1)
            title(x+PW-111, 105, f"正听 {mark} 版", 22, BG, "msyhbd.ttc")
            line([(x, 138), (x+PW, 138)], color, 3)
        else:
            title(x+PW, 105, "静音", 22, DIM, anchor="rm")
    color = (SEA, SUN, FG)[phase]
    title(SIDE, TOP+57, caption, 25, FG, "msyhbd.ttc")
    title(1350, TOP+58, "0.5×   局部放大" if phase == 2 else "1.0×   原速", 23, color)
    line([(1559, TOP+42), (1559, TOP+74)])
    title(1592, TOP+58, "原帧", 23, DIM)
    return sheet.resize((W, TOP+BOTTOM), Image.Resampling.LANCZOS)


def strips(part):
    templates = {}
    for f in range(part.start, part.stop):
        caption = part.caption or (
            "01   转头与发梢" if f < 54 else "02   视线与对白" if f < 177 else "03   衣发与收势")
        if caption not in templates:
            templates[caption] = labels(part.phase, caption)
        image = templates[caption].copy()
        pen = ImageDraw.Draw(image)
        pen.text((W-SIDE, TOP+59), f"F{f:03} / F{TOTAL-1:03}", font=font("consolab.ttf", 28),
                 fill=FG, anchor="rm")
        y = TOP+20
        color = (SEA, SUN, FG)[part.phase]
        def position(n):
            return SIDE + round((W-2*SIDE) * (n-part.start) / (part.stop-part.start))
        x = position(f+1)
        pen.line((SIDE, y, W-SIDE, y), LINE, 3)
        pen.line((SIDE, y, x, y), color, 3)
        if not part.crop:
            for cut in (54, 177):
                pos = position(cut)
                pen.line((pos, y-6, pos, y+6), DIM, 2)
        pen.ellipse((x-5, y-5, x+5, y+5), color)
        yield image.tobytes()


def render_part(old, new, part, dest):
    # Process a single range at a time. No GPU, unbounded split buffers, or frame files.
    graph = []
    for i in (0, 1):
        crop = f"crop={part.crop}," if part.crop else ""
        margin = SIDE if i == 0 else W//2-PW-SIDE
        graph.append(f"[{i}:v]trim=start_frame={part.start}:end_frame={part.stop},"
                     f"settb=1/24,setpts=N,{crop}scale={PW}:{PH}:flags=lanczos,"
                     f"setsar=1,format=yuv420p,pad={W//2}:ih:{margin}:0:0x{BG[1:]}[p{i}]")
    graph += [
        "[p0][p1]hstack=inputs=2:shortest=1[pair]",
        "[2:v]format=yuv420p,split[upper][lower]",
        f"[upper]crop={W}:{TOP}:0:0[head]",
        f"[lower]crop={W}:{BOTTOM}:0:{TOP}[foot]",
        "[head][pair][foot]vstack=inputs=3:shortest=1,settb=1/24,"
        f"setpts={part.repeats}*N,tpad=stop=2:stop_mode=clone,fps=24,trim=end_frame={part.length}[out]",
    ]
    cmd = [*CMD, "-threads", "1", "-i", str(old), "-threads", "1", "-i", str(new),
           "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{TOP+BOTTOM}",
           "-framerate", "24", "-i", "pipe:0", "-filter_complex", ";".join(graph),
           "-map", "[out]", "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
           "-crf", "15", "-pix_fmt", "yuv420p", "-video_track_timescale", "24000", str(dest)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for strip in strips(part):
            proc.stdin.write(strip)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(f"对照画面生成失败 {dest.name}")


def build(old, new, dest):
    if dest.exists() or dest.suffix.lower() != ".mp4":
        raise ValueError(f"请指定不存在的 MP4 文件，收到 {dest}")
    for source in (old, new):
        check(source, 1024, 576, TOTAL)
    length = sum(part.length for part in PASSES)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wind-ab-") as tmp:
        folder = Path(tmp)
        playlist = folder / "parts.ffconcat"
        entries = []
        for i, part in enumerate(PASSES):
            path = folder / f"part{i}.mp4"
            render_part(old, new, part, path)
            entries.append(f"file {path.name}\nduration {part.length/FPS:.12f}\n")
        playlist.write_text("ffconcat version 1.0\n"+"".join(entries), encoding="ascii")
        samples = TOTAL * (SR//FPS)
        audio = [f"[{i}:a]atrim=end_sample={samples},asetpts=PTS-STARTPTS,"
                 f"apad=whole_len={samples}[a{i}]" for i in (1, 2)]
        audio.append(f"[a1][a2]concat=n=2:v=0:a=1,apad=whole_len={length*(SR//FPS)}[sound]")
        subprocess.run([*CMD, "-f", "concat", "-safe", "1", "-i", str(playlist),
                        "-i", str(old), "-i", str(new), "-filter_complex", ";".join(audio),
                        "-map", "0:v", "-map", "[sound]", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "256k", "-movflags", "+faststart", str(dest)], check=True)
    check(dest, W, TOP+PH+BOTTOM, length)
    print(f"{dest}   {length} 帧   {length/FPS:.3f} 秒   A 声音 → B 声音 → 静音半速")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="compare.mp4")
    parser.add_argument("--version", default="v001")
    args = parser.parse_args()
    if (Path(args.out).name != args.out or not args.version.startswith('v')
            or len(args.version) < 4 or not args.version[1:].isdigit()):
        parser.error("输出只填 MP4 文件名，版本只填 v001 等目录名")
    build(OLD, TASK/"exports"/args.version/"film.mp4", TASK/"exports"/args.out)
