#!/usr/bin/env python3
"""本地短片技术验片。检查第一条非封面视频流和第一条音轨，时间单位为秒。"""
import argparse
import json
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

TOLERANCE = 0.25
LIMIT = 20


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def run(*args):
    p = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=900)
    if p.returncode:
        raise ValueError(f"{args[0]} 失败，{p.stderr.strip()[-500:]}")
    return p.stdout, p.stderr


def timing(frames, index):
    """从解码帧的 PTS 和时长计算首尾位置，兼容未写入分轨时长的封装。"""
    base = re.search(rf"^#tb {index}: (\d+/\d+)", frames, re.M)
    if not base:
        raise ValueError(f"无法读取输出流 {index} 的时间基")
    unit = Fraction(base[1])
    first, last = math.inf, -math.inf
    for m in re.finditer(rf"^{index},\s*[^,]+,\s*(-?\d+),\s*(\d+),", frames, re.M):
        pts, duration = map(int, m.groups())
        first, last = min(first, pts), max(last, pts + duration)
    if last <= first:
        raise ValueError(f"输出流 {index} 无可解码的有效帧")
    return float(first * unit), float(last * unit)


def intervals(log, kind, end):
    points = re.findall(rf"\b{kind}_(start|end):\s*([-+\d.eE]+)", log)
    spans, start = [], None
    for event, value in points:
        if event == "start":
            start = float(value)
        elif start is not None:
            spans.append([round(start, 3), round(float(value), 3)])
            start = None
    if start is not None:  # freezedetect 在结尾仍静止时不输出结束事件
        spans.append([round(start, 3), round(end, 3)])
    return {"count": len(spans), "first_intervals_s": spans[:LIMIT]}


def check(report):
    parser = Parser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--expected-seconds", type=float)
    parser.add_argument("--size", metavar="WxH")
    parser.add_argument("--require-audio", action="store_true")
    args = parser.parse_args()
    if args.size is not None and not re.fullmatch(r"[1-9]\d*[xX][1-9]\d*", args.size):
        parser.error("--size 格式应为 1080x1920")
    expected = args.expected_seconds
    if expected is not None and not (0 < expected < math.inf):
        parser.error("--expected-seconds 应为正数")
    if not args.video.is_file():
        parser.error("找不到本地视频文件")
    source = ("-protocol_whitelist", "file", "-i", str(args.video.resolve()))
    info, _ = run("ffprobe", "-v", "error", "-show_entries",
                  "stream=index,codec_type:stream_disposition=attached_pic", "-of", "json", *source)
    streams = json.loads(info).get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    errors, warnings = report["errors"], report["warnings"]
    report.update(has_audio=bool(audio), tolerance_s=TOLERANCE)
    if not video:
        raise ValueError("没有可用的视频流")
    filters = ["-map", f"0:{video['index']}", "-vf", "blackdetect=d=0,freezedetect=d=2"]
    if audio:
        filters += ["-map", f"0:{audio['index']}", "-af",
                    "silencedetect=n=-50dB:d=1,astats=measure_perchannel=none:measure_overall=Peak_level"]
    elif args.require_audio:
        errors.append("缺少必需的音轨")
    # wrapped_avframe 仅输出帧描述，避免将原始像素传入 Python。
    frames, log = run("ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-xerror",
                      "-abort_on", "empty_output_stream", *source, *filters, "-c:v",
                      "wrapped_avframe", "-fps_mode", "passthrough", "-f", "framecrc", "-")
    v0, v1 = timing(frames, 0)
    size = re.search(r"^#dimensions 0: (\d+x\d+)", frames, re.M)
    if not size:
        raise ValueError("无法读取解码尺寸")
    report.update(decoded=True, size=size[1], duration_s=round(v1 - v0, 4))
    if args.size and args.size.lower() != size[1]:
        errors.append(f"画面尺寸与要求的 {args.size} 不符")
    if expected is not None and abs(v1 - v0 - expected) > TOLERANCE:
        errors.append(f"视频时长与要求的 {expected:g} 秒相差超过 {TOLERANCE} 秒")
    log = "\n".join(line for line in log.splitlines() if line.startswith("[Parsed_"))
    review = report["review"] = {k: intervals(log, k, v1) for k in ("black", "freeze")}
    if audio:
        a0, a1 = timing(frames, 1)
        report.update(audio_duration_s=round(a1 - a0, 4), audio_minus_video_start_s=round(a0 - v0, 4),
                      audio_minus_video_end_s=round(a1 - v1, 4))
        if max(abs(a0 - v0), abs(a1 - v1)) > TOLERANCE:
            errors.append(f"音画起点或终点偏差超过 {TOLERANCE} 秒")
        review["silence"] = intervals(log, "silence", a1)
        peaks = re.findall(r"Peak level dB:\s*(\S+)", log)
        if not peaks:
            raise ValueError("无法测量音频峰值")
        peak = max(map(float, peaks))
        if peak == -math.inf:
            report["peak_dbfs"] = "-inf"
            (errors if args.require_audio else warnings).append("音轨全程数字静音")
        elif not math.isfinite(peak):
            raise ValueError("音频峰值无效")
        else:
            report["peak_dbfs"] = round(peak, 3)
            if peak >= -0.1 or peak <= -50:
                warnings.append("峰值接近满幅或过低，请复听")


if __name__ == "__main__":
    result = {"decoded": False, "errors": [], "warnings": [],
              "note": "疑似黑帧、静帧 ≥2 秒、静音 ≥1 秒（−50 dB）各列前 20 段。需人工复核口型、表演和内容同步。"}
    try:
        check(result)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        result["errors"].append(str(exc)[:600])
    result["ok"] = not result["errors"]
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    sys.exit(0 if result["ok"] else 1)
