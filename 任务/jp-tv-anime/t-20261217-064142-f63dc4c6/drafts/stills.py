"""《风从海上来》D / E / F 同帧局部。每格取原片 400 × 248 像素。"""
import argparse
from functools import lru_cache
from io import BytesIO
import math
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


TASK = Path(__file__).resolve().parents[1]
PREVIOUS = TASK.parent / "t-20261217-061733-8012982f/exports"
SOURCES = (PREVIOUS / "D.mp4", PREVIOUS / "E.mp4", TASK / "exports/F.mp4")
OUTPUT = TASK / "results/EF.png"
# Source frame, top-left corner in 2048 × 1152, and neutral inspection labels.
# The opening profile fills the frame. Its eye and nose fit in one 248 px crop.
ROWS = (
    (19, 490, 334, "侧脸", "眼尾与鼻尖"),
    (201, 428, 414, "睁眼", "瞳孔与下颌"),
    (207, 456, 432, "闭眼", "眼睑与嘴角"),
    (229, 484, 446, "侧转", "鼻尖与下颌"),
)
CW, CH, GAP, LEFT, TOP = 400, 248, 16, 164, 136
W = LEFT + 3*CW + 2*GAP + 24
H = TOP + len(ROWS)*(CH+GAP) - GAP + 68
BG, FG, DIM, LINE = "#0C1D28", "#F6F6EF", "#ACC1CA", "#384C57"
SEA, SUN, MINT = "#8CE4D8", "#FFC79A", "#A2DBBF"
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
REG, BOLD = "msyh.ttc", "msyhbd.ttc"


@lru_cache(maxsize=24)
def font(file, size):
    return ImageFont.truetype(str(FONTS / file), 2*size)


def margins(model):
    """Pillow handles only the lettering and background. No film pixels enter this image."""
    canvas = Image.new("RGB", (W*2, H*2), BG)
    draw = ImageDraw.Draw(canvas)

    def text(x, y, s, size=22, color=FG, file=REG, anchor="lm"):
        draw.text((2*x, 2*y), s, font=font(file, size), fill=color, anchor=anchor)

    def line(points, color=LINE, width=2):
        draw.line([(2*x, 2*y) for x, y in points], fill=color, width=width*2, joint="curve")

    for y, tint in ((32, SEA), (43, DIM)):
        line([(24+i/2, y-4*math.sin(i*.096)) for i in range(91)], tint, 3)
    text(86, 36, "风从海上来", 32, FG, BOLD)
    line([(271, 23), (271, 51)])
    text(298, 37, "V3.1   /   人物补画对照", 23, DIM)
    text(W-24, 37, "同帧局部   /   400 × 248 像素   /   1:1", 22, DIM, REG, "rm")
    line([(24, 72), (W-24, 72)], width=1)
    text(24, 103, "原帧", 22, DIM)

    for i, (letter, name, color) in enumerate((
            ("D", "高清底片", MINT), ("E", "GPT Image 补画", SEA), ("F", model, SUN))):
        x = LEFT+i*(CW+GAP)
        draw.rounded_rectangle((2*x, 172, 2*(x+36), 244), radius=16, fill=color)
        text(x+18, 103, letter, 25, BG, "segoeuib.ttf", "mm")
        size = 25
        while size > 16 and font(BOLD, size).getlength(name) > 2*(CW-54):
            size -= 1
        if font(BOLD, size).getlength(name) > 2*(CW-54):
            raise ValueError("请缩短 --model 名称，确保标签完整显示")
        text(x+50, 103, name, size, FG, BOLD)
        line([(x, TOP-2), (x+CW-1, TOP-2)], color, 3)
    for j, (frame, x, y, shot, focus) in enumerate(ROWS):
        cy = TOP+j*(CH+GAP)+CH//2
        text(24, cy-46, f"F{frame:03}", 31, SEA, "consolab.ttf")
        text(24, cy, shot, 23, FG, BOLD)
        text(24, cy+39, focus, 20, DIM)
    text(24, H-33, "每行取同一帧、同一位置，按原始像素展示。", 20, DIM)
    text(W-24, H-33, "2048 × 1152   /   24 fps", 20, DIM, REG, "rm")
    buf = BytesIO()
    canvas.resize((W, H), Image.Resampling.LANCZOS).save(buf, format="PNG")
    return buf.getvalue()


def filters():
    # After select, the crop filter counts just the four retained frames, starting at 0.
    def axis(k):
        expr = str(ROWS[-1][k])
        for i in reversed(range(len(ROWS)-1)):
            expr = f"if(eq(n,{i}),{ROWS[i][k]},{expr})"
        return expr

    selection = "+".join(f"eq(n,{row[0]})" for row in ROWS)
    graph = ["[0:v]format=rgb24[bg0]"]
    for i in range(3):
        graph.append(
            f"[{i+1}:v]select='{selection}',crop={CW}:{CH}:x='{axis(1)}':y='{axis(2)}',"
            "scale=iw:ih:in_color_matrix=bt709:in_range=tv:out_range=full:flags=accurate_rnd+full_chroma_int,"
            f"format=rgb24,tile=1x{len(ROWS)}:padding={GAP}:color=0x{BG[1:]},"
            f"format=rgba,setpts=PTS-STARTPTS[col{i}]")
        graph.append(f"[bg{i}][col{i}]overlay={LEFT+i*(CW+GAP)}:{TOP}:format=rgb:shortest=1[bg{i+1}]")
    graph.append("[bg3]format=rgb24[out]")
    return ";".join(graph)


def build(model, sources=SOURCES, output=OUTPUT):
    if output.exists():
        raise FileExistsError(output)
    args = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-filter_complex_threads", "2",
            "-f", "image2pipe", "-c:v", "png", "-i", "pipe:0"]
    for path in sources:
        if not path.is_file():
            raise FileNotFoundError(path)
        args += ["-threads", "2", "-i", str(path)]
    args += ["-filter_complex", filters(), "-map", "[out]", "-frames:v", "1",
             "-threads", "2", "-c:v", "png", "-f", "image2pipe", "pipe:1"]
    png = subprocess.check_output(args, input=margins(model))
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("未提取到完整的对照图，请检查 D、E、F 片源与帧数")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as dest:
        dest.write(png)
    print(f"{output}   {W} × {H}   {len(ROWS)} 帧 × 3 版")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="本机模型", help="F 列的本地模型名称")
    build(parser.parse_args().model.strip() or "本机模型")
