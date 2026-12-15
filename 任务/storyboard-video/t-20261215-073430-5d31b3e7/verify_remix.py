"""Rebuild both remix contact sheets and verify every decoded frame against the edit list."""
import hashlib
import json
import re
from fractions import Fraction
from math import ceil
from unittest.mock import patch

import numpy as np

import verify as base
from verify import BEATS, FFMPEG, FPS, FRAMES, OUT, ROOT, START_MS, frame, run


def read_edl():
    shots = json.loads((OUT / "remix-edl.json").read_text(encoding="utf-8-sig"))["shots"]
    layout = []
    cursor = 0
    for i, shot in enumerate(shots, 1):
        a, b = shot["start"], shot["end"]
        if type(a) is not int or type(b) is not int or a != cursor or not a < b <= FRAMES:
            raise ValueError(f"镜头 {i} 的入出点有误，预期从 {cursor} 帧起，读到 [{a}, {b})")
        layout.append({"镜号": i, "镜名": shot["title"], "入帧": a, "出帧_不含": b, "抽帧": (a + b) // 2})
        cursor = b
    if cursor != FRAMES:
        raise ValueError(f"剪辑表止于 {cursor} 帧，预期 {FRAMES} 帧")
    return layout


def black_runs(log, layout):
    # Inspect every pixel before scaling. Keep sparse starfields separate from true black.
    hits = [(int(i), int(p)) for i, p in re.findall(rb"frame:(\d+) pblack:(\d+)", log)]
    groups = []
    for i, percent in hits:
        if percent != 100:
            continue
        if groups and groups[-1][1] == i:
            groups[-1][1] += 1
        else:
            groups.append([i, i + 1])
    runs = []
    for a, b in groups:
        reason = "待复查"
        if frame(8790) <= a and b <= frame(9370):
            reason = "蓄力暗场"
        elif b == FRAMES and a >= FRAMES - 15:
            reason = "片尾渐隐"
        shots = [s["镜号"] for s in layout if s["入帧"] < b and s["出帧_不含"] > a]
        runs.append({"入帧": a, "出帧_不含": b, "帧数": b - a, "镜号": shots, "分类": reason})
    return {"全画面亮度码值低于24的区间": runs, "另有99%暗像素帧数": sum(p == 99 for _, p in hits)}


def inspect(movie, name, layout):
    cols, w, h = (6, 180, 320) if name == "竖屏" else (4, 288, 162)
    sheet = OUT / f"{name}抽帧.jpg"
    selection = "+".join(f"eq(n,{s['抽帧']})" for s in layout)
    size = "72:128" if name == "竖屏" else "128:72"
    graph = (f"[0:v:0]blackframe=amount=99:threshold=24,split[thumb][inspect];"
             f"[inspect]scale={size}:flags=fast_bilinear,format=gray,showinfo=checksum=0[small];"
             f"[thumb]select='{selection}',scale={w}:{h}:flags=lanczos,format=yuvj420p,"
             f"tile={cols}x{ceil(len(layout) / cols)}:nb_frames={len(layout)}:"
             "margin=8:padding=6:color=0x121216[sheet]")
    proc = run(*FFMPEG, "-y", "-v", "info", "-i", movie, "-filter_complex", graph,
               "-map", "[sheet]", "-fps_mode", "passthrough", "-q:v", "2", "-update", "1",
               sheet, "-map", "[small]", "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1")
    gray = np.frombuffer(proc.stdout, dtype=np.uint8).reshape(-1, 72 * 128)
    pts = np.array(re.findall(rb"\bpts_time:([-+.\deE]+)", proc.stderr), dtype=float)
    if len(pts) != len(gray) or len(gray) <= layout[-1]["抽帧"]:
        raise ValueError(f"{name}解码不完整，图像 {len(gray)} 帧，时间戳 {len(pts)} 个")
    jitter = float(np.max(np.abs(pts - np.arange(len(pts)) / FPS)))
    beats = []
    for ms in BEATS:
        i = frame(ms - START_MS)
        nearest = min(layout, key=lambda s: abs(i - s["入帧"]))
        diff = np.abs(gray[i].astype(float) - gray[i - 1]).mean()
        beats.append({"原曲秒": ms / 1000, "目标帧": i, "最近入镜": nearest["镜号"],
                      "入镜偏差帧": nearest["入帧"] - i, "实测时间秒": float(pts[i]),
                      "帧取整误差毫秒": round(float(pts[i]) * 1000 - (ms - START_MS), 3),
                      "与前帧平均灰阶差": round(float(diff), 3)})
    return {"完整解码帧数": len(gray), "时间戳最大误差毫秒": round(jitter * 1000, 4),
            "抽帧文件": sheet.name, "抽帧列数": cols, "主切点": beats, **black_runs(proc.stderr, layout)}


def check(name, width, height, layout):
    movie = ROOT / f"exports/挽昼-角色混剪-{name}.mp4"
    streams = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json",
                             movie).stdout)["streams"]
    v, a = [next(s for s in streams if s["codec_type"] == k) for k in ("video", "audio")]
    vd, ad = float(v["duration"]), float(a["duration"])
    visual = inspect(movie, name, layout)
    # The original verifier binds its target at module scope. Restore it after each comparison.
    with patch.object(base, "MOVIE", movie):
        sound = base.audio(float(a["start_time"]) - float(v["start_time"]))
    checks = {
        "编码与声道": (v["codec_name"], a["codec_name"], a["channels"]) == ("h264", "aac", 2),
        "画幅与帧率": (v["width"], v["height"], Fraction(v["avg_frame_rate"])) == (width, height, FPS),
        "完整帧序": visual["完整解码帧数"] == FRAMES and visual["时间戳最大误差毫秒"] < 1,
        "五个主切点": all(abs(p["入镜偏差帧"]) <= 1 for p in visual["主切点"]),
        "无意外黑帧": all(r["分类"] != "待复查" for r in visual["全画面亮度码值低于24的区间"]),
        "音画时长": abs(vd - FRAMES / FPS) < 0.001 and abs(ad - vd) < 0.025,
        "配乐吻合": min(sound["左右声道相关系数"]) > 0.95 and sound["重合秒数"] > 30.50,
        "音画同步": abs(sound["成片相对原曲延迟毫秒_含流起点"]) < 1000 / FPS,
    }
    with movie.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {"通过": all(checks.values()), "检查": checks, "文件": movie.name, "sha256": digest,
            "视频": {"编码": v["codec_name"], "宽": v["width"], "高": v["height"],
                   "帧率": v["avg_frame_rate"], "时长秒": vd},
            "音频": {"编码": a["codec_name"], "采样率": int(a["sample_rate"]),
                   "声道": a["channels"], "时长秒": ad}, **visual, **sound}


def main():
    layout = read_edl()
    report = {"通过": True, "原曲起点秒": START_MS / 1000, "镜数": len(layout),
              "抽帧顺序_帧号从零起": layout}
    for name, width, height in (("竖屏", 1080, 1920), ("横屏", 1920, 1080)):
        result = report[name] = check(name, width, height, layout)
        report["通过"] &= result["通过"]
        failed = [k for k, ok in result["检查"].items() if not ok]
        print(name, failed or "通过", "暗场", result["全画面亮度码值低于24的区间"],
              "延迟毫秒", result["成片相对原曲延迟毫秒_含流起点"], flush=True)
    (OUT / "混剪核验.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    return int(not report["通过"])


if __name__ == "__main__":
    raise SystemExit(main())
