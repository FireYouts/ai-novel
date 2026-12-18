"""从任务板编排 24 fps 动态分镜。仅生成带帧号的预览、时间表和待审问题。"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv

FPS = tv.FPS
SAMPLES = 48000 // FPS
STRIP = 52
FFMPEG = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-n"]
QUESTIONS = (
    "作画 · 人物、服装和持物与原画相符吗？最大屈伸处的关节和轮廓成立吗？预演看不出的请标明。",
    "动作 · 哪几帧起势、接触、受力、收势？支点与重心是否可信，接触双方各如何响应？",
    "演出 · 静音看能否读出意图和反应？切入或切出时有没有打断动作？",
    "摄影 · 要看清什么，机位为何动或停？相邻镜头的视线、轴线、构图及光向连续吗？",
    "声音 · 单听后再合看，台词、停顿、环境声和动作音对齐吗？未配的部分请标明。",
)


def timecode(frame):
    sec, f = divmod(frame, FPS)
    minutes, s = divmod(sec, 60)
    return f"{minutes//60:02}:{minutes%60:02}:{s:02}:{f:02}"


def spans(shot):
    """Expose the nearest available layout between poses, never synthesize movement."""
    a, b = shot["use"]
    spec = shot.get("animatic", {})
    tv.require(isinstance(spec, dict) and spec.keys() <= {"file", "method"},
               "单镜 animatic 可填写预演视频 file 和制作方法 method")
    tv.described(spec, " ".join(spec), shot["id"])
    mode = shot.get("engine", {}).get("mode", "FL2VA")
    video = spec.get("file") or (shot["source"] if mode == "External" else None)
    keys = [(g["frame"], g["file"]) for g in shot.get("guides", [])]
    if shot.get("first"):
        keys.insert(0, (0, shot["first"]))
    if shot.get("last"):
        keys.append((shot["frames"]-1, shot["last"]))
    # Identity sheets are not poses. A Ref2VA guide at frame 0 takes precedence.
    if not keys and shot.get("ref_images"):
        keys = [(0, shot["ref_images"][0])]
    if not keys and not video and shot.get("ref_videos"):
        video = shot["ref_videos"][0]
    if video:
        return [dict(file=video, source=[a, b], kind="video")]
    tv.require(keys, f"{shot['id']} 缺起幅原画，请指定 animatic.file 或首张参考图")
    cuts = [0] + [(x[0]+y[0]+1)//2 for x, y in zip(keys, keys[1:])] + [shot["frames"]]
    return [dict(file=name, source=[max(left, a), min(right, b)], kind="hold", key=frame)
            for (frame, name), left, right in zip(keys, cuts, cuts[1:]) if left < b and right > a]


def plan(root, board):
    shots = tv.check(board)
    cursor, rows, files = 0, [], {}
    for shot in shots.values():
        a, b = shot["use"]
        parts = spans(shot)
        for part in parts:
            start, stop = part["source"]
            part["edit"] = [cursor+start-a, cursor+stop-a]
        mode = shot.get("engine", {}).get("mode", "FL2VA")
        method = shot.get("animatic", {}).get("method", mode)
        rows.append(dict(id=shot["id"], edit=[cursor, cursor+b-a], use=[a, b], mode=mode,
                         method=method, parts=parts, action=shot["action"], purpose=shot["purpose"]))
        cursor += b-a
    cues = board.get("animatic_audio", [])
    tv.require(isinstance(cues, list), "animatic_audio 需要临时声音列表")
    for cue in cues:
        tv.described(cue, "file", "临时声音")
        interval, gain = cue["frames"], cue.get("gain_db", 0)
        tv.require(isinstance(interval, list) and len(interval) == 2 and
                   all(type(i) is int for i in interval) and 0 <= interval[0] < interval[1] <= cursor,
                   "临时声音 frames 按整片帧号填写，不能越界")
        tv.require(type(gain) in (int, float) and math.isfinite(gain) and -96 <= gain <= 24,
                   "临时声音 gain_db 用 -96 至 24 的分贝数")
    for item in [part for row in rows for part in row["parts"]] + cues:
        name = item["file"]
        if name not in files:
            files[name] = tv.digest(tv.asset(root, name))
    return dict(board_hash=tv.signature(board), fps=FPS, frames=cursor, shots=rows,
                audio=cues, sha256=files)


def status_for_board(root, board):
    """Match the actual edit, poses and media. Later review notes need no rebuild."""
    try:
        current = plan(root, board)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        return dict(state="missing_input", reason=str(exc))
    versions = tv.asset(root, "revisions/animatic").glob("v[0-9]*/timeline.json")
    for path in sorted(versions, reverse=True):
        try:
            saved = tv.READ(path)
            if all(saved.get(k) == v for k, v in current.items() if k != "board_hash"):
                if tv.digest(path.with_name("animatic.mp4")) == saved["media"]["sha256"]:
                    return dict(state="matched", version=path.parent.name,
                                review=path.with_name("review.md").relative_to(root).as_posix())
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return dict(state="render", reason="当前分镜时码、素材或预演文件未匹配，请重出动态分镜")


def picture_frames(path, part, width, height):
    """Decode only the selected interval, preserving source frame numbers."""
    a, b = part["source"]
    motion = part["kind"] == "video"
    if motion:
        data = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                        "-show_entries", "stream=avg_frame_rate,r_frame_rate",
                                        "-of", "json", str(path)])
        streams = json.loads(data)["streams"]
        tv.require(streams and all(streams[0][k] != "0/0" and Fraction(streams[0][k]) == FPS
                                   for k in ("r_frame_rate", "avg_frame_rate")),
                   f"{path} 预演视频需要恒定 24 fps")
    scale = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
             f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1")
    count = b-a if motion else 1
    trim = f"trim=start_frame={a}:end_frame={b}," if motion else ""
    cmd = [*FFMPEG, "-threads", "2", "-i", str(path), "-map", "0:v:0", "-vf", trim+scale,
           "-frames:v", str(count), "-pix_fmt", "rgb24", "-fps_mode", "passthrough",
           "-f", "rawvideo", "-"]
    size = width*height*3
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as decoder:
        for frame in range(a, b):
            if motion or frame == a:
                pixels = decoder.stdout.read(size)
                tv.require(len(pixels) == size, f"{path} 无法读到源帧 {frame}")
            yield pixels
        tv.require(decoder.wait() == 0, f"{path} 解码出错")


def audio_args(root, cues, frames):
    """Use a finite silent base and sample-accurate placement, ignoring guide sound."""
    args, tracks = [], "[base]"
    filters = [f"anullsrc=r=48000:cl=stereo,atrim=end_sample={frames*SAMPLES}[base]"]
    for i, cue in enumerate(cues, start=1):
        a, b = cue["frames"]
        args += ["-i", str(tv.asset(root, cue["file"]))]
        filters.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
                       f"atrim=end_sample={(b-a)*SAMPLES},asetpts=N/SR/TB,"
                       f"volume={cue.get('gain_db', 0)}dB,adelay={a*SAMPLES}S:all=1[a{i}]")
        tracks += f"[a{i}]"
    if cues:
        filters.append(f"{tracks}amix=inputs={len(cues)+1}:duration=first:normalize=0[mix]")
    return [*args, "-filter_complex", ";".join(filters),
            "-map", "0:v:0", "-map", "[mix]" if cues else "[base]"]


def slate(width, timeline, row, part):
    """The matte lives below the image. It is never sent back as a model reference."""
    fonts = ("C:/Windows/Fonts/msyhbd.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
             "/System/Library/Fonts/PingFang.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    file = next((f for f in fonts if Path(f).is_file()), None)
    font = ImageFont.truetype(file, 18) if file else ImageFont.load_default(size=18)
    matte = Image.new("RGB", (width, STRIP), "#101e30")
    ink = ImageDraw.Draw(matte)
    ink.text((18, 26), row["id"], "#96ecd5", font=font, anchor="lm")
    label = ("PREVIS" if part["kind"] == "video" else "BOARD") + "    " + " ".join(row["method"].split())[:96]
    compact = ImageFont.truetype(file, 15) if file and ink.textlength(label, font) > width-430 else font
    while ink.textlength(label, compact) > width-430:
        label = label[:-2] + "…"
    ink.text((90, 26), label, "#edf1fa", font=compact, anchor="lm")
    total = timeline["frames"]
    for src, edit in zip(range(*part["source"]), range(*part["edit"])):
        strip = matte.copy()
        ink = ImageDraw.Draw(strip)
        ink.text((width-18, 26), f"SRC {src:03}     F {edit:05}     {timecode(edit)}",
                 "#edf1fa", font=font, anchor="rm")
        # On long cuts the first frame can round to zero, an inverted rectangle in Pillow.
        pos = max(1, round((edit+1)*width/total))
        ink.rectangle((0, STRIP-4, pos-1, STRIP-1), fill="#64d5c6")
        for shot in timeline["shots"][1:]:
            x = round(shot["edit"][0]*width/total)
            ink.line((x, STRIP-6, x, STRIP-1), fill="#ffffff", width=2)
        yield strip.tobytes()


def review_sheet(timeline):
    title = "已放置临时声，须复听音量与同步。" if timeline["audio"] else "未放置临时声，本版静音。"
    lines = ["# 动态分镜待审", "", f"共 {timeline['frames']} 帧，24 fps，所有区间含入帧、不含出帧。{title}",
             "画底依次标出镜号、预演类型、制作方法、源帧、整片帧和整片时码。"
             "BOARD 只按最近原画切换，PREVIS 播放预演视频。视频内嵌音轨不参与临时混音。",
             "先看一遍再按镜复核，逐项记录实际帧号与观察。无法判断之处留待试拍。"]
    for row in timeline["shots"]:
        a, b = row["edit"]
        lines.extend(["", f"## {row['id']}　{timecode(a)} – {timecode(b)}", "",
                      f"制作方法为 {row['method']}，整片帧 [{a}, {b})，源帧 {row['use'][0]} 至 {row['use'][1]-1}。",
                      "", row["purpose"], "", row["action"], ""])
        lines.extend(f"- [ ] {q}" for q in QUESTIONS)
    return "\n".join(lines)+"\n"


def render(root, board):
    timeline = plan(root, board)
    out = tv.version(root, "revisions/animatic")
    movie = out / "animatic.mp4"
    w, h = board["canvas"]
    width = min(1280, max(720, w))
    height = max(2, min(1280, round(h*width/w/2)*2))
    cmd = [*FFMPEG, "-f", "rawvideo", "-pixel_format", "rgb24", "-framerate", str(FPS),
           "-video_size", f"{width}x{height+STRIP}", "-i", "-",
           *audio_args(root, timeline["audio"], timeline["frames"]),
           "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "16",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(movie)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for row in timeline["shots"]:
            for part in row["parts"]:
                frames = picture_frames(tv.asset(root, part["file"]), part, width, height)
                for picture, bar in zip(frames, slate(width, timeline, row, part), strict=True):
                    encoder.stdin.write(picture)
                    encoder.stdin.write(bar)
    tv.require(encoder.returncode == 0, "动态分镜合成失败")
    timeline["media"] = tv.probe(movie, [width, height+STRIP], timeline["frames"])
    for name, expected in timeline["sha256"].items():
        tv.require(tv.digest(tv.asset(root, name)) == expected, f"预演输入已变化 {name}")
    tv.WRITE(out / "timeline.json", timeline)
    (out / "review.md").write_text(review_sheet(timeline), encoding="utf-8")
    return dict(video=str(movie), timeline=str(out / "timeline.json"), review=str(out / "review.md"),
                media=timeline["media"], audio_cues=len(timeline["audio"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("--board", default="drafts/board.json", help="任务内的分镜文件")
    args = parser.parse_args()
    root = tv.project(args.task)
    return render(root, tv.READ(tv.asset(root, args.board)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        tv.tasks.emit(main())
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"TV animatic: {error}")
