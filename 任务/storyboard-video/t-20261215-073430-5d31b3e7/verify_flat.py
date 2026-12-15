"""Verify the fourth cut or --natural fifth cut against the episode, ledger and music."""
import argparse
import csv
import hashlib
import json
import re
from fractions import Fraction
from unittest.mock import patch

import av
import numpy as np
from PIL import Image

import verify as base
import verify_eclipse as previous
import flat_cut
from flat_cut import SRC
from verify import FPS, FRAMES, ROOT, SOURCE, START_MS, frame, run

ORIGINAL = "23ddbb3d090cca8bb71025e4fd4a82810762b12c956e963f29725e946bc1c78a"
ACTION = (6720, 7242)


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def ledger(layout, EDL, MAP):
    plan = json.loads(EDL.read_text(encoding="utf-8-sig"))
    if (plan["video"], plan["music"], plan["source_fps"], plan["fps"], plan["frames"],
            plan["music_offset_ms"]) != (SRC.relative_to(ROOT).as_posix(),
            SOURCE.relative_to(ROOT).as_posix(), 30, FPS, FRAMES, START_MS):
        raise ValueError("剪辑表中的输入文件或时间基与约定不符")
    with MAP.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != FRAMES:
        raise ValueError(f"逐帧表有 {len(rows)} 行，预期 {FRAMES} 行")
    keys = []
    for j, (q, sample) in enumerate(zip(plan["shots"], layout, strict=True), 1):
        a, b, left, right = q["start"], q["end"], q["first"], q["last"]
        x, y, w, h = q["rect"]
        if (j != q["id"] or not 4965 <= left <= right <= 7242 or
                x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > 1920 or y+h > 1080):
            raise ValueError(f"第 {j} 段源帧或裁切范围无效")
        span = b - a - 1
        for i in range(a, b):
            row = rows[i]
            k = int(row["源帧"])
            # Calculate half-up rounding independently of the renderer.
            expected = left + ((2*(i-a)*(right-left) + span) // (2*span) if span else 0)
            if ((int(row["输出帧"]), int(row["段号"]), row["源片"], k) != (i, j, SRC.name, expected)
                    or abs(float(row["成片秒"]) - i/FPS) > .000001
                    or abs(float(row["原曲秒"]) - i/FPS - START_MS/1000) > .000001
                    or abs(float(row["源片秒"]) - k/30) > .000001):
                raise ValueError(f"输出第 {i} 帧的来源或时间与剪辑表不一致")
            keys.append(k)
        sample.update({"源片抽帧": keys[sample["抽帧"]], "源片裁切": q["rect"]})
    return np.asarray(keys)


def samples(path, rate, layout, source):
    """Only decode the luma planes at the designated frame timestamps."""
    targets = {}
    for q in layout:
        k = q["源片抽帧"] if source else q["抽帧"]
        targets.setdefault(k, []).append(q)
    result = {}
    with av.open(str(path)) as container:
        video = container.streams.video[0]
        video.thread_type, video.thread_count = "AUTO", 5
        container.seek((min(targets)-1)*1_000_000//rate, backward=True)
        for f in container.decode(video):
            k = round(f.time*rate)
            if k not in targets:
                continue
            if abs(f.time*rate-k) > .01 or f.format.name != "yuv420p":
                raise ValueError(f"{path.name} 第 {k} 帧的时间戳或像素格式异常")
            plane = f.planes[0]
            luma = np.frombuffer(plane, np.uint8).reshape(-1, plane.line_size)
            for q in targets.pop(k):
                x, y, w, h = q["源片裁切"] if source else (0, 119, 1920, 842)
                region = Image.fromarray(luma[y:y+h, x:x+w])
                result[q["镜号"]] = np.asarray(region.resize((192, 84), Image.Resampling.BOX), float)
            if not targets:
                break
    if targets:
        raise ValueError(f"{path.name} 缺少 {list(targets)} 帧")
    return result


def compare(layout, MP4):
    source = samples(SRC, 30, layout, True)
    movie = samples(MP4, FPS, layout, False)
    values = []
    for q in layout:
        n = q["镜号"]
        # The end title covers x=48..668. Exclude this area for the last shot only.
        x = 68 if q["抽帧"] >= frame(27820) else 0
        a, b = source[n][:, x:].ravel(), movie[n][:, x:].ravel()
        r = float(np.corrcoef(a, b)[0, 1]) if min(a.std(), b.std()) > 0 else 0.
        q["画面比对起始横坐标"] = x*10
        q["中点灰度相关系数"] = round(r, 6)
        values.append(r)
    return min(values), float(np.mean(values))


def compare_all(keys, layout, MP4, soften):
    """Independently decode both files and check every source correspondence, including holds."""
    markers = []
    for q in layout:
        for i in range(q["入帧"],q["出帧_不含"]):
            markers.append({"镜号": i, "抽帧": i, "源片抽帧": int(keys[i]), "源片裁切": q["源片裁切"]})
    original = samples(SRC, 30, markers, True)
    output = samples(MP4, FPS, markers, False)
    residual = []
    for i in range(FRAMES):
        left = 68 if i >= frame(27820) else 0
        a, b = original[i][:,left:]-16., output[i][:,left:]-16.
        # Account for the final fade and for intentional paper-white compression.
        t = float(np.clip((i/FPS-30.025)/.505,0.,1.))
        gain = 1.-t*t*(3.-2.*t)
        if 6721 <= keys[i] <= 6724:
            gain *= .916
        elif 6857 <= keys[i] <= 6865:
            gain *= .875
        elif 7167 <= keys[i] <= 7176:
            gain *= .779
        expected = a*gain
        if soften:
            k = keys[i]
            # Luma approximations of the cool ink and restrained flash levels.
            if 6721 <= k <= 6723:
                expected *= .856
            elif k == 6724:
                expected = expected*.73 + 219*.646*.27
            elif k == 6725:
                expected *= .876
            elif 7170 <= k <= 7171:
                expected *= .857
            elif 7172 <= k <= 7174:
                expected = expected*.66 + 219*.543*.34
            elif 7175 <= k <= 7176:
                expected *= .835
        residual.append(float(np.abs(expected-b).mean()))
    return {"核对帧数": len(markers), "不同源帧号数": len(set(keys)),
            "平均灰阶绝对误差": round(float(np.mean(residual)),3),
            "最大单帧平均绝对误差": round(max(residual),3), "最大误差帧": int(np.argmax(residual)),
            "方法": "取原片逐帧裁切区、成片中央有效区域，缩至192×84比较亮度。校正片尾渐隐及冲击帧亮度，题字处仅比右侧。"}

def loudness(path):
    proc = run('ffmpeg','-nostats','-hide_banner','-xerror','-i',path,'-vn',
               '-af','ebur128=peak=true:framelog=verbose','-f','null','-')
    integrated = re.findall(rb'\bI:\s+([-\d.]+) LUFS', proc.stderr)
    peak = re.findall(rb'Peak:\s+([-\d.]+) dBFS', proc.stderr)
    return {'综合响度LUFS': float(integrated[-1]), '真峰值dBTP': float(peak[-1])}


def natural_tests(keys, cut, checks):
    import compare_natural as pair
    # Independently specify all passages with real-time performance in the edit.
    windows = [(0,34,5014), (34,68,5045), (68,210,5117), (210,246,5217),
               (246,280,5286), (280,310,5748), (310,350,5819), (350,410,6227),
               (410,428,6316), (428,480,6620), (480,510,6646), (510,776,6695),
               (843,927,6857), (1124,1196,7042), (1406,1494,7167),
               (1547,1617,6371), (1617,1669,6406), (1669,1833,5946)]
    checks["原速段每个源帧连续显示两帧"] = all(
        np.array_equal(keys[a:b], first + np.arange(b-a)//2) for a,b,first in windows)
    levels = loudness(cut.MP4)
    comparison = loudness(pair.OUTPUT)
    info = json.loads(run("ffprobe","-v","error","-count_frames","-show_streams",
                          "-of","json",pair.OUTPUT).stdout)["streams"]
    v, a = [next(x for x in info if x["codec_type"] == k) for k in ("video","audio")]
    frames = pair.CUT+pair.END-pair.IN
    checks["两片真峰值留有余量"] = max(levels["真峰值dBTP"],comparison["真峰值dBTP"]) <= -1
    checks["对比片画幅与帧数"] = (int(v["nb_read_frames"]) == frames and
          (v['width'],v['height'],Fraction(v['avg_frame_rate'])) == (1920,480,FPS)
          and max(abs(float(x['duration'])-frames/FPS) for x in (a,v)) < .001)
    return {"原速核验": {"区间_输出入帧_出帧不含_源首帧": windows,
                        "原速输出帧数": sum(b-a for a,b,_ in windows)},
            "成片响度": levels, "对比片": {"文件": pair.OUTPUT.name,
                "sha256": digest(pair.OUTPUT), "帧数": int(v["nb_read_frames"]), **comparison}}


def main(cut=flat_cut):
    MP4, EDL, MAP, SHEET, CHECK = cut.MP4, cut.EDL, cut.MAP, cut.SHEET, cut.CHECK
    natural = cut is not flat_cut
    streams = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json",
                             MP4).stdout)["streams"]
    v, a = [next(s for s in streams if s["codec_type"] == k) for k in ("video", "audio")]
    vd, ad = float(v["duration"]), float(a["duration"])
    with patch.multiple(previous, MOVIE=MP4, EDL=EDL, SHEET=SHEET, COLS=5):
        layout = previous.read_layout()
        keys = ledger(layout, EDL, MAP)
        visual = previous.inspect(layout)
    with patch.object(base, "MOVIE", MP4):
        sound = base.audio(float(a["start_time"]) - float(v["start_time"]))
    selected = np.flatnonzero((keys >= ACTION[0]) & (keys <= ACTION[1]))
    first, last = int(selected[0]), int(selected[-1])
    action = keys[first:last+1]
    monotone = (first == (560 if natural else frame(9370)-1) and keys[frame(9370)] == 6721
                and last+1 == (1547 if natural else frame(25770)) and
                np.array_equal(np.unique(action), np.arange(ACTION[0], ACTION[1]+1)) and
                bool(np.all(np.diff(action) >= 0)))
    low, mean = compare(layout, MP4)
    every = compare_all(keys, layout, MP4, getattr(cut, 'SOFTEN', False))
    beats = visual["主切点"]
    sha = digest(SRC)
    checks = {
        "编码与声道": (v["codec_name"], a["codec_name"], a["channels"]) == ("h264", "aac", 2),
        "画幅与帧率": (v["width"], v["height"], Fraction(v["avg_frame_rate"])) == (1920, 1080, FPS),
        "完整帧序": visual["完整解码帧数"] == FRAMES and visual["时间戳最大误差毫秒"] < 1,
        "五个主切点": len(beats) == 5 and all(abs(p["入镜偏差帧"]) <= 1 for p in beats),
        "五处实测画面变化": all(p["目标帧正负一帧有可测变化"] for p in beats),
        "无意外黑帧": all(r["分类"] != "待复查" for r in visual["全画面亮度码值低于24的区间"]),
        "音画时长": abs(vd - FRAMES / FPS) < .001 and abs(ad - vd) < .025,
        "配乐吻合": min(sound["左右声道相关系数"]) > .95 and sound["重合秒数"] > 30.50,
        "音画同步": abs(sound["成片相对原曲延迟毫秒_含流起点"]) < 1000/FPS,
        "源片哈希与上传原件一致": sha == ORIGINAL,
        "逐帧来源与剪辑表吻合": len(keys) == FRAMES and 4965 <= int(keys.min()) <= int(keys.max()) <= 7242,
        "动作段原帧完整有序": bool(monotone),
        "每帧画面与来源相符": every["核对帧数"] == FRAMES and every["最大单帧平均绝对误差"] < 12,
        "各段中点灰度相关系数达0.85": low >= .85,
    }
    extra = natural_tests(keys, cut, checks) if natural else {}
    report = {
        "通过": all(checks.values()), "检查": checks, "文件": MP4.name, "sha256": digest(MP4),
        "原曲起点秒": START_MS/1000, "镜数": len(layout), "抽帧顺序_帧号从零起": layout,
        "视频": {"编码": v["codec_name"], "宽": v["width"], "高": v["height"],
               "帧率": v["avg_frame_rate"], "时长秒": vd},
        "音频": {"编码": a["codec_name"], "采样率": int(a["sample_rate"]),
               "声道": a["channels"], "时长秒": ad},
        "源片": SRC.name, "源片sha256": sha, "来源表核对帧数": len(keys), "逐帧画面比对": every,
        "源帧最小最大值": [int(keys.min()), int(keys.max())],
        "动作段": {"输出入帧": first, "输出出帧_不含": last+1, "源帧首尾_含": ACTION,
                 "使用的不同源帧号数量": len(np.unique(action))},
        "中点抽检": {"样本数": len(layout), "最低灰度相关系数": round(low, 6),
                   "平均灰度相关系数": round(mean, 6),
                   "方法": "逐段比对裁切后的源帧和成片有效画面。排除片尾左侧题字。"},
        **visual, **sound, **extra,
    }
    CHECK.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("全程二维", [k for k, ok in checks.items() if not ok] or "通过",
          report["动作段"], report["中点抽检"], "延迟毫秒", sound["成片相对原曲延迟毫秒_含流起点"])
    return int(not report["通过"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--natural", action="store_true")
    if parser.parse_args().natural:
        import natural_cut
        raise SystemExit(main(natural_cut))
    raise SystemExit(main())
