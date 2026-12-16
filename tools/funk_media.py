"""核查短片的解码结果与时间轴。仅用 FFmpeg、FFprobe 和 Python 标准库。"""
import json
import math
import re
import subprocess
from fractions import Fraction
from pathlib import Path


def _run(*args):
    proc = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace")
    if proc.returncode or (args[0] == "ffprobe" and proc.stderr.strip()):
        raise ValueError(f"{args[0]} 失败（{proc.returncode}） {proc.stderr.strip()[-800:]}")
    return proc


def _timeline(stream, rows, fps, report):
    """按解码后显示顺序检查 PTS，允许封装时间基量化造成的一格误差。"""
    kind = stream["codec_type"]
    video = kind == "video"
    label = "画面" if video else "音频"
    errors = report["errors"]
    data = report[kind] = {"codec": stream["codec_name"], "frames": len(rows)}
    if not rows or any("pts" not in row for row in rows):
        errors.append(f"{label}无可解码帧或缺少 PTS")
        return
    tick = float(Fraction(stream["time_base"]))
    pts = [row["pts"] * tick for row in rows]
    if video:
        rate = stream.get("avg_frame_rate", "0/0")
        actual = float(Fraction(stream["r_frame_rate"] if rate == "0/0" else rate))
        sar = stream.get("sample_aspect_ratio")
        rotation = next((x["rotation"] for x in stream.get("side_data_list", []) if "rotation" in x), 0)
        data.update(width=stream["width"], height=stream["height"], fps=actual,
                    pix_fmt=stream.get("pix_fmt"), sample_aspect_ratio=sar, rotation=rotation)
        if sar not in (None, "N/A", "0:1", "1:1"):
            report["warnings"].append(f"成片像素宽高比 {sar}，播放时可能拉伸，请核对显示比例")
        if rotation % 360:
            report["warnings"].append(f"成片有 {rotation}° 旋转标记，请核对实际播放方向")
        if math.isclose(actual, fps, abs_tol=.001):
            # 例如 29.97 是 30000/1001 的常用近似，逐帧累积时使用实际有理帧率。
            fps = actual
        else:
            errors.append(f"视频帧率 {actual:.6g}，预期 {fps:g}")
        lengths = [1 / fps] * len(rows)
        expected = [i / fps for i in range(len(rows))]
    else:
        sr = int(stream["sample_rate"])
        data.update(sample_rate=sr, channels=stream["channels"])
        lengths = [row["nb_samples"] / sr for row in rows]
        expected, samples = [], 0
        for row in rows:
            expected.append(samples / sr)
            samples += row["nb_samples"]

    deltas = [b - a for a, b in zip(pts, pts[1:])]
    gaps = [abs(d - n) for d, n in zip(deltas, lengths)]
    # 逐帧误差可能一直朝一个方向累积，再反向抵消，首尾和单步检查都看不出来。
    drift = [abs(t - pts[0] - target) for t, target in zip(pts, expected)]
    # 老版 FFprobe 用 pkt_duration，部分容器不给最后一帧的时长。
    last_ticks = rows[-1].get("duration") or rows[-1].get("pkt_duration")
    last = last_ticks * tick if last_ticks else lengths[-1]
    end = pts[-1] + last
    data.update(start_s=round(pts[0], 7), end_s=round(end, 7), max_drift_ms=round(max(drift) * 1000, 4),
                max_step_error_ms=round(max(gaps, default=0) * 1000, 4))
    if any(d <= 0 for d in deltas):
        errors.append(f"{label} PTS 未严格递增")
    if gaps and max(gaps) > tick + 1e-7:
        i = gaps.index(max(gaps))
        errors.append(f"{label}时间不连续，{pts[i]:.4f} 秒后间隔偏差 {max(gaps)*1000:.2f} ms")
    elif max(drift) > tick + 1e-7:
        i = drift.index(max(drift))
        errors.append(f"{label}时间戳累计漂移，{pts[i]:.4f} 秒处偏差 {drift[i]*1000:.2f} ms")
    if video and abs(end - pts[0] - len(rows) / fps) > tick + 1e-6:
        errors.append("画面首尾时长与帧数、帧率不符")


def _measure(log):
    # 使用输出文件的实测值。低于响度门限的短声音仍可能有非零真峰值。
    summary = log.rsplit("Summary:", 1)[-1]
    match = re.search(r"\bI:\s+(\S+) LUFS.*?Peak:\s+(\S+) dB", summary, re.S)
    if not match:
        raise ValueError("读不到 ebur128 综合响度或真峰值，请检查 FFmpeg 滤镜支持")
    loudness, peak = map(float, match.groups())
    if peak != -math.inf and not math.isfinite(peak):
        raise ValueError("音轨真峰值无法测量")
    return loudness if math.isfinite(loudness) else None, None if peak == -math.inf else peak


def _levels(log, report):
    if report["audio"].get("channels") == 2:
        # 两个带名字的滤镜可能以不同次序输出汇总，不能把最后一段当成立体声。
        summaries = dict(re.findall(r"\[(?:Parsed_)?ebur128@(original|mono)(?:_\d+)? [^\]]*\] Summary:(.*?)(?=\n\[|\Z)",
                                    log, re.S))
        if not {"original", "mono"} <= summaries.keys():
            raise ValueError("读不到立体声与单声道响度汇总")
        loudness, peak = _measure(summaries["original"])
        mono_lufs, mono_peak = _measure(summaries["mono"])
        report["audio"].update(mono_lufs=mono_lufs, mono_true_peak_dbtp=mono_peak,
                               mono_silent=mono_peak is None)
        if peak is not None and peak >= -60 and (mono_peak is None or mono_peak < -60):
            report["warnings"].append("左右声道合为单声道后接近静音，请复听相位抵消")
    else:
        loudness, peak = _measure(log)
    silent = peak is None
    report["audio"].update(integrated_lufs=loudness, true_peak_dbtp=peak, silent=silent)
    if silent:
        report["errors"].append("成片音轨全程静音")
        return
    # 仅作回听提示，限值是剪辑经验值，不自动判定平台响度是否合格。
    if peak > -1:
        report["warnings"].append(f"真峰值 {peak:g} dBTP，建议复听转码后的失真并留出余量")
    if peak < -60 or loudness is None or not -22 <= loudness <= -8:
        level = f"{loudness:g} LUFS" if loudness is not None else "低于测量门限"
        report["warnings"].append(f"综合响度 {level}，请复听整体音量和鼓点动态")


def inspect(path: Path, *, width: int, height: int, fps: float, frames: int) -> dict:
    """核验首组视频与音频。首尾偏差为音频时间减画面时间，单位毫秒。"""
    errors, warnings = [], []
    report = {"errors": errors, "warnings": warnings, "decoded": False}
    try:
        path = Path(path).resolve(strict=True)
        if not path.is_file() or min(width, height, frames) <= 0 or not (0 < fps < math.inf):
            raise ValueError("需要成片文件和有效的目标尺寸、帧率及帧数")
        fields = ("stream=index,codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,sample_aspect_ratio,"
                  "r_frame_rate,channels,sample_rate,time_base:stream_disposition=attached_pic:"
                  "stream_side_data=rotation:"
                  "frame=stream_index,pts,duration,pkt_duration,nb_samples,width,height")
        probe = _run("ffprobe", "-v", "error", "-show_entries", fields, "-of", "json", path)
        meta = json.loads(probe.stdout)
        tracks = []
        for kind, name in (("video", "视频"), ("audio", "音频")):
            streams = [s for s in meta["streams"] if s["codec_type"] == kind
                       and not s.get("disposition", {}).get("attached_pic")]
            if not streams:
                errors.append(f"缺少{name}轨")
                continue
            if len(streams) > 1:
                warnings.append(f"存在多条{name}轨，仅核查第一条，请确认默认轨道")
            stream = streams[0]
            tracks.extend(["-map", f"0:{stream['index']}"])
            rows = [r for r in meta.get("frames", []) if r["stream_index"] == stream["index"]]
            _timeline(stream, rows, fps, report)
            if kind == "video":
                if any((r["width"], r["height"]) != (width, height) for r in rows):
                    errors.append(f"解码画面尺寸与目标 {width} × {height} 不符")
                if len(rows) != frames:
                    errors.append(f"解码帧数 {len(rows)}，预期 {frames}")
        if "video" not in report or "audio" not in report:
            return report
        for edge, name in (("start", "起点"), ("end", "终点")):
            key = edge + "_s"
            if key not in report["audio"] or key not in report["video"]:
                continue
            ms = round(1000 * (report["audio"][key] - report["video"][key]), 3)
            report[f"av_{edge}_ms"] = ms
            # 允许编码器尾帧填充。超过一帧先提示，超过 40 ms 且大于一帧才拦截。
            if abs(ms) > 1000 / fps + .001:
                target = errors if abs(ms) > 40 else warnings
                target.append(f"音画{name}偏差 {ms:+g} ms，请核对轨道与编码填充")
        measure = "ebur128=peak=true:framelog=verbose"
        if report["audio"].get("channels") == 2:
            measure = ("ebur128@original=peak=true:framelog=verbose,"
                       "pan=mono|c0=0.5*c0+0.5*c1,ebur128@mono=peak=true:framelog=verbose")
        decoded = _run("ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-xerror",
                       "-err_detect", "explode", "-i", path, *tracks,
                       "-af", measure, "-f", "null", "-")
        report["decoded"] = True
        _levels(decoded.stderr, report)
    except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
        errors.append(f"成片检测失败，{exc}")
    return report
