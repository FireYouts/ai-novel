"""Decode the widescreen cut, measure five musical accents and refresh its own proof sheet."""
import hashlib
import json
import re
from fractions import Fraction
from math import ceil
from unittest.mock import patch

import numpy as np

import verify as base
from verify import BEATS, FFMPEG, FPS, FRAMES, OUT, ROOT, START_MS, frame, run
from verify_remix import black_runs

MOVIE = ROOT / "exports/挽昼-原皮-横屏.mp4"
EDL = OUT / "eclipse-edl.json"
SHEET = OUT / "原皮横屏抽帧.jpg"
REPORT = OUT / "原皮横屏核验.json"
COLS = 5


def read_layout():
    layout, cursor = [], 0
    for s in json.loads(EDL.read_text(encoding="utf-8-sig"))["shots"]:
        a, b = s["start"], s["end"]
        if type(a) is not int or type(b) is not int or a != cursor or not a < b <= FRAMES:
            raise ValueError(f"镜头 {s['id']} 应始于 {cursor} 帧，实际为 [{a}, {b})")
        layout.append({"镜号": s["id"], "镜名": s["title"], "入帧": a,
                       "出帧_不含": b, "抽帧": (a + b) // 2})
        cursor = b
    if cursor != FRAMES:
        raise ValueError(f"剪辑表止于 {cursor} 帧，预期 {FRAMES} 帧")
    return layout


def accents(gray, pts, layout):
    records = []
    for ms in BEATS:
        i = frame(ms - START_MS)
        shot = min(layout, key=lambda s: abs(i - s["入帧"]))
        # Seven local frame-to-frame differences, indexed by the later frame.
        window = gray[i - 4:i + 4].astype(np.int16)
        diff = np.abs(np.diff(window, axis=0)).mean(axis=1)
        offset = int(diff.argmax()) - 3
        records.append({
            "原曲秒": ms / 1000, "目标帧": i, "最近入镜": shot["镜号"],
            "入镜偏差帧": shot["入帧"] - i, "实测时间秒": float(pts[i]),
            "帧取整误差毫秒": round(float(pts[i]) * 1000 - (ms - START_MS), 3),
            "与前帧平均灰阶差": round(float(diff[3]), 3),
            "目标帧前后三帧逐帧平均灰阶差": diff.round(3).tolist(),
            "局部最大变化帧": i + offset, "局部峰值偏差帧": offset,
            "目标帧正负一帧有可测变化": bool(diff[2:5].max() >= 1.0),
        })
    return records


def inspect(layout):
    select = "+".join(f"eq(n,{s['抽帧']})" for s in layout)
    graph = (
        "[0:v:0]blackframe=amount=99:threshold=24,split[thumb][inspect];"
        "[inspect]scale=128:72:flags=area,format=gray,showinfo=checksum=0[small];"
        f"[thumb]select='{select}',scale=288:162:flags=lanczos,format=yuvj420p,"
        f"tile={COLS}x{ceil(len(layout) / COLS)}:nb_frames={len(layout)}:"
        "margin=8:padding=6:color=0x121216[sheet]"
    )
    proc = run(*FFMPEG, "-v", "info", "-y", "-i", MOVIE, "-filter_complex", graph,
               "-map", "[sheet]", "-fps_mode", "passthrough", "-q:v", "2", "-update", "1",
               SHEET, "-map", "[small]", "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1")
    gray = np.frombuffer(proc.stdout, dtype=np.uint8).reshape(-1, 72 * 128)
    pts = np.array(re.findall(rb"\bpts_time:([-+.\deE]+)", proc.stderr), dtype=float)
    if len(pts) != len(gray) or len(gray) != FRAMES:
        raise ValueError(f"解码数量有误，图像 {len(gray)} 帧，时间戳 {len(pts)} 个，预期 {FRAMES}")
    jitter = float(np.max(np.abs(pts - np.arange(len(pts)) / FPS)))
    return {"完整解码帧数": len(gray), "时间戳最大误差毫秒": round(jitter * 1000, 4),
            "抽帧文件": SHEET.name, "抽帧列数": COLS, "主切点": accents(gray, pts, layout),
            **black_runs(proc.stderr, layout)}


def main():
    layout = read_layout()
    streams = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json",
                             MOVIE).stdout)["streams"]
    v, a = [next(s for s in streams if s["codec_type"] == k) for k in ("video", "audio")]
    vd, ad = float(v["duration"]), float(a["duration"])
    visual = inspect(layout)
    with patch.object(base, "MOVIE", MOVIE):
        sound = base.audio(float(a["start_time"]) - float(v["start_time"]))
    beats = visual["主切点"]
    checks = {
        "编码与声道": (v["codec_name"], a["codec_name"], a["channels"]) == ("h264", "aac", 2),
        "画幅与帧率": (v["width"], v["height"], Fraction(v["avg_frame_rate"])) == (1920, 1080, FPS),
        "完整帧序": visual["完整解码帧数"] == FRAMES and visual["时间戳最大误差毫秒"] < 1,
        "五个主切点": len(beats) == 5 and all(abs(p["入镜偏差帧"]) <= 1 for p in beats),
        "五处实测画面变化": all(p["目标帧正负一帧有可测变化"] for p in beats),
        "无意外黑帧": all(r["分类"] != "待复查" for r in visual["全画面亮度码值低于24的区间"]),
        "音画时长": abs(vd - FRAMES / FPS) < 0.001 and abs(ad - vd) < 0.025,
        "配乐吻合": min(sound["左右声道相关系数"]) > 0.95 and sound["重合秒数"] > 30.50,
        "音画同步": abs(sound["成片相对原曲延迟毫秒_含流起点"]) < 1000 / FPS,
    }
    with MOVIE.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    report = {
        "通过": all(checks.values()), "检查": checks, "文件": MOVIE.name, "sha256": digest,
        "原曲起点秒": START_MS / 1000, "镜数": len(layout), "抽帧顺序_帧号从零起": layout,
        "视频": {"编码": v["codec_name"], "宽": v["width"], "高": v["height"],
               "帧率": v["avg_frame_rate"], "时长秒": vd},
        "音频": {"编码": a["codec_name"], "采样率": int(a["sample_rate"]),
               "声道": a["channels"], "时长秒": ad},
        **visual, **sound,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("原皮横屏", [k for k, ok in checks.items() if not ok] or "通过",
          "主切点平均灰阶差", [p["与前帧平均灰阶差"] for p in beats],
          "暗场", visual["全画面亮度码值低于24的区间"],
          "延迟毫秒", sound["成片相对原曲延迟毫秒_含流起点"])
    return int(not report["通过"])


if __name__ == "__main__":
    raise SystemExit(main())
