"""Check the 39.92 s cut independently of its renderer. Run with py -3 verify_afterglow.py."""
import csv
import json
from fractions import Fraction
from unittest.mock import patch

import numpy as np

import verify as audio
import verify_eclipse as inspect
import verify_remix as black
from flat_cut import SRC
from verify import FPS, OUT, ROOT, SOURCE, run
from verify_flat import ORIGINAL, digest, loudness, samples

MOVIE = ROOT / "exports/挽昼-余晖-横屏.mp4"
SKY = ROOT / "inputs/afterglow/余晖天空.png"
EDL = OUT / "余晖剪辑表.json"
MAP = OUT / "余晖逐帧来源.csv"
SHEET = OUT / "余晖抽帧.jpg"
REPORT = OUT / "余晖核验.json"
FRAMES, SHIFT = 2395, 562
START_MS = Fraction(198625, 3)
OFFSET = float(START_MS/1000)
INSERT = (772, 878)
HITS = [1124, 1405, 1686, 1968, 2231]


def ledger(layout):
    plan = json.loads(EDL.read_text(encoding="utf-8-sig"))
    if (plan["video"] != SRC.relative_to(ROOT).as_posix() or
            plan["music"] != SOURCE.relative_to(ROOT).as_posix() or
            (plan["frames"], plan["fps"], plan["source_fps"]) != (FRAMES, FPS, 30) or
            abs(plan["music_offset_seconds"]-OFFSET) > 1e-6):
        raise ValueError("剪辑表输入或时间基不符")
    with MAP.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != FRAMES:
        raise ValueError(f"逐帧表有 {len(rows)} 行，预期 {FRAMES} 行")
    keys = np.full(FRAMES, -1, dtype=int)
    original, output, sheet = [], [], []
    natural_count = 0
    for j, (q, sample) in enumerate(zip(plan["shots"], layout, strict=True), 1):
        a, b = q["start"], q["end"]
        sky = q["type"] == "sky"
        if q["id"] != j or q["type"] not in ("sky", "source") or sky != ((a,b) == INSERT):
            raise ValueError(f"第 {j} 段镜号或类型不符")
        if sky:
            left, right, name, rate = 0, b-a-1, SKY.name, FPS
            if (q["first"], q["last"], q["background"]) != (left, right, SKY.relative_to(ROOT).as_posix()):
                raise ValueError("天空补镜底图或动画帧号错误")
            sheet.extend([dict(sample, 抽帧=a), sample, dict(sample, 抽帧=b-1)])
        else:
            left, right, name, rate = q["first"], q["last"], SRC.name, 30
            x, y, w, h = q["rect"]
            if not (4965 <= left <= right <= 7242 and 0 <= x < x+w <= 1920
                    and 0 <= y < y+h <= 1080):
                raise ValueError(f"第 {j} 段源帧或裁切范围无效")
            if (a < 1124 or a >= 2109) and not q["natural"]:
                raise ValueError(f"第 {j} 段人物表演应保持原速")
            if abs(q["speed"] - (right-left+1)*2/(b-a)) > 1e-5:
                raise ValueError(f"第 {j} 段记录速度与取帧不符")
            if q["natural"]:
                if b-a != 2*(right-left+1):
                    raise ValueError(f"第 {j} 段原速长度错误")
                natural_count += b-a
            sheet.append(sample)
        span = b-a-1
        for i in range(a, b):
            r = rows[i]
            # Round source positions independently, with half ties rounded upward.
            k = left + ((2*(i-a)*(right-left)+span)//(2*span) if span else 0)
            if ((int(r["输出帧"]), int(r["段号"]), r["源片"], int(r["源帧"])) != (i,j,name,k)
                    or abs(float(r["成片秒"])-i/FPS) > 1e-6
                    or abs(float(r["原曲秒"])-i/FPS-OFFSET) > 1e-6
                    or abs(float(r["源片秒"])-k/rate) > 1e-6):
                raise ValueError(f"第 {i} 帧的时间或来源不符")
            marker = {"镜号": i, "抽帧": i}
            if not sky:
                if q["natural"] and k != left+(i-a)//2:
                    raise ValueError(f"第 {i} 帧原速节奏不符")
                keys[i] = k
                marker.update({"源片抽帧": k, "源片裁切": q["rect"]})
                original.append(marker)
            output.append(marker)
        sample.update({"来源": name, "来源帧": int(rows[sample["抽帧"]]["源帧"])})
    if not np.array_equal(np.flatnonzero(keys < 0), np.arange(*INSERT)):
        raise ValueError("天空补镜区间不符")
    return keys, original, output, sheet, natural_count


def check_keep(keys, original):
    """Compare kept ranges with the fifth cut, including its retiming and crop."""
    old = json.loads((OUT/"自然动作剪辑表.json").read_text(encoding="utf-8-sig"))
    rects = {m["抽帧"]: m["源片裁切"] for m in original}
    matched = 0
    for q in old["shots"]:
        a, b = q["start"], q["end"]
        span = b-a-1
        for j in range(a,b):
            if 246 <= j < 350:
                continue
            i = j if j < 246 else j+SHIFT
            k = q["first"] + ((j-a)*(q["last"]-q["first"])+span//2)//span
            if keys[i] != k or rects[i] != q["rect"]:
                return False
            matched += 1
    return matched == 246 + FRAMES - 912


def expected_luma(source, i, k):
    # Luma approximation of the retained fifth-cut flash treatment and title fade.
    t = min(1., max(0., ((i-SHIFT)/FPS-30.025)/.505))
    gain = 1.-t*t*(3.-2.*t)
    if 6721 <= k <= 6724:
        gain *= .916
    elif 6857 <= k <= 6865:
        gain *= .875
    elif 7167 <= k <= 7176:
        gain *= .779
    y = (source-16.)*gain
    if 6721 <= k <= 6723:
        y *= .856
    elif k == 6724:
        y = y*.73 + 219*.646*.27
    elif k == 6725:
        y *= .876
    elif 7170 <= k <= 7171:
        y *= .857
    elif 7172 <= k <= 7174:
        y = y*.66 + 219*.543*.34
    elif 7175 <= k <= 7176:
        y *= .835
    return y


def compare(layout, original, output):
    ref = samples(SRC, 30, original, True)
    movie = samples(MOVIE, FPS, output, False)
    residual = {}
    for marker in original:
        i = marker["抽帧"]
        x = 68 if i >= HITS[-1] else 0
        y = expected_luma(ref[i][:,x:], i, marker["源片抽帧"])
        residual[i] = float(np.abs(y-(movie[i][:,x:]-16.)).mean())
    corr = []
    for q in layout:
        i = q["抽帧"]
        if i in ref:
            x = 68 if i >= HITS[-1] else 0
            a, b = ref[i][:,x:].ravel(), movie[i][:,x:].ravel()
            c = float(np.corrcoef(a,b)[0,1]) if min(a.std(), b.std()) > 0 else 0.
            corr.append(c)
            q["中点灰度相关系数"] = round(c,6)
    worst = max(residual, key=residual.get)
    stats = {"核对帧数": len(ref), "平均灰阶绝对误差": round(float(np.mean(list(residual.values()))),3),
             "最大单帧平均绝对误差": round(residual[worst],3), "最大误差帧": worst,
             "原片段中点最低灰度相关系数": round(min(corr),6),
             "方法": "比对原片裁切区和成片有效区的192×84亮度，校正冲击帧和末尾渐隐，题字段仅比右侧。"}
    a,b = INSERT
    indices = [a,(a+b)//2,b-1]
    deltas = [np.abs(movie[m]-movie[n]) for m,n in zip(indices,indices[1:])]
    sky = {"底图": SKY.name, "sha256": digest(SKY), "帧数": b-a, "首中尾帧号": indices,
           "平均灰阶差": [round(float(d.mean()),4) for d in deltas],
           "灰阶差超过4的采样点数": [int((d>4).sum()) for d in deltas],
           "最低帧均亮度": round(min(float(movie[i].mean()) for i in range(a,b)),2)}
    return stats, sky


def main():
    streams = json.loads(run("ffprobe","-v","error","-show_streams","-of","json",MOVIE).stdout)["streams"]
    v,a = [next(s for s in streams if s["codec_type"] == t) for t in ("video","audio")]
    vd,ad = float(v["duration"]),float(a["duration"])
    with patch.multiple(inspect, MOVIE=MOVIE, EDL=EDL, SHEET=SHEET, FRAMES=FRAMES,
                        START_MS=START_MS, COLS=5), patch.object(black, "FRAMES", FRAMES):
        layout = inspect.read_layout()
        keys, original, output, sheet, count = ledger(layout)
        visual = inspect.inspect(sheet)
    with patch.multiple(audio, MOVIE=MOVIE, FRAMES=FRAMES, START_MS=float(START_MS)):
        sound = audio.audio(float(a["start_time"])-float(v["start_time"]))
    levels = loudness(MOVIE)
    stats, sky = compare(layout, original, output)
    beats = visual["主切点"]
    action = keys[1122:2109]
    sha = digest(SRC)
    checks = {
        "编码与声道": (v["codec_name"], a["codec_name"], a["channels"]) == ("h264","aac",2),
        "画幅与帧率": (v["width"], v["height"], Fraction(v["avg_frame_rate"])) == (1920,1080,FPS),
        "完整帧序": visual["完整解码帧数"] == FRAMES and visual["时间戳最大误差毫秒"] < 1,
        "五个主切点": [p["目标帧"] for p in beats] == HITS and all(p["入镜偏差帧"] == 0 for p in beats),
        "五处实测画面变化": all(p["目标帧正负一帧有可测变化"] and abs(p["局部峰值偏差帧"]) <= 1 for p in beats),
        "无意外黑帧": all(r["分类"] == "片尾渐隐" for r in visual["全画面亮度码值低于24的区间"]),
        "音画时长": abs(vd-FRAMES/FPS)<.001 and abs(ad-vd)<.025,
        "配乐吻合": min(sound["左右声道相关系数"])>.95 and sound["重合秒数"] > vd-.05,
        "音画同步": abs(sound["成片相对原曲延迟毫秒_含流起点"]) < 1000/FPS,
        "真峰值余量": levels["真峰值dBTP"] <= -1,
        "源片哈希与上传原件一致": sha == ORIGINAL,
        "逐帧来源与剪辑表吻合": len(output) == FRAMES == stats["核对帧数"] + sky["帧数"],
        "保留段与第五版取帧和裁切一致": check_keep(keys, original),
        "原速段每个源帧连续显示两帧": count == 1796 and np.array_equal(keys[2109:2179],6371+np.arange(70)//2),
        "动作段原帧完整有序": bool(keys[1124] == 6721 and np.all(np.diff(action)>=0)
                              and np.array_equal(np.unique(action),np.arange(6720,7243))),
        "原片段逐帧相符": stats["最大单帧平均绝对误差"] < 12 and stats["原片段中点最低灰度相关系数"] >= .85,
        "天空首中尾变化且无黑帧": min(sky["灰阶差超过4的采样点数"])>0 and sky["最低帧均亮度"]>24,
    }
    report = {"通过": all(checks.values()), "检查": checks, "文件": MOVIE.name,
              "sha256": digest(MOVIE), "源片": SRC.name, "源片sha256": sha,
              "视频": {"编码": v["codec_name"], "宽": v["width"], "高": v["height"],
                       "帧率": v["avg_frame_rate"], "时长秒": vd},
              "音频": {"编码": a["codec_name"], "采样率": int(a["sample_rate"]),
                       "声道": a["channels"], "时长秒": ad, **levels},
              "原曲起点秒": OFFSET, "镜数": len(layout), "分段抽帧": layout,
              "抽帧顺序_帧号从零起": [q["抽帧"] for q in sheet], "来源表核对帧数": len(output),
              "原速输出帧数": count, "动作段原帧数": len(np.unique(action)),
              "原片逐帧画面比对": stats, "天空补镜": sky, **visual, **sound}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    print("余晖", [k for k,ok in checks.items() if not ok] or "通过", levels, stats, sky, sound)
    return int(not report["通过"])


if __name__ == "__main__":
    raise SystemExit(main())
