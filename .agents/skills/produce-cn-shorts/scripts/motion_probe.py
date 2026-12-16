"""Locate visible changes in one short constant-frame-rate shot for manual review."""
import argparse
import json
import math
import subprocess as sp
import sys
from fractions import Fraction
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("shot", type=Path)
    ap.add_argument("--roi", default="0,0,1,1", help="normalized x,y,width,height")
    ap.add_argument("--first", type=int, default=0, help="inclusive, zero-based")
    ap.add_argument("--stop", type=int, help="exclusive")
    a = ap.parse_args()
    x, y, w, h = (float(v) for v in a.roi.split(","))
    if not (x >= 0 and y >= 0 and w > 0 and h > 0 and x+w <= 1.000001 and y+h <= 1.000001):
        ap.error("ROI 应在画面内")
    if a.first < 0 or (a.stop is not None and a.stop < a.first+2):
        ap.error("至少要检查相邻两帧")
    src = str(a.shot.resolve(strict=True))
    raw = sp.check_output(["ffprobe","-v","error","-protocol_whitelist","file","-select_streams","V:0",
                           "-show_entries","stream=avg_frame_rate,width,height","-of","json",src])
    meta = json.loads(raw)["streams"][0]
    fps = float(Fraction(meta["avg_frame_rate"]))
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("帧率未知，请先按时间戳检查")
    if w*meta["width"] < 4 or h*meta["height"] < 4:
        ap.error("ROI 太小")
    area = f"crop=iw*{w}:ih*{h}:iw*{x}:ih*{y}"
    cut = f"trim=start_frame={a.first}" + (f":end_frame={a.stop}" if a.stop is not None else "")
    cmd = ["ffmpeg","-nostdin","-v","error","-xerror","-protocol_whitelist","file","-i",src,
           "-map","0:V:0","-an","-vf",f"{cut},{area},scale=96:64:flags=area,format=gray",
           "-fps_mode","passthrough","-f","rawvideo","-"]
    scores = []
    n = 96*64
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        prev = proc.stdout.read(n)
        while True:
            cur = proc.stdout.read(n)
            if not cur:
                break
            if len(cur) != n or len(prev) != n:
                raise ValueError("解码帧不完整")
            scores.append(sum(abs(p-q) for p,q in zip(prev,cur))/n)
            prev = cur
    if proc.returncode or not scores or (a.stop and len(scores)+1 != a.stop-a.first):
        raise ValueError("解码失败、帧不足或结束帧越界")
    total = sum(scores)
    flags = []
    if not total:
        flags.append("区域亮度没有变化，核对是否刻意停住")
    if total and len(scores) >= 5 and max(scores)/total > .55:
        flags.append("过半变化集中在一对相邻帧，核对硬切、遮挡或跳姿势")
    peaks = []
    for i in sorted(range(len(scores)),key=scores.__getitem__,reverse=True)[:5]:
        f = i + 1 + a.first
        peaks.append(dict(pair=[f-1,f],sec=round(f/fps,4),delta=round(scores[i],3)))
    print(json.dumps(dict(frames=len(scores)+1,roi=[x,y,w,h],peaks=peaks,
                          peak_share=round(max(scores)/total,4) if total else None,review=flags,
                          note="只定位像素变化。按原帧确认动作，不能判定表演合格。秒数按恒定帧率估算。"),
                     ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError,IndexError,KeyError,ValueError,ZeroDivisionError,sp.SubprocessError) as e:
        sys.exit(f"无法定位动作变化 {e}")
