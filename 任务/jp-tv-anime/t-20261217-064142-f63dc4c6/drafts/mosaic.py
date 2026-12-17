"""《风从海上来》四版同帧回看，原速保留开场转头与结尾闭眼。"""
import argparse
import math
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw


# Share the earlier proof's source, typography, palette and stream checks. No import cache.
base = runpy.run_path(str(Path(__file__).with_name("compare_local.py")))
font, check, CMD = base["font"], base["check"], base["CMD"]
REG, BOLD, LATIN = base["REG"], base["BOLD"], base["LATIN"]
BG, FG, DIM, LINE, SEA, SUN = (base[k] for k in ("BG", "FG", "DIM", "LINE", "SEA", "SUN"))
OUT = base["TASK"] / "exports"
SOURCES = (base["E"], OUT / "Animagine.mp4", OUT / "Klein-R.mp4", OUT / "F.mp4")
DEST = OUT / "models.mp4"
FPS, SR = 24, 48000
W, H, FOOT, PW, PH = 1624, 1072, 62, 780, 420
SPANS = ((0, 54), (177, 248))
FRAMES = [n for start, stop in SPANS for n in range(start, stop)]
PANELS = ((24, 114), (820, 114), (24, 590), (820, 590))


def artwork(model):
    sheet = Image.new("RGB", (W*2, (H-FOOT)*2), BG)
    pen = ImageDraw.Draw(sheet)

    def title(x, y, label, size=23, color=FG, file=REG, anchor="lm"):
        pen.text((2*x, 2*y), label, font=font(file, 2*size), fill=color, anchor=anchor)

    def line(points, color=LINE, width=2):
        pen.line([(2*x, 2*y) for x, y in points], fill=color, width=2*width, joint="curve")

    for y, color in ((27, SEA), (38, DIM)):
        line([(24+i/2, y-4*math.sin(i*.096)) for i in range(91)], color, 3)
    title(86, 31, "风从海上来", 30, FG, BOLD)
    line([(260, 18), (260, 46)])
    title(284, 32, "人物补画   /   四版同帧", 23, DIM)
    title(W-24, 32, "原速   ·   24 fps      /      780 × 420 像素      /      1:1", 21, DIM, REG, "rm")
    line([(24, 61), (W-24, 61)], width=1)
    labels = (("GPT Image", SEA), ("Animagine XL 4.0", "#ABD6FF"),
              ("FLUX.2 Klein 9B   /   返修", "#C5C1FE"), (model, SUN))
    for i, ((x, y), (name, color)) in enumerate(zip(PANELS, labels)):
        cy = y-28
        pen.rounded_rectangle((2*x, 2*(cy-14), 2*(x+42), 2*(cy+16)), radius=12, fill=color)
        title(x+21, cy, f"{i+1:02}", 20, BG, LATIN, "mm")
        size = 25
        while size > 16 and font(BOLD, 2*size).getlength(name) > 2*(PW-72):
            size -= 1
        if font(BOLD, 2*size).getlength(name) > 2*(PW-72):
            raise ValueError("请缩短 --model 标签")
        title(x+56, cy, name, size, FG, BOLD)
        line([(x, y-2), (x+PW-1, y-2)], color, 3)
    return sheet.resize((W, H-FOOT), Image.Resampling.LANCZOS)


def bars():
    def pos(n):
        return 24 + round((W-48)*n/len(FRAMES))

    for i, n in enumerate(FRAMES):
        strip = Image.new("RGB", (W, FOOT), BG)
        pen = ImageDraw.Draw(strip)
        first = n < SPANS[0][1]
        color = SEA if first else SUN
        title = "开场转头    /    F000 – F053" if first else "结尾闭眼    /    F177 – F247"
        pen.text((24, 39), title, font=font(BOLD, 22), fill=FG, anchor="lm")
        sec, tick = divmod(n, FPS)
        pen.text((1238, 40), f"00:{sec:02}:{tick:02}", font=font("consola.ttf", 25), fill=FG, anchor="rm")
        pen.line((1274, 26, 1274, 52), LINE, 2)
        pen.text((1306, 39), "原帧", font=font(REG, 22), fill=DIM, anchor="lm")
        pen.text((W-24, 40), f"F{n:03} / F247", font=font("consolab.ttf", 27), fill=FG, anchor="rm")
        x, cut = pos(i+1), pos(SPANS[0][1])
        pen.line((24, 12, W-24, 12), LINE, 3)
        pen.line((24, 12, x, 12), color, 3)
        pen.line((cut, 6, cut, 18), DIM, 2)
        pen.ellipse((x-5, 7, x+5, 17), color)
        yield strip.tobytes()


def graph():
    convert = "scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p"
    ops = [f"[0:v]{convert},loop=loop=-1:size=1:start=0,settb=1/24,setpts=N[ui]",
           f"[1:v]{convert},settb=1/24,setpts=N[bar]",
           "[ui][bar]vstack=inputs=2:shortest=1[bg0]"]
    select = "+".join(f"between(n,{a},{b-1})" for a, b in SPANS)
    # Fixed 4:2:0-aligned crop per original shot, before discarding the dialogue.
    for i, (x, y) in enumerate(PANELS):
        ops.append(f"[{i+2}:v]crop={PW}:{PH}:x='if(lt(n,177),520,240)':y='if(lt(n,177),246,296)',"
                   f"select='{select}',settb=1/24,setpts=N,setsar=1,format=yuv420p[p{i}]")
        ops.append(f"[bg{i}][p{i}]overlay={x}:{y}:format=yuv420:shortest=1[bg{i+1}]")
    ops += ["[bg4]setsar=1,settb=1/24,setpts=N[out]", "[2:a:0]asplit=2[src0][src1]"]
    for i, (a, b) in enumerate(SPANS):
        ops.append(f"[src{i}]atrim=start_sample={a*SR//FPS}:end_sample={b*SR//FPS},asetpts=N/SR/TB[a{i}]")
    ops.append("[a0][a1]concat=n=2:v=0:a=1,asetpts=N/SR/TB[sound]")
    return ";".join(ops)


def build(model, sources=SOURCES, dest=DEST):
    if dest.exists():
        raise FileExistsError(dest)
    for path in set(sources):
        check(path, 2048, 1152, 248)
    with TemporaryDirectory(prefix="mosaic-", dir=dest.parent) as temp:
        sheet, output = Path(temp)/"layout.png", Path(temp)/"mosaic.mp4"
        artwork(model).save(sheet)
        args = [*CMD, "-framerate", str(FPS), "-i", str(sheet), "-f", "rawvideo", "-pixel_format",
                "rgb24", "-video_size", f"{W}x{FOOT}", "-framerate", str(FPS), "-i", "pipe:0"]
        for path in sources:
            args += ["-threads", "2", "-i", str(path)]
        args += ["-filter_complex", graph(), "-map", "[out]", "-map", "[sound]", "-c:v", "libx264",
                 "-threads", "4", "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p",
                 "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
                 "-color_trc", "iec61966-2-1", "-video_track_timescale", "24000",
                 "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(output)]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
            for frame in bars():
                proc.stdin.write(frame)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("四版对照导出失败")
        check(output, W, H, len(FRAMES))
        output.rename(dest)
    print(f"{dest}   {len(FRAMES)} 帧   {len(FRAMES)/FPS:.3f} 秒")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen Image 2.1", help="右下角 F 版模型名称")
    build(parser.parse_args().model.strip() or "Qwen Image 2.1")
