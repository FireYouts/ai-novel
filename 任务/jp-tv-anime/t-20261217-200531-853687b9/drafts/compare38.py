"""前两幕同步对照。直接运行输出 exports/compare.mp4。--preview [114 170 …] 仅在外置缓存试排版。"""
import argparse
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "t-20261217-182355-2b80df5b"
OLD, NEW = (p / "exports/v001/film.mp4" for p in (BASE, ROOT))
OUT = ROOT / "exports/compare.mp4"
CACHE = Path("E:/AI/AnimeVoiceLocal/QA") / ROOT.name
FPS, TOTAL = 24, 768
W, H, TOP, FOOT, EDGE, GAP = 1280, 720, 96, 80, 12, 8
WIDTH = 2 * (W + EDGE) + GAP
BG, TEXT, FADE = "#11252E", "#FFF8E9", "#B6CAD0"
GOLD, MINT, RAIL = "#FFCF93", "#82E1D0", "#425764"
FONT = Path("C:/Windows/Fonts")
SHOTS = [0, 52, 154, 259, 320, 448, 576, 690, TOTAL]

# 画面提示在动作前后停留，避免只闪现两三帧。帧号指整片，F000 为第一帧。
CUES = [
    (0,   "偷糖",     "指尖与糖碟的接触",      ""),
    (52,  "抬指叮嘱", "闭眼时的脸部轮廓",      "F114–116"),
    (154, "指向凳面", "肩臂比例与坐姿",        "F154–190"),
    (191, "再次确认", "视线与嘴角的变化",      ""),
    (259, "出声叫停", "表情变化与桌布遮挡",    ""),
    (320, "侧面滑行", "原镜参照 · 腿长与凳高", "F350"),
    (388, "揭开桌布", "发梢与布料的余动",      ""),
    (448, "回身飞吻", "转身时的头身比与落座点", "F448–483"),
    (484, "送出飞吻", "手套、嘴唇与视线",      ""),
    (529, "低头看表", "闭眼时的五官位置",      "F568–569"),
    (576, "低机位过弯", "原镜参照 · 腿部透视",  "F606"),
    (649, "伸手拦截", "减速与掌心位置",        ""),
    (690, "切入 Q 版", "掌心压脸与双腿余动",    ""),
]


@lru_cache(None)
def font(name, size):
    return ImageFont.truetype(str(FONT / name), size)


def text(draw, x, y, string, color, size, name="msyhbd.ttc", align="center"):
    face = font(name, size)
    l, t, r, b = draw.textbbox((0, 0), string, font=face)
    x -= {"center": (l + r)/2, "left": l, "right": r}[align]
    draw.text((round(x), round(y-(b+t)/2)), string, color, font=face)


@lru_cache(None)
def bar_base(cue, placeholder):
    # 仅把上下信息条从 PIL 送入 FFmpeg。影片像素保持 YUV，不经 PIL 往返转换。
    bar = Image.new("RGB", (WIDTH, TOP + FOOT), BG)
    d = ImageDraw.Draw(bar)
    y = TOP // 2 - 2
    for right, color, code, name in [
        (False, GOLD, "V3.7", "原版"),
        (True, MINT, "V3.8", "旧片占位" if placeholder else "修订版"),
    ]:
        left = EDGE + (W + GAP if right else 0)
        d.rectangle((left, TOP-4, left+W-1, TOP-1), color)
        x = WIDTH-48 if right else 48
        align = "right" if right else "left"
        text(d, x, y, code, color, 46, "seguisb.ttf", align)
        text(d, x+(-126 if right else 126), y, name, TEXT, 35, align=align)
    start, action, focus, mark = cue
    shot = sum(n <= start for n in SHOTS)
    parts = [(f"S{shot:02d}", "consolab.ttf", 32, FADE),
             (action, "msyhbd.ttc", 35, TEXT),
             (focus, "msyh.ttc", 34, TEXT)]
    if mark:
        parts.append((mark, "seguisb.ttf", 31, GOLD if "参照" in focus else MINT))
    sizes = [round(d.textlength(s, font=font(f, n))) for s, f, n, _ in parts]
    x = (WIDTH - sum(sizes) - (len(parts)-1)*48) // 2
    for i, ((s, f, n, color), width) in enumerate(zip(parts, sizes)):
        if i == 2:
            d.line((x-24, y-15, x-24, y+15), RAIL, 2)
        text(d, x, y, s, color, n, f, "left")
        x += width + 48
    text(d, 164, TOP+40, "/ F767", FADE, 30, "consola.ttf", "left")
    text(d, WIDTH-48, TOP+40, "/ 00:32", FADE, 30, "consola.ttf", "right")
    return bar


def bars(frame, placeholder):
    cue = next(c for c in reversed(CUES) if frame >= c[0])
    bar = bar_base(cue, placeholder).copy()
    d, y = ImageDraw.Draw(bar), TOP+40
    text(d, 48, y, f"F{frame:03d}", TEXT, 41, "consolab.ttf", "left")
    text(d, WIDTH-192, y, f"00:{frame//FPS:02d}", TEXT, 36, "consolab.ttf", "right")
    left, right = 306, WIDTH-346
    def pos(n):
        return left + round(n * (right-left)/TOTAL)
    pointer = pos(frame+1)
    for a, b in zip(SHOTS, SHOTS[1:]):
        x, end = pos(a)+3, pos(b)-3
        d.rounded_rectangle((x, y-4, end, y+4), radius=4, fill=RAIL)
        if pointer > x:
            d.rounded_rectangle((x, y-4, min(pointer, end), y+4), radius=4, fill=MINT)
    d.ellipse((pointer-8, y-8, pointer+8, y+8), TEXT)
    return bar.tobytes()


def check(path, size):
    """检查左右两片及成片的显示时间轴。保留音频的包内容、时码及预跳样本信息。"""
    data = json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-show_packets", "-show_streams", "-show_data_hash", "sha256",
        "-show_entries", "stream=index,codec_type,codec_name,width,height,time_base,avg_frame_rate,"
        "sample_rate,channels,start_time,duration:packet=stream_index,pts,dts,duration,size,data_hash",
        "-of", "json", path]))
    video, = [s for s in data["streams"] if s["codec_type"] == "video"]
    sound, = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if (video["width"], video["height"]) != size or Fraction(video["avg_frame_rate"]) != FPS:
        raise ValueError(f"画幅或帧率不符 {path}")
    if any(float(s["start_time"]) != 0 or float(s["duration"]) != TOTAL/FPS for s in (video, sound)):
        raise ValueError(f"首帧或时长不符 {path}")
    if (sound["codec_name"], sound["channels"], sound["sample_rate"]) != ("aac", 2, "48000"):
        raise ValueError(f"需要 AAC 48 kHz 立体声 {path}")
    unit = Fraction(video["time_base"])
    pts = sorted((p["pts"]*unit, p["duration"]*unit) for p in data["packets"]
                 if p["stream_index"] == video["index"])
    if pts != [(Fraction(i, FPS), Fraction(1, FPS)) for i in range(TOTAL)]:
        raise ValueError(f"所需的 768 帧时间轴不连续 {path}")
    packets = [p for p in data["packets"] if p["stream_index"] == sound["index"]]
    if not packets or any("data_hash" not in p for p in packets):
        raise ValueError("无法核对 AAC 帧载荷")
    return sound["time_base"], packets


def encode(dest, frames, preview):
    placeholder = preview and not NEW.is_file()
    right = OLD if placeholder else NEW
    filtered = ""
    if preview:
        times = "+".join(f"eq(n\\,{f})" for f in frames)
        filtered = f"select={times},setpts=N/({FPS}*TB),"
    scale = (filtered + f"scale={W}:{H}:flags=lanczos+accurate_rnd:"
             "in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p,setsar=1")
    graph = ";".join([
        f"[0:v:0]{scale},pad={WIDTH//2}:{H}:{EDGE}:0:color={BG}[a]",
        f"[1:v:0]{scale},pad={WIDTH//2}:{H}:{GAP//2}:0:color={BG}[b]",
        "[a][b]hstack=inputs=2:shortest=1[pair]",
        "[2:v:0]scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,split=2[t][b0]",
        f"[t]crop={WIDTH}:{TOP}:0:0[top]",
        f"[b0]crop={WIDTH}:{FOOT}:0:{TOP}[foot]",
        "[top][pair][foot]vstack=inputs=3:shortest=1[out]",
    ])
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-y" if preview else "-n",
           "-filter_complex_threads", "4", "-threads", "3", "-i", OLD,
           "-threads", "3", "-i", right, "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-video_size", f"{WIDTH}x{TOP+FOOT}", "-framerate", str(FPS), "-i", "pipe:0",
           "-filter_complex", graph, "-map", "[out]", "-fps_mode", "passthrough"]
    if preview:
        cmd += ["-an", "-q:v", "2", "-start_number", "0"]
    else:
        cmd += ["-map", "1:a:0", "-c:a", "copy", "-c:v", "libx264", "-threads:v", "6",
                "-preset", "medium", "-tune", "animation", "-crf", "15",
                "-maxrate", "13200k", "-bufsize", "22000k", "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-movflags", "+faststart", "-metadata",
                "title=坐好，薇斯纳！ · 前两幕 V3.7 与 V3.8 同步对照"]
    with sp.Popen([*cmd, dest], stdin=sp.PIPE) as proc:
        for f in frames:
            proc.stdin.write(bars(f, placeholder))
            if not preview and (f+1) % 192 == 0:
                print(f"已送入 {f+1} / {TOTAL} 帧", flush=True)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("对照编码失败")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", nargs="*", type=int, metavar="FRAME",
                        help="指定零基帧号，只在缓存输出试排版 JPEG。新版未出时用旧版占位")
    args = parser.parse_args()
    if args.preview is not None:
        frames = sorted(set(args.preview or [115, 174, 350, 467, 568, 606]))
        if not 0 <= frames[0] <= frames[-1] < TOTAL:
            raise ValueError("预览帧须在 0–767 内")
        CACHE.mkdir(parents=True, exist_ok=True)
        dest = CACHE / "compare38-preview-%02d.jpg"
        encode(dest, frames, True)
        for i, f in enumerate(frames):
            print(f"F{f:03d}", str(dest) % i)
        return
    if OUT.exists():
        raise FileExistsError(f"请保留已有比对后再出片 {OUT}")
    for path in (OLD, NEW):
        info = json.loads(path.with_name("media.json").read_text(encoding="utf-8-sig"))
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != info["sha256"]:
                raise ValueError(f"成片已变动 {path}")
    sound = check(NEW, (2048, 1152))
    if check(OLD, (2048, 1152)) != sound:
        raise ValueError("新旧成片 AAC 包或时码不同")
    with TemporaryDirectory(dir=OUT.parent) as tmp:
        dest = Path(tmp) / OUT.name
        encode(dest, range(TOTAL), False)
        if check(dest, (WIDTH, TOP+H+FOOT)) != sound or dest.stat().st_size >= 60_000_000:
            raise ValueError("AAC 校验或 60 MB 体积约束未通过")
        sp.run(["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-threads", "4", "-i", dest,
                "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
        dest.rename(OUT)
    print(json.dumps(dict(file=str(OUT), size_bytes=OUT.stat().st_size, frames=TOTAL, fps=FPS,
                          canvas=[WIDTH, TOP+H+FOOT], copied_aac_packets=len(sound[1])), ensure_ascii=False))


if __name__ == "__main__":
    main()
