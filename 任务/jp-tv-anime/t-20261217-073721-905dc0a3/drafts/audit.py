"""CPU-only. py -3 -B -X utf8 drafts/audit.py [v002 | path/to/film.mp4] [--out -]

The default report is results/audit.json. Existing reports are never replaced.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT.parent
ORIG = SCENE / "t-20261217-051727-bdc02b02"
E = SCENE / "t-20261217-061733-8012982f/exports/E.mp4"
HASHES = {"A": "559764ce1d40a31e5182659669d5df68071aa306f02139502f651e83f9393a34",
          "E": "5fe9a6fcbba7db6b5318c0a67909cf37bcfb7de5c8cab4905ac0a786de5572dd"}
FF = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-hwaccel", "none", "-threads", "2"]
SHOTS = {"S01": (0, 54), "S02": (54, 177), "S03": (177, 248)}
BOXES = {"S01": {"face": (288, 76, 644, 352), "hair": (664, 168, 832, 352)},
         "S02": {"eyes": (332, 108, 796, 260), "mouth": (492, 332, 708, 464)},
         "S03": {"face": (204, 148, 404, 324), "hair": (140, 200, 232, 352),
                 "scarf": (420, 328, 764, 576)}}
# First frame of each drawing -> cheek center, eyelid center in 1024x576 pixels.
# S01 ends with a short sample of the first unretouched pose, before the blink.
POINTS = {
    0: (366, 270, 365, 191), 4: (366, 270, 362, 193), 11: (366, 270, 358, 196),
    16: (366, 270, 355, 201), 20: (366, 270, 354, 202),
    177: (286, 272, 282, 241), 187: (286, 272, 282, 241), 197: (286, 272, 283, 241),
    200: (296, 272, 293, 242), 203: (300, 272, 298, 245), 207: (334, 278, 332, 252),
    210: (344, 280, 344, 256), 213: (344, 280, 344, 257), 216: (356, 280, 356, 259),
    220: (356, 280, 356, 259), 225: (356, 280, 356, 259), 237: (364, 280, 364, 259),
}
FIXED = {20: (366, 270), 203: (298, 272), 216: (350, 280)}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def exposures():
    turn = read(ORIG / "inputs/turn-v2.json")["exposures"]
    shot = read(SCENE / "t-20261217-043606-a0316586/drafts/board.json")["shots"][2]
    wind = list(range(71))
    for item in shot["correction"]["windows"]:
        start, stop = item["range"]
        wind[start:stop] = [f for f, count in item["cells"] for _ in range(count)]
    if len(turn) != 54 or len(wind) != 71 or shot["use"] != [0, 71]:
        raise ValueError("Original exposure sheet changed")
    holds = [base+i for base, seq in [(0, turn), (177, wind)]
             for i in range(1, len(seq)) if seq[i] == seq[i-1]]
    plan = read(ROOT / "drafts/finish.json")
    spans = [cell["span"] for group in plan["groups"] for cell in group["cells"]]
    spans.insert(4, [20, 22])
    if [a for a, b in spans] != list(POINTS) or [b for a, b in spans] != [4, 11, 16, 20, 22,
            187, 197, 200, 203, 207, 210, 213, 216, 220, 225, 237, 248]:
        raise ValueError("Recheck cheek and eyelid coordinates for the new drawing spans")
    return holds, spans, sorted(plan["holds"]) == holds


def inspect(path, key, k):
    with path.open("rb") as src:
        digest = hashlib.file_digest(src, "sha256").hexdigest()
    if key in HASHES and digest != HASHES[key]:
        raise ValueError(f"Unexpected {key} source")
    fields = ("stream=codec_type,codec_name,width,height,pix_fmt,time_base,start_time,duration,"
              "avg_frame_rate,sample_rate,channels,color_space,color_range,color_transfer,color_primaries:"
              "frame=media_type,best_effort_timestamp")
    probe = json.loads(sp.check_output(["ffprobe", "-v", "error", "-threads", "2", "-show_entries",
                                        fields, "-of", "json", path]))
    streams = {s["codec_type"]: s for s in probe["streams"]}
    v, a = streams["video"], streams["audio"]
    times = [f["best_effort_timestamp"]*Fraction(v["time_base"]) for f in probe["frames"]
             if f["media_type"] == "video"]
    if (len(probe["streams"]) != 2 or times != [Fraction(i, 24) for i in range(248)]
            or Fraction(v["avg_frame_rate"]) != 24
            or any(float(s["start_time"]) or abs(float(s["duration"])-248/24) > .001 for s in (v, a))
            or (a["codec_name"], a["channels"], a["sample_rate"]) != ("aac", 2, "48000")
            or (v["codec_name"], v["width"], v["height"], v["pix_fmt"]) != ("h264", 1024*k, 576*k, "yuv420p")
            or (v["color_space"], v["color_range"], v["color_transfer"], v["color_primaries"])
            != ("bt709", "tv", "iec61966-2-1", "bt709")):
        raise ValueError(f"{key} timing, format or color metadata differs")
    audio = sp.check_output([*FF, "-i", path, "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-"])
    name = path.relative_to(SCENE) if path.is_relative_to(SCENE) else path
    return dict(path=name.as_posix(), sha256=digest, streams=streams,
                decoded_frames=len(times), pts_exact=True, aac_sha256=hashlib.sha256(audio).hexdigest())


def lab(rgb):
    c = np.asarray(rgb) / 255.
    linear = np.where(c <= .04045, c / 12.92, ((c+.055)/1.055)**2.4)
    xyz = linear @ np.array([[.4124564, .2126729, .0193339], [.3575761, .7151522, .1191920],
                             [.1804375, .0721750, .9503041]]) / [ .95047, 1., 1.08883]
    x, y, z = np.where(xyz > (6/29)**3, np.cbrt(xyz), xyz/(3*(6/29)**2)+4/29)
    return np.array([116*y-16, 500*(x-y), 200*(y-z)])


def skin(y, uv, k, cx, cy):
    # Treat each chroma sample and the corresponding four luma pixels as one cell.
    x0, y0 = (cx-4)*k, (cy-4)*k
    x1, y1 = x0+8*k, y0+8*k
    block = y[y0:y1, x0:x1].reshape(4*k, 2, 4*k, 2).mean((1, 3))
    u, v = (uv[:, y0//2:y1//2, x0//2:x1//2].astype(float)-128)/224
    rgb = (block[..., None]-16)/219 + np.stack([1.5748*v, -.187324*u-.468124*v, 1.8556*u], -1)
    rgb = (255*rgb).clip(0, 255).reshape(-1, 3)
    return np.median(rgb, 0), np.ptp(np.percentile(rgb, [10, 90], axis=0), axis=0).max(), np.median(block)


def lid(y, k, x, cy, background, closed):
    p = y[(cy-9)*k:(cy+9)*k, (x-6)*k:(x+6)*k].astype(float)
    edge = np.median(np.max(p[:-2*k]-p[2*k:], axis=0)/2)
    depth = background - np.median(p.min(axis=0))
    # Only a closed lid has an isolated stroke. Interpolate its half-depth crossings.
    widths = []
    if closed:
        for col in p.T:
            peak = col.argmin()
            half = (col[peak]+background)/2
            left, right = np.where(col[:peak] >= half)[0], np.where(col[peak:] >= half)[0]
            if len(left) and len(right) and background-col[peak] > 35:
                a, b = left[-1], peak+right[0]
                lo = a + (col[a]-half)/(col[a]-col[a+1])
                hi = b - (col[b]-half)/(col[b]-col[b-1])
                widths.append((hi-lo)/k)
    return edge, depth, np.median(widths) if len(widths) >= 6*k else np.nan


def rounded(value):
    return np.asarray(value).round(3).tolist()


def difference(before, after):
    delta = lab(after)-lab(before)
    return dict(dRGB=rounded(after-before), dLab=rounded(delta), dE76=rounded(np.linalg.norm(delta)))


def summarize(samples, fixed, spans):
    out = {}
    for sid, indices in (("S01", spans[:5]), ("S03", spans[5:])):
        rows, colors, previous = [], [], None
        for a, b in indices:
            values = np.median([samples[i] for i in range(a, b)], axis=0)
            rgb = values[:3]
            spread, edge, depth, width = values[3:]
            row = dict(span=[a, b], rgb=rounded(rgb), lab=rounded(lab(rgb)), patch_spread=rounded(spread),
                       lid_edge=rounded(edge), lid_depth=rounded(depth),
                       closed_width=rounded(width) if np.isfinite(width) else None)
            if previous is not None:
                row["from_previous"] = dict(**difference(previous[:3], rgb),
                                            d_lid_edge=rounded(edge-previous[4]), d_lid_depth=rounded(depth-previous[5]))
                if np.isfinite(previous[6]+width):
                    row["from_previous"]["d_closed_width"] = rounded(width-previous[6])
            colors.append(rgb)
            rows.append(row)
            previous = values
        center = np.median(colors, axis=0)
        dist = [np.linalg.norm(lab(c)-lab(center)) for c in colors]
        out[sid] = dict(keys=rows, median_rgb=rounded(center), rgb_range=rounded(np.ptp(colors, axis=0)),
                        median_dE76_to_center=rounded(np.median(dist)), max_dE76_to_center=rounded(max(dist)))
    boundaries = {}
    for t in FIXED:
        data = {}
        for name, seq in (("tracked", samples), ("fixed", fixed)):
            series = np.array([seq[i][:3] for i in range(t-3, t+(2 if t==20 else 4))])
            data[name] = dict(first_frame=t-3, rgb=rounded(series), immediate=difference(series[2], series[3]),
                              hold_medians=difference(np.median(series[:3], 0), np.median(series[3:], 0)))
        boundaries[t] = data
    return dict(**out, boundaries=boundaries)


def analyze(path, key, holds, spans):
    k = 1 if key == "A" else 2
    info = inspect(path, key, k)
    points = {i: POINTS[a] for a, b in spans for i in range(a, b)}
    fixed = {i: p for t, p in FIXED.items() for i in range(t-3, t+(2 if t==20 else 4))}
    samples, same_spot = {}, {}
    w, h = 1024*k, 576*k
    small = np.empty((248, 144, 256), np.float32)
    held = {}
    cmd = [*FF, "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "yuv420p",
           "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        for i in range(248):
            raw = np.frombuffer(proc.stdout.read(w*h*3//2), np.uint8)
            y = raw[:w*h].reshape(h, w)
            small[i] = y.reshape(144, 4*k, 256, 4*k).mean((1, 3), dtype=np.float32)
            if i in holds:
                sid = "S01" if i < 54 else "S03"
                x, y0, x1, y1 = [n*k for n in BOXES[sid]["face"]]
                delta = np.abs(y.astype(np.int16)-last)
                held[i] = [delta.mean(), delta[y0:y1, x:x1].mean()]
            if i in points:
                uv = raw[w*h:].reshape(2, h//2, w//2)
                x, cy, ex, ey = points[i]
                rgb, spread, bg = skin(y, uv, k, x, cy)
                samples[i] = [*rgb, spread, *lid(y, k, ex, ey, bg, i >= 207)]
                if i in fixed:
                    same_spot[i] = skin(y, uv, k, *fixed[i])[0]
            last = y
        if proc.stdout.read(1) or proc.wait():
            raise ValueError(f"{key} decode failed")
    changes = np.abs(np.diff(small, axis=0))
    frame = changes.mean((1, 2))
    peaks = (np.argsort(-frame)[:3]+1).tolist()
    motion = {}
    for sid, (a, b) in SHOTS.items():
        motion[sid] = {"frame": frame[a:b-1]}
        for name, rect in BOXES[sid].items():
            x, y0, x1, y1 = [v//4 for v in rect]
            motion[sid][name] = changes[a:b-1, y0:y1, x:x1].mean((1, 2))
    info.update(top_changes=peaks, cuts_ok=sorted(peaks[:2]) == [54, 177],
                held_frame_face_mad={i: rounded(v) for i, v in held.items()},
                held_peak=rounded(np.max(list(held.values()), axis=0)),
                detail=summarize(samples, same_spot, spans))
    return info, motion


def compare(series, ref, start):
    def corr(x, y):
        return round(float(np.corrcoef(x, y)[0, 1]), 6) if x.std() and y.std() else None
    search = {n: corr(series[3+n:len(series)-3+n], ref[3:-3]) for n in range(-3, 4)}
    valid = {k: v for k, v in search.items() if v is not None}
    return dict(r=corr(series, ref), lag=max(valid, key=valid.get) if valid else None,
                possible_stops=(start+1+np.flatnonzero((ref > 1) & (series < .1))).tolist())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", nargs="?", default="v002")
    parser.add_argument("--out", default=str(ROOT / "results/audit.json"))
    args = parser.parse_args()
    if args.out != "-" and Path(args.out).exists():
        raise FileExistsError(args.out)
    new = (ROOT/"exports"/args.version/"film.mp4" if re.fullmatch(r"v\d+", args.version)
           else Path(args.version).resolve())
    holds, spans, plan_ok = exposures()
    versions, series = {}, {}
    for name, path in {"A": ORIG/"exports/v001/film.mp4", "E": E, "new": new}.items():
        versions[name], series[name] = analyze(path, name, holds, spans)
    motion = {sid: {name: {f"{k}_vs_{ref}": compare(series[k][sid][name], series[ref][sid][name], ab[0])
                            for k, ref in [("E", "A"), ("new", "A"), ("new", "E")]}
                    for name in series["new"][sid]} for sid, ab in SHOTS.items()}
    audio_ok = len({v["aac_sha256"] for v in versions.values()}) == 1
    method = {
        "coordinates": "从零起，右端不含。坐标按 1024×576，高清版等比乘 2。POINTS 按每格首帧给脸颊中心和近眼上睑中心，S01 仅取 0–21 帧，S03 覆盖全镜。",
        "motion": "检查 248 个 24 fps 精确时间戳、规格与时长。音频比较 ADTS 封装的 AAC SHA256。Y 面积平均至 256×144，帧差绝对均值按后一帧定位。镜内序列做皮尔逊相关，±3 帧找最佳时差，正值为较晚。参考变化大于 1 而当前小于 0.1 时列为可能停住。",
        "holds": "从原 S01 转面表及 S03 摄影表重建同源帧对，记录后一帧。每对列原分辨率全画面和脸区 Y 码值平均绝对差，允许编码波动。S02 无同源表。",
        "skin": "近眼下方避开嘴、头发和主腮红的 8×8 小区，每个 2×2 Y 均值配对应 UV，按 BT.709 限幅转 sRGB。先取逐帧通道中位数，后在格内取中位数，再按每格等权汇总。patch_spread 为各通道 P90−P10 最大值的帧间中位数。局部颜色也会受微红、光影和压缩影响。",
        "boundaries": "跟随脸颊的采样之外，另在交界前 3 帧、后 4 帧（第 20 帧起仅取 2 帧，避开眨眼）固定同一坐标复测。列相邻帧和两段中位数的后减前差，ΔE76 为 sRGB 转 D65 Lab 后的欧氏距离。两个样区用于交叉核对，非整脸平均。",
        "line": "以近眼为中心取 12×18 窗。逐列找最强向下变暗的中心差分（上下各 1 原片像素），报告列中位数 lid_edge。脸颊亮度减各列最暗值的中位数为 lid_depth。仅闭眼段量最暗谷两侧半深度交点间距，深度须超过 35 个 Y 码值，有效列至少占半数。线性内插后按原片像素取中位数。每格再取帧间中位数。睁眼可能包含虹膜。姿态、线色与压缩都会影响读数，不能据此判断画风或表演优劣。",
    }
    ok = audio_ok and plan_ok and all(v["cuts_ok"] for v in versions.values())
    result = dict(timing_audio_plan_ok=ok, same_aac=audio_ok, plan_matches_original_holds=plan_ok,
                  method=method, shots=SHOTS, boxes=BOXES, points=POINTS, fixed=FIXED, holds=holds,
                  versions=versions, motion=motion)
    report = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out == "-":
        print(report)
    else:
        with Path(args.out).open("x", encoding="utf8") as fp:
            fp.write(report+"\n")
        print("timing/audio/plan", ok, "report", args.out)
        for key, version in versions.items():
            jumps = version["detail"]["boundaries"]
            print(key, "held peak", version["held_peak"], "tracked/fixed dE76",
                  {t: [r["immediate"]["dE76"] for r in rows.values()] for t, rows in jumps.items()})
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
