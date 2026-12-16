"""分窗比对解码波形。容器首帧时间、画面接触点和混音听感仍须分开复核。"""
from pathlib import Path
import subprocess

import numpy as np


RATE = 48000
WINDOW = 2 * RATE
MAX_LAG = RATE // 4


def _decode(path, first, count):
    # 先按渲染器的顺序重采样、取段，再重建连续采样时钟。
    af = (f"aresample={RATE},atrim=start_sample={first}:end_sample={first + count},"
          "asetpts=N/SR/TB")
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", path, "-map", "0:a:0",
         "-af", af, "-ac", "1", "-f", "f32le", "pipe:1"], capture_output=True)
    if result.returncode or not result.stdout:
        detail = result.stderr.decode("utf8", "replace")[-400:]
        raise ValueError(f"无法比对音轨 {path} {detail}")
    samples = np.frombuffer(result.stdout, dtype="<f4")
    if not np.isfinite(samples).all():
        raise ValueError(f"音轨含无效采样 {path}")
    return samples


def _estimate(movie, reference):
    """返回可信偏移、相关系数和存疑理由。正数表示成片声音晚于参照。"""
    n = min(len(movie), len(reference))
    if n < RATE // 20:
        return None, None, "片段过短"
    x, y = (a[:n].astype(float) for a in (movie, reference))
    x -= x.mean()
    y -= y.mean()
    # 低至 16 位 PCM 一个量化单位附近，或单声道相消，不尝试定位。
    if min(np.mean(x*x), np.mean(y*y)) <= (1 / 32768)**2:
        return None, None, "静音或单声道信号过弱"

    radius = min(MAX_LAG, n // 2)
    lags = np.arange(-radius, radius + 1)
    size = 1 << (n + radius - 1).bit_length()
    cross = np.fft.rfft(x, size) * np.fft.rfft(y, size).conj()
    dots = np.fft.irfft(cross, size)[lags]

    # 每个偏移都按实际重叠区间的能量归一，避免纯音的零偏移因重叠较长而胜出。
    def energy(signal, shifts):
        accum = np.concatenate(([0.], np.cumsum(signal * signal)))
        return accum[n + np.minimum(shifts, 0)] - accum[np.maximum(shifts, 0)]

    norm = np.sqrt(energy(x, lags) * energy(y, -lags))
    scores = np.divide(dots, norm, out=np.zeros_like(dots), where=norm > 0)
    index = int(scores.argmax())
    lag = int(lags[index])
    peak = min(1., float(scores[index]))
    score = round(peak, 6)
    # 下面仅衡量可定位性。相邻 1 ms 之外也出现近等高峰时不任选一个落点。
    if peak < .5:
        return None, score, "波形相关性不足"
    if np.max(scores[np.abs(lags - lag) > RATE // 1000]) >= peak * .98:
        return None, score, "重复音或相关峰不唯一"
    if abs(lag) == radius:
        return None, score, "相关峰在搜索边界"
    return lag, score, None


def measure(root: Path, movie: Path, plan: dict) -> dict:
    """对照已选混音或原曲入点，覆盖成片全长，报告只用于安排回听。"""
    length = round(plan["frames"] * RATE / plan["fps"])
    first = round(plan["audio_in_s"] * RATE)
    reference = _decode(root / plan["audio"], first, length)
    actual = _decode(movie, 0, length)
    # 均分到约两秒一窗，避免尾响只剩不足数毫秒的孤立窗。
    count = (length + WINDOW - 1) // WINDOW
    windows = []
    for i in range(count):
        start, end = i * length // count, (i + 1) * length // count
        if (end - min(len(reference), len(actual))) * plan["fps"] >= RATE:
            lag, score, reason = None, None, "可用采样不足一整窗"
        else:
            lag, score, reason = _estimate(actual[start:end], reference[start:end])
        windows.append(dict(start_s=round(start/RATE, 7), end_s=round(end/RATE, 7),
                            lag_samples=lag, lag_ms=None if lag is None else round(1000*lag/RATE, 4),
                            correlation=score, reason=reason))
    reliable = [abs(w["lag_ms"]) for w in windows if w["lag_ms"] is not None]
    return dict(sample_rate=RATE, reference=str(plan["audio"]), audio_in_s=plan["audio_in_s"],
                max_lag_ms=1000*MAX_LAG/RATE, windows=windows, reliable_windows=len(reliable),
                max_abs_lag_ms=max(reliable, default=None))
