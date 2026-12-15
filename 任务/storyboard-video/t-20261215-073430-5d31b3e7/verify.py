"""Run 'py -3 verify.py' to recheck the delivered film and rebuild its contact sheet."""
import hashlib
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import correlate

ROOT = Path(__file__).resolve().parent
MOVIE = ROOT / "exports/挽昼.mp4"
SOURCE = ROOT / "inputs/FUNK MANDALA.m4a"
OUT = ROOT / "results"
FPS, FRAMES, SR = 60, 1833, 12000
START_MS = 75575
BEATS = [84945, 89630, 94315, 99000, 103395]
CUTS_MS = [0, 2345, 4685, 7035, 8790, 9370, 11715, 12885, 14055, 15225,
           16395, 18740, 21085, 23425, 24010, 24595, 25770, 27820, 30550]
FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-xerror", "-nostats"]


def run(*args):
    process = subprocess.run(args, capture_output=True)
    if process.returncode:
        raise RuntimeError(process.stderr.decode("utf-8", "replace")[-1800:])
    return process


def frame(ms):
    return (ms * FPS + 500) // 1000


def video():
    # One full decode. A small grayscale copy retains every frame and timestamp.
    shots = [frame((a + b) // 2) for a, b in zip(CUTS_MS, CUTS_MS[1:])]
    samples = sorted(shots + [frame(t) for t in (150, 7550, 9620, 16900, 25960, 30000)])
    select = "+".join(f"eq(n,{i})" for i in samples)
    graph = ("[0:v:0]split[thumb][inspect];"
             "[inspect]scale=72:128:flags=fast_bilinear,format=gray,showinfo=checksum=0[small];"
             f"[thumb]select='{select}',scale=252:448:flags=lanczos,format=yuvj420p,"
             "tile=4x6:margin=8:padding=6:color=0x121216[sheet]")
    proc = run(*FFMPEG, "-y", "-v", "info", "-i", MOVIE, "-filter_complex", graph,
               "-map", "[sheet]", "-fps_mode", "passthrough", "-q:v", "2", "-update", "1",
               OUT / "抽帧.jpg", "-map", "[small]", "-fps_mode", "passthrough",
               "-f", "rawvideo", "pipe:1")
    pixels = np.frombuffer(proc.stdout, dtype=np.uint8).reshape(-1, 72 * 128)
    pts = np.array(re.findall(rb"\bpts_time:([-+.\deE]+)", proc.stderr), dtype=float)
    if len(pts) != len(pixels) or len(pts) <= max(samples):
        raise ValueError(f"帧或时间戳缺失，图像 {len(pixels)} 帧，时间戳 {len(pts)} 个")
    jitter = float(np.max(np.abs(pts - np.arange(len(pts)) / FPS)))
    nonblack = int((pixels.max(axis=1) > 10).sum())
    beats = []
    for original in BEATS:
        sec = (original - START_MS) / 1000
        i = frame(original - START_MS)
        delta = np.abs(pixels[i].astype(float) - pixels[i - 1]).mean()
        beats.append({"原曲秒": original / 1000, "片内秒": sec, "目标帧_从零起": i,
                      "帧时间秒": float(pts[i]), "取整误差毫秒": round((float(pts[i]) - sec) * 1000, 3),
                      "与前帧平均灰阶差": round(float(delta), 3)})
    return {"完整解码帧数": len(pixels), "时间戳最大误差毫秒": round(jitter * 1000, 4),
            "非黑帧数_缩略灰阶峰值大于10": nonblack, "卡点": beats,
            "抽帧序号_从零起": samples, "镜头中点帧_从零起": shots}


def stereo(path, offset=0):
    # Trim after decoding so the reference starts at the original sample position.
    pcm = run(*FFMPEG, "-v", "error", "-i", path, "-map", "0:a:0",
              "-af", f"asetpts=N/SR/TB,atrim=start={offset}:duration={FRAMES / FPS},asetpts=N/SR/TB",
              "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1")
    return np.frombuffer(pcm.stdout, dtype="<f4").reshape(-1, 2).astype(float)


def audio(start_delta):
    ref, mix = stereo(SOURCE, START_MS / 1000), stereo(MOVIE)
    cross = correlate(mix.mean(axis=1), ref.mean(axis=1), method="fft")
    lag = int(cross.argmax()) - (len(ref) - 1)
    ref, mix = ref[max(-lag, 0):], mix[max(lag, 0):]
    n = min(len(ref), len(mix))
    similarity = [float(np.corrcoef(ref[:n, k], mix[:n, k])[0, 1]) for k in (0, 1)]
    return {"比对采样率": SR, "重合秒数": round(n / SR, 5),
            "成片相对原曲延迟毫秒_含流起点": round((lag / SR + start_delta) * 1000, 3),
            "左右声道相关系数": [round(s, 6) for s in similarity]}


def main():
    OUT.mkdir(exist_ok=True)
    streams = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json",
                             MOVIE).stdout)["streams"]
    v, a = [next(s for s in streams if s["codec_type"] == k) for k in ("video", "audio")]
    vd, ad = float(v["duration"]), float(a["duration"])
    visual = video()
    sound = audio(float(a["start_time"]) - float(v["start_time"]))
    checks = {
        "编码与声道": (v["codec_name"], a["codec_name"], a["channels"]) == ("h264", "aac", 2),
        "画幅与帧率": (v["width"], v["height"], Fraction(v["avg_frame_rate"])) == (1080, 1920, FPS),
        "完整帧序": visual["完整解码帧数"] == FRAMES and visual["时间戳最大误差毫秒"] < 1,
        "画面有效": visual["非黑帧数_缩略灰阶峰值大于10"] >= FRAMES * 0.90,
        "音画时长": abs(vd - FRAMES / FPS) < 0.001 and abs(ad - vd) < 0.025,
        "配乐吻合": min(sound["左右声道相关系数"]) > 0.95 and sound["重合秒数"] > 30.50,
        "音画同步": abs(sound["成片相对原曲延迟毫秒_含流起点"]) < 1000 / FPS,
    }
    with MOVIE.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    report = {"通过": all(checks.values()), "检查": checks, "sha256": digest,
              "视频": {"编码": v["codec_name"], "宽": v["width"], "高": v["height"],
                     "帧率": v["avg_frame_rate"], "时长秒": vd},
              "音频": {"编码": a["codec_name"], "采样率": int(a["sample_rate"]),
                     "声道": a["channels"], "时长秒": ad},
              "原曲起点秒": START_MS / 1000, **visual, **sound}
    (OUT / "技术检查.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    print("通过" if report["通过"] else "未通过", checks, sound)
    return int(not report["通过"])


if __name__ == "__main__":
    raise SystemExit(main())
