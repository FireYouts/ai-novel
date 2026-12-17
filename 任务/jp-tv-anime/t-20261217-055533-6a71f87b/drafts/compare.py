"""风从海上来 · V3.1 高清试验。同帧全景和同位置原像素局部，各听一次原声。"""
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
MODELS = {"proteus": "Proteus", "artemis": "Artemis", "gaia": "Gaia"}
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
TOTAL, FPS, SR = 248, 24, 48000
W, TOP, BOTTOM = 1920, 140, 94
SIDE, PW, PH = 24, 928, 522
BG, FG, DIM, LINE = "#0C1D28", "#F6F6EF", "#ACC1CA", "#384C57"
SEA, SUN = "#8CE4D8", "#FFC79A"
CMD = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-filter_complex_threads", "2"]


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
            or abs(float(audio["duration"]) - frames / FPS) > .024):
        raise ValueError(f"需要与画面等长的 48 kHz 立体声，收到 {path}")


@lru_cache(maxsize=12)
def font(file, size):
    return ImageFont.truetype(str(FONTS / file), size)


def labels(phase, caption, model):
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
    title(298, 37, "V3.1   /   高清试验", 23, DIM)
    for i, name in enumerate(("全画面对照", "原像素局部")):
        x = 1518 + 222*i
        active = i == phase
        color = (SEA, SUN)[i] if active else DIM
        box(x, 21, 32, 32, color if active else LINE, 16)
        title(x+16, 36, str(i+1), 21, BG if active else DIM, "segoeuib.ttf", "mm")
        title(x+44, 36, name, 22, color, "msyhbd.ttc" if active else "msyh.ttc")
        if i == 0:
            line([(x+169, 37), (x+198, 37)])
    line([(SIDE, 72), (W-SIDE, 72)], width=1)
    for x, mark, name, color in ((SIDE, "A", "普通放大   /   Lanczos", SEA),
                                  (W-PW-SIDE, "B", f"Topaz   /   {model}", SUN)):
        box(x, 87, 41, 39, color)
        title(x+20, 105, mark, 27, BG, "segoeuib.ttf", "mm")
        title(x+58, 105, name, 28, FG, "msyhbd.ttc")
        title(x+PW, 105, "928 × 522    /    1:1" if phase else "2048 × 1152", 23, DIM,
              "segoeui.ttf", "rm")
        line([(x, 138), (x+PW, 138)], color, 3)
    title(SIDE, TOP+57, caption, 25, FG, "msyhbd.ttc")
    title(1120, TOP+58, "同位置裁切   ·   原像素" if phase else "等比缩至 928 × 522", 22, (SEA, SUN)[phase])
    line([(1559, TOP+42), (1559, TOP+74)])
    title(1592, TOP+58, "原帧", 23, DIM)
    return sheet.resize((W, TOP+BOTTOM), Image.Resampling.LANCZOS)


def strips(phase, model):
    templates = [labels(phase, caption, model) for caption in (
        "01   转头   /   刘海与脸部轮廓", "02   特写   /   睫毛与虹膜边缘", "03   中景   /   发梢与围巾")]
    for f in range(TOTAL):
        image = templates[int(f >= 54) + int(f >= 177)].copy()
        pen = ImageDraw.Draw(image)
        pen.text((W-SIDE, TOP+59), f"F{f:03} / F{TOTAL-1:03}", font=font("consolab.ttf", 28),
                 fill=FG, anchor="rm")
        sec, tick = divmod(f, FPS)
        pen.text((1518, TOP+59), f"00:{sec:02}:{tick:02}", font=font("consola.ttf", 26),
                 fill=FG, anchor="rm")
        y = TOP+20
        color = (SEA, SUN)[phase]
        def position(n):
            return SIDE + round((W-2*SIDE) * n / TOTAL)
        x = position(f+1)
        pen.line((SIDE, y, W-SIDE, y), LINE, 3)
        pen.line((SIDE, y, x, y), color, 3)
        for cut in (54, 177):
            pos = position(cut)
            pen.line((pos, y-6, pos, y+6), DIM, 2)
        pen.ellipse((x-5, y-5, x+5, y+5), color)
        yield image.tobytes()


def render_part(old, new, phase, model, dest):
    # Both inputs get the exact same operation. Even offsets preserve chroma registration.
    transform = ("crop=928:522:x='if(lt(n,54),536,if(lt(n,177),672,140))':"
                 "y='if(lt(n,54),120,if(lt(n,177),80,186))'" if phase else
                 f"scale={PW}:{PH}:flags=lanczos")
    graph = []
    for i in (0, 1):
        margin = SIDE if i == 0 else W//2-PW-SIDE
        graph.append(f"[{i}:v]settb=1/24,setpts=N,{transform},setsar=1,format=yuv420p,"
                     f"pad={W//2}:ih:{margin}:0:0x{BG[1:]}[p{i}]")
    graph += [
        "[p0][p1]hstack=inputs=2:shortest=1[pair]",
        "[2:v]format=yuv420p,split[upper][lower]",
        f"[upper]crop={W}:{TOP}:0:0[head]",
        f"[lower]crop={W}:{BOTTOM}:0:{TOP}[foot]",
        "[head][pair][foot]vstack=inputs=3:shortest=1,settb=1/24,setpts=N[out]",
    ]
    cmd = [*CMD, "-threads", "2", "-i", str(old), "-threads", "2", "-i", str(new),
           "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{TOP+BOTTOM}",
           "-framerate", "24", "-i", "pipe:0", "-filter_complex", ";".join(graph),
           "-map", "[out]", "-an", "-c:v", "libx264", "-threads", "4", "-preset", "veryfast",
           "-crf", "10", "-pix_fmt", "yuv420p", "-video_track_timescale", "24000", str(dest)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for strip in strips(phase, model):
            proc.stdin.write(strip)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(f"对照画面生成失败 {dest.name}")


def build(model):
    original = TASK / "results/lanczos.mp4"
    enhanced = TASK / "results" / f"{model}.mp4"
    dest = TASK / "exports/compare.mp4"
    if dest.exists():
        raise FileExistsError(dest)
    for source in (original, enhanced):
        check(source, 2048, 1152, TOTAL)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="topaz-ab-", dir=dest.parent) as tmp:
        folder = Path(tmp)
        for phase in (0, 1):
            render_part(original, enhanced, phase, MODELS[model], folder/f"part{phase}.mp4")
        playlist = folder / "parts.ffconcat"
        entries = [f"file part{i}.mp4\nduration {TOTAL/FPS:.12f}\n" for i in (0, 1)]
        playlist.write_text("ffconcat version 1.0\n"+"".join(entries), encoding="ascii")
        samples = TOTAL * (SR//FPS)
        audio = (f"[1:a]atrim=end_sample={samples},asetpts=PTS-STARTPTS,"
                 f"apad=whole_len={samples},aloop=loop=1:size={samples},"
                 f"atrim=end_sample={2*samples},asetpts=N/SR/TB[sound]")
        output = folder/"compare.mp4"
        subprocess.run([*CMD, "-f", "concat", "-safe", "1", "-i", str(playlist),
                        "-i", str(original), "-filter_complex", audio, "-map", "0:v",
                        "-map", "[sound]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                        "-movflags", "+faststart", str(output)], check=True)
        check(output, W, TOP+PH+BOTTOM, 2*TOTAL)
        output.rename(dest)
    print(f"{dest}   {2*TOTAL} 帧   {2*TOTAL/FPS:.3f} 秒   全画面 → 1:1 局部")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    build(parser.parse_args().model)
