"""Read-only review of local geometry and temporal continuity reports. Never approve footage."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys


def read(path):
    def bad(value):
        raise ValueError(f"无效数值 {value}")
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=bad)


def ranges(numbers):
    """Inclusive frame ranges for people, separate from the half-open cut list."""
    spans = []
    for n in sorted(set(numbers)):
        if spans and n == spans[-1][1] + 1:
            spans[-1][1] = n
        else:
            spans.append([n, n])
    return [str(a) if a == b else f"{a}-{b}" for a, b in spans]


def geometry(report):
    groups = report["groups"]
    if not groups:
        raise ValueError("没有已检查的组")
    alerts, coverage = [], []
    for g in groups:
        first, stop, tag = g["first"], g["end"], g["group"]
        count = stop - first
        if count < 1 or len(g["cells"]) != count or len(g["transitions"]) != count-1:
            raise ValueError(f"第 {tag} 组帧或接点覆盖不足")
        coverage.append([tag, first, stop])
        failures = {}
        def mark(kind, row, frames):
            if row.get("ok") is True:
                return
            reasons = row.get("reasons") or [row.get("reason") or "详查原报告"]
            for reason in reasons:
                failures.setdefault((kind, str(reason)), set()).update(frames)
        for i, cell in enumerate(g["cells"]):
            if cell["index"] != i:
                raise ValueError("帧编号缺失或乱序")
            mark("cell", cell, [first+i])
        for i, step in enumerate(g["transitions"]):
            if step["cells"] != [i, i+1]:
                raise ValueError("接点缺失或乱序")
            mark("transition", step, [first+i, first+i+1])
        for detail in g.get("details", []):
            if not first <= detail["frame"] < stop:
                raise ValueError("细节帧超出组范围")
            mark("detail", detail, [detail["frame"]])
        if g.get("ok") is not True and not failures:
            mark("group", g, range(first, stop))
        for (kind, reason), frames in failures.items():
            alerts.append(dict(group=tag, kind=kind, reason=reason, frames_inclusive=ranges(frames)))
    if report.get("ok") is not True and not alerts:
        alerts.append(dict(kind="report", reason="总检查未通过，请核对完整报告"))
    return dict(machine_ok=report.get("ok") is True and not alerts,
                groups_id_start_stop=coverage, alerts=alerts, manual_review_required=True)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def continuity(data, route, movie, full=False):
    """Only reuse diagnostics for exactly the same encoded movie."""
    r = data["routes"][route]
    if r["sha256"] != digest(movie):
        raise ValueError("影片与检查报告不匹配，请重新检测")
    active = data["active"]
    handoff = data["handoff"]
    if (len(active) < 2 or not r["regions"] or len(active) != data["profile_pairs"] + 1
            or sorted(set(active)) != active or len(handoff) != 2
            or not 0 <= active[0] < active[-1] <= handoff[0] < handoff[1]):
        raise ValueError("检查范围不完整")
    if "boxes_xyxy" in data and set(r["regions"]) != set(data["boxes_xyxy"]):
        raise ValueError("检查区域有缺失")
    targets = active[1:] + [handoff[-1]]
    result = {}
    for k, v in r["regions"].items():
        if not (len(v["coverage"]) == len(v["aligned_abs"]) == len(active)):
            raise ValueError(f"{k} 光流覆盖或残差记录不完整")
        if not all(math.isfinite(f) and 0 <= f <= 1 for f in v["coverage"]):
            raise ValueError(f"{k} 覆盖率无效")
        series = v["aligned_abs"]
        if (not all(math.isfinite(f) and f >= 0 for f in series)
                or v["max_profile"] != max(series[:-1])
                or v["max_frame"] not in active[1:]
                or series[targets.index(v["max_frame"])] != v["max_profile"]
                or v["handoff"] != series[-1]):
            raise ValueError(f"{k} 接点或峰值与原始数据不符")
        worst = v["coverage"].index(min(v["coverage"]))
        result[k] = [v["mean_profile"], v["max_profile"], v["max_frame"], v["handoff"],
                     v["contrast_p97"], v["coverage"][worst], targets[worst]]
    out = r["outline"]
    if full:
        return dict(data, routes={route: r})
    return dict(route=route, hash_matched=True, profile_pairs=data["profile_pairs"],
                handoff=data["handoff"], region_columns="均值/峰值/峰值帧/接点残差/对比度P97/最低有效覆盖/对应帧",
                regions=result, outline={k:out[k] for k in
                    ("max_abs_profile_error_px", "peak_extra_step_px", "extra_handoff_px")},
                outline_order="鼻尖、耳缘、宽度 (px)", manual_review_required=True,
                note="运动补偿亮度残差仅作定位，遮挡与低覆盖处须复看实帧，不能自动放行。")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path, help="geometry.json 或 continuity.json")
    ap.add_argument("--route")
    ap.add_argument("--movie", type=Path)
    ap.add_argument("--full", action="store_true")
    args = ap.parse_args()
    data = read(args.report)
    if "routes" in data:
        if not (args.route and args.movie):
            ap.error("连续性报告需要 --route 与 --movie")
        result = continuity(data, args.route, args.movie, args.full)
        ok = True
    else:
        summary = geometry(data)
        result = data if args.full else summary
        ok = summary["machine_ok"]
    print(json.dumps(dict(report=str(args.report), result=result), ensure_ascii=False, indent=2 if args.full else None))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
        sys.exit(f"审片资料有缺失或已过期，请复查原报告。{exc}")
