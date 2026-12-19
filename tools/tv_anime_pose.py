"""Side-view leg blocking. Resolve planted feet before solving knee positions."""
from __future__ import annotations

import argparse
import math
import subprocess
import sys

from PIL import Image, ImageDraw

if __package__:
    from . import tv_anime as tv, tv_anime_layers as layers
else:
    import tv_anime as tv
    import tv_anime_layers as layers


def solve(hip, ankle, bones, direction):
    """Intersect two circles, keeping the chosen bend. Never stretch an unreachable leg."""
    a, b = bones
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    d = math.hypot(dx, dy)
    if d == 0 or not abs(a - b) <= d <= a + b:
        return None, None
    along = (a*a - b*b + d*d) / (2*d)
    normal = math.sqrt(max(0, a*a - along*along)) * (1 if direction == "right" else -1)
    knee = [hip[0] + (along*dx + normal*dy)/d, hip[1] + (along*dy - normal*dx)/d]
    cosine = (d*d - a*a - b*b) / (2*a*b)
    return knee, math.degrees(math.acos(max(-1, min(1, cosine))))


def leg_path(leg, actor, supports, n, problems):
    tv.described(leg, "id knee", actor)
    label = f"{actor}/{leg['id']}"
    tv.require(leg.keys() <= {"id", "knee", "ankle", "sole", "locks", "hip_offset"} and
               leg["knee"] in ("left", "right"), f"{label} 膝弯方向用 left 或 right，请核对字段")
    sole = layers.point(leg.get("sole", [0, 0]), label)
    offset = layers.point(leg.get("hip_offset", [0, 0]), label)
    raw = layers.track(leg["ankle"], n, label)
    keys = {row[0] for row in leg["ankle"]}
    result = [dict(ankle=xy, support=None) for xy in raw]
    end = 0
    for lock in leg.get("locks", []):
        tv.described(lock, "support", label)
        name, interval = lock["support"], lock["range"]
        tv.require(set(lock) == {"support", "range"} and name in supports and
                   isinstance(interval, list) and len(interval) == 2 and
                   all(type(i) is int for i in interval) and end <= interval[0] < interval[1] <= n,
                   f"{label} 支点须已定义，锁定区间从零开始，按序互斥且不越界")
        start, end = interval
        surface = supports[name]
        local_x = raw[start][0] - surface[start][0]
        for f in range(start, end):
            # The horizontal surface may move. Keep the local footprint fixed.
            x, y = surface[f]
            ankle = [x + local_x, y - sole[1]]
            delta = math.dist(raw[f], ankle)
            result[f] = dict(ankle=ankle, support=name, correction_px=delta)
            if (f == start or f in keys) and delta > 1e-6:
                problems.append(dict(kind="lock_mismatch", actor=actor, leg=leg["id"], frame=f,
                                     support=name, input=raw[f], locked=ankle, delta_px=delta))
    # A released foot starts from its last planted position on the moving surface.
    # Otherwise interpolation from a pre-contact key would snap it back in world space.
    anchors = [[f, *state["ankle"]] for f, state in enumerate(result)
               if f in keys or state["support"] is not None]
    for state, xy in zip(result, layers.track(anchors, n, label)):
        state["ankle"] = xy
        state["sole"] = [a + b for a, b in zip(state["ankle"], sole)]
    return offset, result


def actor_path(actor, supports, n, problems):
    tv.described(actor, "id", "角色")
    name = actor["id"]
    tv.require(actor.keys() <= {"id", "bones", "hip", "center", "legs"}, f"{name} 角色字段有误")
    bones = layers.point(actor["bones"], name)
    tv.require(min(bones) > 0, f"{name} 大腿、小腿长度须为正数")
    hips = layers.track(actor["hip"], n, name)
    centers = layers.track(actor["center"], n, name) if "center" in actor else hips
    legs, rows, deepest = {}, [], {}
    tv.require(isinstance(actor["legs"], list) and actor["legs"], f"{name} 请给出腿部轨迹")
    for leg in actor["legs"]:
        offset, path = leg_path(leg, name, supports, n, problems)
        lid = leg["id"]
        tv.require(lid not in legs, f"{name} 腿部编号重复")
        for f, state in enumerate(path):
            hip = [a + b for a, b in zip(hips[f], offset)]
            ankle = state["ankle"]
            knee, bend = solve(hip, ankle, bones, leg["knee"])
            state.update(hip=hip, knee=knee, flexion_deg=bend)
            if knee is None:
                problems.append(dict(kind="unsolved", actor=name, leg=lid, frame=f,
                                     distance=math.dist(hip, ankle), bones=bones))
            elif lid not in deepest or bend > deepest[lid]["flexion_deg"]:
                deepest[lid] = dict(frame=f, flexion_deg=bend)
        legs[lid] = path
    for f, center in enumerate(centers):
        states = {lid: path[f] for lid, path in legs.items()}
        plants = [s["sole"][0] for s in states.values() if s["support"] is not None]
        span = [min(plants), max(plants)] if plants else None
        gap = center[0] - min(span[1], max(span[0], center[0])) if span else None
        rows.append(dict(frame=f, hip=hips[f], center=center, support_span_x=span,
                         center_gap_x=gap, legs=states))
    return dict(bones=bones, center_source="provided" if "center" in actor else "hip_proxy",
                lowest_center=max(range(n), key=lambda i: centers[i][1]),
                highest_center=min(range(n), key=lambda i: centers[i][1]),
                deepest=deepest, timeline=rows)


def analyze(spec, *, fixed=False):
    n, canvas = layers.header(spec, "tv-pose/1")
    tv.require(spec.keys() <= {"schema", "canvas", "frames", "actors", "events", "supports", "camera"},
               "预演表字段有误")
    camera = layers.track(spec.get("camera", [[0, 0, 0]]), n, "camera")
    if fixed:
        camera = [camera[0]] * n
    tv.require(isinstance(spec["events"], list) and spec["events"], "请标记动作时点")
    events = []
    for event in spec["events"]:
        tv.require(isinstance(event, list) and len(event) == 2 and type(event[0]) is int and
                   0 <= event[0] < n and (not events or event[0] >= events[-1][0]) and
                   isinstance(event[1], str) and event[1].strip(), "动作时点按 [帧,事件] 排序且不越界")
        events.append(event)
    tv.require(isinstance(spec.get("supports", {}), dict), "请按支点名称列出轨迹")
    supports = {name: layers.track(keys, n, name) for name, keys in spec.get("supports", {}).items()}
    actors, problems = {}, []
    tv.require(isinstance(spec["actors"], list) and spec["actors"], "请给出角色")
    for actor in spec["actors"]:
        path = actor_path(actor, supports, n, problems)
        tv.require(actor["id"] not in actors, "角色编号重复")
        actors[actor["id"]] = path
    return dict(schema="tv-pose-report/1", frames=n, fps=tv.FPS, canvas=canvas,
                events=events, supports=supports, actors=actors, issues=problems,
                fixed=fixed, camera=camera, spec_signature=tv.signature(spec))


def skeleton(report):
    """Diagnostic view only. Use event indices so the preview needs no system fonts."""
    w, h = report["canvas"]
    for f, (cx, cy) in enumerate(report["camera"]):
        image = Image.new("RGB", (w, h), "#142138")
        draw = ImageDraw.Draw(image)

        def at(point):
            return round(point[0] - cx), round(point[1] - cy)

        def dot(point, color, r=3):
            x, y = at(point)
            draw.ellipse((x-r, y-r, x+r, y+r), fill=color)

        for path in report["supports"].values():
            x, y = at(path[f])
            draw.line((0, y, w, y), fill="#46617b")
            draw.line((x, y-5, x, y+5), fill="#88a1bc", width=2)
        for i, actor in enumerate(report["actors"].values()):
            row = actor["timeline"][f]
            color = ("#42cfd9", "#edae69", "#c8a4f8")[i % 3]
            for leg in row["legs"].values():
                if leg["knee"] is None:
                    for joint in ("hip", "ankle"):
                        dot(leg[joint], "#ff6363", 5)
                    continue
                draw.line([at(leg[k]) for k in ("hip", "knee", "ankle", "sole")], fill=color, width=3)
                dot(leg["knee"], "#ffffff")
                dot(leg["sole"], "#92ee91" if leg["support"] else color)
            dot(row["hip"], color, 5)
            trail = [at(r["center"]) for r in actor["timeline"][max(0, f-11):f+1]]
            if len(trail) > 1:
                draw.line(trail, fill="#ffe696", width=2)
            dot(row["center"], "#ffe696")
        labels = " ".join(f"E{i+1}" for i, event in enumerate(report["events"]) if event[0] == f)
        draw.text((4, 2), f"POSE ONLY  F{f}  {labels}", fill="#ffffff")
        yield image


def run(root, source, *, report=None, preview=None, fixed=False):
    document = layers.new_file(root, report, ".json") if report else None
    movie = layers.new_file(root, preview, ".mp4") if preview else None
    result = analyze(tv.READ(tv.asset(root, source)), fixed=fixed)
    result["source"] = source
    if movie:
        layers.movie(movie, skeleton(result), result["canvas"], result["frames"])
        result["preview"] = dict(file=preview, sha256=tv.digest(movie))
    if document:
        layers.save_new(document, result)
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="侧面定长腿部预演，只定位几何冲突，不判断表演质量")
    parser.add_argument("task")
    parser.add_argument("source", help="任务内 tv-pose/1 预演表")
    parser.add_argument("--report", help="新 JSON 报告，省略则打印完整报告")
    parser.add_argument("--preview", help="新 MP4 骨架对照，仅预演")
    parser.add_argument("--fixed", action="store_true", help="将观察位置固定在第一帧")
    args = parser.parse_args()
    try:
        result = run(tv.project(args.task), args.source, report=args.report, preview=args.preview,
                     fixed=args.fixed)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    tv.tasks.emit(dict(report=args.report, issues=result["issues"]) if args.report else result)
    if result["issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
