"""Build the silent, frame-numbered half-speed review of 风从海上来.

py -3 detail_replay.py --cuts 88 211 --pause 133 --source exports/v001/film.mp4 --out exports/replay.mp4
Frame numbers are zero-based. Each cue is the first frame of the next section.
"""
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
FONT = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
BG, INK, MUTED, SEA, SUN = "#101F2B", "#F3F3ED", "#95AAB8", "#83E3D4", "#FFC38C"
W, H, EDGE, BAR = 1280, 720, 128, 72
LABELS = ("转头", "眼神", "说话", "衣发")
DETAIL = ("抬眼、转面与肩部跟随", "瞳孔位置与眼睑开合", "停句前后的唇形与下颌", "发梢、围巾与翻领的余势")


def task_path(name):
    file = (ROOT / name).resolve()
    if Path(name).is_absolute() or not file.is_relative_to(ROOT):
        raise ValueError(f"请提供任务内相对路径，收到 {name}")
    return file


def probe(path, width, height):
    if not path.is_file():
        raise ValueError(f"找不到回看源片 {path}")
    data = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams",
        "-show_entries", "stream=codec_type,width,height,avg_frame_rate,r_frame_rate,nb_read_frames",
        "-of", "json", str(path)
    ])
    streams = json.loads(data)["streams"]
    video = [s for s in streams if s["codec_type"] == "video"]
    if len(video) != 1:
        raise ValueError("回看只支持单视频流")
    v = video[0]
    if (v["width"], v["height"]) != (width, height) or any(
        Fraction(v[k]) != 24 for k in ("avg_frame_rate", "r_frame_rate")
    ):
        raise ValueError(f"需要 {width}×{height}、24 fps 的视频")
    return int(v["nb_read_frames"]), any(s["codec_type"] == "audio" for s in streams)


def graphics(count, cuts, pause):
    # Draw only the two margins. The central 1024×576 never enters Pillow.
    big = ImageFont.truetype(str(FONT / "msyhbd.ttc"), 44)
    label = ImageFont.truetype(str(FONT / "msyhbd.ttc"), 36)
    regular = ImageFont.truetype(str(FONT / "msyh.ttc"), 32)
    mono = ImageFont.truetype(str(FONT / "consola.ttf"), 34)
    templates = []
    for active in range(4):
        image = Image.new("RGB", (2*W, 4*BAR), BG)
        d = ImageDraw.Draw(image)

        def text(x, y, s, font=regular, fill=INK):
            d.text((2*x, 2*y), s, font=font, fill=fill, anchor="lm")

        for y, color in ((32, SEA), (40, MUTED)):
            d.line([(2*EDGE+i, 2*y-5*math.sin(i*.128)) for i in range(61)], color, 4)
        text(170, 35, "风从海上来", big)
        text(303, 36, "0.5×   静音回看", regular, MUTED)
        for j, name in enumerate(LABELS):
            x = 779 + 99*j
            color = SEA if j == active else MUTED
            text(x, 36, f"{j+1:02}", mono, color)
            text(x+26, 35, name, label if active == j else regular, color)
            if j == active:
                d.rounded_rectangle((2*x, 104, 2*(x+60), 108), radius=2, fill=SEA)
        text(EDGE, BAR+43, f"镜头  {1 if active == 0 else 3 if active == 3 else 2:02}", regular, SEA)
        text(220, BAR+43, DETAIL[active])
        text(770, BAR+43, "原帧", regular, MUTED)
        text(980, BAR+43, "时码", regular, MUTED)
        templates.append(image)

    def position(i):
        return 2*EDGE + round(2*(W-2*EDGE)*i/count)

    for f in range(count):
        stage = sum(f >= cue for cue in (cuts[0], pause, cuts[1]))
        image = templates[stage].copy()
        d = ImageDraw.Draw(image)
        y = (BAR+15)*2
        d.line((position(0), y, position(count), y), "#3D5260", 4)
        d.line((position(0), y, position(f+1), y), SEA, 4)
        for cut in cuts:
            x = position(cut)
            d.line((x, y-8, x, y+8), SUN, 4)
        x = position(f+1)
        d.ellipse((x-6, y-6, x+6, y+6), fill=INK)
        sec, ff = divmod(f, 24)
        mins, ss = divmod(sec, 60)
        hh, mm = divmod(mins, 60)
        text(818, BAR+44, f"F{f:03} / F{count-1:03}", mono)
        text(1038, BAR+44, f"{hh:02}:{mm:02}:{ss:02}:{ff:02}", mono)
        yield image.resize((W, 2*BAR), Image.Resampling.LANCZOS).tobytes()


def build(args):
    source, dest = task_path(args.source), task_path(args.out)
    frames, _ = probe(source, W-2*EDGE, H-2*BAR)
    if not 0 < args.cuts[0] < args.pause < args.cuts[1] < frames:
        raise ValueError(f"需要 0 < 第一切点 < 停句 < 第二切点 < {frames}")
    if dest.exists() or dest.suffix.lower() != ".mp4":
        raise ValueError(f"请指定新的 MP4 文件名，收到 {dest}")
    dest.parent.mkdir(exist_ok=True, parents=True)
    # Integer PTS makes every source frame last two output frames. The cloned
    # tail supplies the final boundary to fps regardless of demuxer duration.
    graph = (
        f"[0:v]settb=1/24,setpts=N,setsar=1,format=yuv420p,pad={W}:ih:{EDGE}:0:0x{BG[1:]}[film];"
        "[1:v]format=yuv420p,split[a][b];"
        f"[a]crop={W}:{BAR}:0:0[head];[b]crop={W}:{BAR}:0:{BAR}[foot];"
        "[head][film][foot]vstack=inputs=3:shortest=1,settb=1/24,setpts=2*N,"
        f"tpad=stop=2:stop_mode=clone,fps=24,trim=end_frame={2*frames}[out]"
    )
    cmd = [
        "ffmpeg", "-v", "error", "-n", "-i", str(source), "-f", "rawvideo",
        "-pixel_format", "rgb24", "-video_size", f"{W}x{2*BAR}", "-framerate", "24",
        "-i", "pipe:0", "-filter_complex", graph, "-map", "[out]", "-an",
        "-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "14",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for strip in graphics(frames, args.cuts, args.pause):
            proc.stdin.write(strip)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg 导出失败")
    if probe(dest, W, H) != (2*frames, False):
        raise RuntimeError("导出片帧数或音轨不符合预期")
    print(f"{args.out}  {frames} → {2*frames} 帧  {frames/12:.3f} 秒  24 fps  静音")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="exports/v001/film.mp4")
    parser.add_argument("--out", default="exports/replay.mp4")
    parser.add_argument("--cuts", type=int, nargs=2, default=(88, 211))
    parser.add_argument("--pause", type=int, default=133)
    try:
        build(parser.parse_args())
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
