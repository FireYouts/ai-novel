"""为人工听歌标记原曲时间、能量和起音。只分析第一条音轨，不改变源文件。"""

from pathlib import Path
import subprocess

import numpy as np


RATE = 12000
HOP = 120  # 10 ms
WINDOW_S = 4


def _decode(path: Path) -> np.ndarray:
    if not path.is_file():
        raise ValueError(f"找不到配乐文件 {path}")
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path.resolve()),
        "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "pipe:1",
    ]
    try:
        result = subprocess.run(command, capture_output=True, check=True)
    except FileNotFoundError as exc:
        raise ValueError("音乐分析需要安装 FFmpeg 并加入 PATH") from exc
    except subprocess.CalledProcessError as exc:
        reason = exc.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"配乐解码失败 {path.name}，{reason}") from exc
    signal = np.frombuffer(result.stdout, dtype="<f4")
    if not signal.size or not np.isfinite(signal).all():
        raise ValueError("配乐没有可用的音频采样")
    return signal


def _spectral_flux(signal: np.ndarray) -> np.ndarray:
    """分批计算正向频谱差。对数压缩降低响度差异，避免只截取最响段落。"""
    length = 512
    padded = np.pad(signal, (length // 2, length // 2 - 1))
    frames = np.lib.stride_tricks.sliding_window_view(padded, length)[::HOP]
    window = np.hanning(length).astype("f4")
    flux = np.empty(len(frames))
    previous = np.zeros(length // 2 + 1)
    for i in range(0, len(frames), 1024):
        block = frames[i:i + 1024] * window
        magnitude = np.log1p(np.abs(np.fft.rfft(block)))
        increases = np.diff(magnitude, axis=0, prepend=previous[None, :])
        flux[i:i + len(block)] = np.maximum(increases, 0).sum(axis=1)
        previous = magnitude[-1]
    return flux


def _peaks(flux: np.ndarray) -> np.ndarray:
    # 以邻近半秒的中位数为背景，保留约 120 ms 内最突出的上升沿。
    base = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(flux, 25), 51), axis=1)
    excess = flux - 1.6 * base
    threshold = max(0.02, np.percentile(flux, 98) * 0.35, flux.max() * 0.04)
    candidates = np.flatnonzero(excess >= threshold)
    keep = np.zeros(len(flux), dtype=bool)
    for index in candidates[np.argsort(-excess[candidates])]:
        if not keep[max(0, index - 11):index + 12].any():
            keep[index] = True
    return np.flatnonzero(keep)


def _tempo(flux: np.ndarray, peaks: np.ndarray) -> float | None:
    """在约 60–200 BPM 内检索自相关峰。稀疏或缺乏周期的音频不报拍速。"""
    if len(peaks) < 6 or peaks[-1] - peaks[0] < 250:
        return None
    pulse = np.maximum(flux - np.median(flux), 0)
    pulse -= pulse.mean()
    size = 1 << (2 * len(pulse) - 1).bit_length()
    correlation = np.fft.irfft(abs(np.fft.rfft(pulse, size)) ** 2)[:len(pulse)]
    if correlation[0] <= 0:
        return None
    correlation /= correlation[0]
    best, period = 0, None
    for i in range(30, 101):
        a, b, c = correlation[i - 1:i + 2]
        if b < 0.15 or b <= max(a, c):
            continue
        # 用相邻采样细化峰值位置。再看两拍、四拍与八拍的重复性，
        # 避免放克的切分音间距恰好强于基本节拍时误判。
        lag = i + (a - c) / (2 * (a - 2 * b + c))
        score = b
        for count in (2, 4, 8):
            center = round(lag * count)
            if center + 2 < len(correlation):
                score += 0.5 * correlation[center - 2:center + 3].max()
        if score > best:
            best, period = score, lag
    return round(float(60 * RATE / (HOP * period)), 1) if period else None


def analyze(path: Path) -> dict:
    """分析本地配乐，所有时间均相对完整解码音轨的起点，单位为秒。"""
    path = Path(path)
    signal = _decode(path)
    flux = _spectral_flux(signal)
    peaks = _peaks(flux)
    bpm = _tempo(flux, peaks)
    onsets = peaks * HOP / RATE
    windows = []
    for start in range(0, len(signal), WINDOW_S * RATE):
        samples = signal[start:start + WINDOW_S * RATE]
        power = float(np.mean(samples.astype("f8") ** 2))
        begin, end = start / RATE, (start + len(samples)) / RATE
        low, high = np.searchsorted(onsets, [begin, end])
        strongest = low + np.argsort(-flux[peaks[low:high]])[:3]
        windows.append({
            "start_s": begin, "end_s": round(end, 6),
            "rms_dbfs": round(float(10 * np.log10(power)), 1) if power else None,
            "onsets_s": onsets[np.sort(strongest)].tolist(),
        })
    return {
        "file": path.name, "duration_s": windows[-1]["end_s"], "bpm_hint": bpm,
        "bpm_alternatives": [round(bpm / 2, 1), round(bpm * 2, 1)] if bpm else [],
        "onsets_s": onsets.tolist(), "windows": windows,
    }


def markdown(data: dict) -> str:
    """输出可人工补录段落、动作锚点和尾声的时间表。"""
    bpm = data["bpm_hint"]
    if bpm:
        half, double = data["bpm_alternatives"]
        tempo = f"参考拍速约 {bpm} BPM。请回听比较半速计拍 {half} 与倍速计拍 {double}。"
    else:
        tempo = "未找到足够稳定的脉冲，请听原曲手工数拍。"
    lines = [
        f"# 配乐初筛 · {data['file']}", "",
        f"完整解码时长 {data['duration_s']:.3f} 秒。{tempo}", "",
        f"下表每 {WINDOW_S} 秒一窗，列出 12 kHz 单声道 RMS 和窗内最多三个显著起音。"
        "时间从原曲开头算起。人声、打击乐和合成器都可能产生起音，窗口边界与强起音均需回听。"
        "统计窗只供定位。按完整乐句选段，先标出起势、重音、换气和尾响，再决定哪里让动作跨拍走完、"
        "哪里换画面能加强节奏。给观众看清主体和反应留出时间。", "",
        "| 原曲秒段 | RMS（dBFS） | 起音候选（秒） | 回听标记 |",
        "| --- | ---: | --- | --- |",
    ]
    for row in data["windows"]:
        rms = row["rms_dbfs"] if row["rms_dbfs"] is not None else "静音"
        times = "、".join(f"{t:.2f}" for t in row["onsets_s"]) or "—"
        lines.append(f"| {row['start_s']:.3f}–{row['end_s']:.3f} | {rms} | {times} | |")
    return "\n".join(lines) + "\n"
