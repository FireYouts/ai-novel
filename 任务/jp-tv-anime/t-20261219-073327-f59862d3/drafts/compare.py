"""Stack S38–40 frame for frame. Label strips sit outside each 1920 × 810 picture."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "inputs/video/original-v314.mp4"
MIX = ROOT / "inputs/audio/mix.wav"
SHOTS = (("S38", 50), ("S39", 42), ("S40", 52))
FRAMES = sum(n for _, n in SHOTS)
FPS = 24
WIDTH, HEIGHT, STRIP = 1920, 810, 78


def check_movie(path, stacked=False):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,time_base,avg_frame_rate:frame=best_effort_timestamp",
        "-of", "json", path]))
    stream, = info["streams"]
    tick = Fraction(stream["time_base"])
    frames = info["frames"]
    h = 2 * (HEIGHT + STRIP) if stacked else HEIGHT
    if (stream["width"] != WIDTH or stream["height"] != h or len(frames) != FRAMES
            or Fraction(stream["avg_frame_rate"]) != FPS or any(
                abs(int(f["best_effort_timestamp"]) * tick - Fraction(i, FPS)) > tick / 2
                for i, f in enumerate(frames))):
        raise ValueError(f"{path} 应为 {WIDTH}×{h}，从零起每秒 {FPS} 帧，共 {FRAMES} 帧")
    if stacked:
        audio = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
            "stream=sample_rate,channels,time_base,duration_ts", "-of", "json", path]))["streams"]
        if (len(audio) != 1 or int(audio[0]["sample_rate"]) != 48000 or audio[0]["channels"] != 2
                or Fraction(audio[0]["time_base"]) * int(audio[0]["duration_ts"]) != FRAMES / FPS):
            raise ValueError("对照版应只有一条 6 秒的 48 kHz 双声道混音")


def labels(index, font):
    """Two supersampled headers per shot. No overlays or picture rescaling."""
    scale = 3
    bar = Image.new("RGB", (WIDTH*scale, STRIP*2*scale), "#101925")
    pen = ImageDraw.Draw(bar)
    title = ImageFont.truetype(str(font), 34*scale)
    number = ImageFont.truetype(str(font), 31*scale)
    version = ImageFont.truetype(str(font), 27*scale)

    def rect(x, y, w, h, color):
        pen.rectangle((x*scale, y*scale, (x+w)*scale-1, (y+h)*scale-1), fill=color)

    def text(x, y, value, face, color):
        box = pen.textbbox((0, 0), value, font=face)
        pen.text((x*scale-box[0], y*scale-(box[1]+box[3])//2), value, font=face, fill=color)

    for i, (name, ver, accent) in enumerate((("原版", "V3.14", "#F6BA78"), ("新版", "V3.15", "#59DAD1"))):
        y = STRIP*i + STRIP//2
        rect(34, y-16, 5, 32, accent)
        text(56, y, name, title, "#F3F6FB")
        text(143, y, ver, version, accent)
        rect(258, y, 1438, 1, "#354457")
        for j in range(len(SHOTS)):
            rect(1725 + j*26, y-2, 20, 5, accent if j == index else "#415265")
        text(1820, y, SHOTS[index][0], number, "#F3F6FB")
    return bar.resize((WIDTH, STRIP*2), Image.Resampling.LANCZOS).tobytes()


def compare(new, target, font):
    if target.exists() or target.suffix.lower() != ".mp4":
        raise ValueError("请给出未使用的 MP4 文件名")
    for path in (OLD, new):
        check_movie(path)
    with wave.open(str(MIX), "rb") as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getnframes()) != (48000, 2, FRAMES*2000):
            raise ValueError("请使用原混音 F1622–1765，48 kHz 双声道，共 288000 个采样")
    bars = [labels(i, font) for i in range(len(SHOTS))]
    graph = (
        "[0:v]scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p,split=2[ab][cd];"
        f"[ab]crop={WIDTH}:{STRIP}:0:0[a];[cd]crop={WIDTH}:{STRIP}:0:{STRIP}[c];"
        "[1:v:0]format=yuv420p[b];[2:v:0]format=yuv420p[d];"
        "[a][b][c][d]vstack=inputs=4:shortest=1,setsar=1[view]")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="compare-") as tmp:
        path = Path(tmp)/"pair.mp4"
        args = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-n",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{STRIP*2}",
                "-framerate", str(FPS), "-i", "pipe:0", "-threads", "3", "-i", OLD,
                "-threads", "3", "-i", new, "-i", MIX,
                "-filter_complex_threads", "3", "-filter_complex", graph,
                "-map", "[view]", "-map", "3:a:0", "-fps_mode", "passthrough",
                "-c:v", "libx264", "-preset", "slow", "-crf", "13", "-threads:v", "6",
                "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
                "-color_trc", "iec61966-2-1", "-color_range", "tv",
                "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", path]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
            for bar, (_, length) in zip(bars, SHOTS):
                for _ in range(length):
                    proc.stdin.write(bar)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("对照视频编码失败")
        check_movie(path, stacked=True)
        with path.open("rb") as src, target.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new", type=Path, help="新版 1920×810，24 fps，144 帧")
    parser.add_argument("--out", type=Path, default=ROOT/"exports/comparison.mp4")
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/msyhbd.ttc"))
    args = parser.parse_args()
    compare(args.new, args.out, args.font)
