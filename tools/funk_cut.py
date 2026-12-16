"""Compile a versioned cut into explicit source frame indices. No generated in-betweens."""
import csv
import math
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(n):
    return type(n) is int


def seconds(n):
    return type(n) in (int, float) and math.isfinite(n) and n >= 0


def source_indices(first, last, length, rate, fps, natural):
    if natural:
        # Preserve exposure time. A 30 fps source in a 60 fps edit repeats each frame twice.
        return [min(last, first + math.floor(i * rate / fps + 1e-8)) for i in range(length)]
    span = max(1, length - 1)
    return [first + (i * (last-first) + span//2)//span for i in range(length)]


def compile_cut(edit, media):
    """Only approved source ranges are eligible. All out points except source.last are exclusive."""
    width, height, fps = edit["width"], edit["height"], edit["fps"]
    require(all(integer(i) and i > 0 for i in (width, height, fps)) and not (width % 4 or height % 4),
            "画布宽高须为正的 4 倍数，帧率须为正整数")
    require(edit["shots"], "尚无镜头。先按原片筛选可用帧段并填写 shots")
    require(edit["style"].strip() and edit["skin"].strip(), "请标明全片画风与造型")
    shots, warnings = [], []
    cursor = 0
    for i, item in enumerate(edit["shots"], 1):
        name = f"第 {i} 镜"
        src = item["src"]
        require(src in media["videos"], f"{name}未入库的素材 {src}")
        info = media["videos"][src]
        use = edit["approved"].get(src)
        require(info["kind"] != "reference" and use, f"{name}的 {src} 只供参考或未确认可用范围")
        require(use["style"] == edit["style"] and use["skin"] in (edit["skin"], "无角色"),
                f"{name}与设定的画风或造型不一致")
        if info["kind"] in ("ai", "composite"):
            require(use.get("evidence", "").strip(), f"{name}需登记补镜依据、用途和验收记录路径")
        first, last = item["first"], item["last"]
        require(integer(first) and integer(last) and 0 <= first <= last < info["frames"],
                f"{name}的首尾源帧超出 {src} 范围")
        require(any(integer(a) and integer(b) and 0 <= a <= first <= last <= b < info["frames"]
                    for a, b in use["ranges"]), f"{name}超出 {src} 已核准的连续区间")
        require(item["title"].strip(), f"{name}缺少可核对的画面内容")
        rate = info["fps"]
        require(seconds(rate) and rate > 0, f"{name}源帧率无效")
        expected = max(1, math.floor((last-first+1)*fps/rate + .5))
        length = item.get("frames", expected)
        require(integer(length) and length > 0, f"{name}帧长无效")
        kind = item.get("kind", "performance")
        require(kind in ("performance", "walk", "speech", "expression", "fx"), f"{name}动作类型未知")
        natural = length == expected
        if not natural:
            require(kind == "fx" and item.get("reason", "").strip(),
                    f"{name} {item['title']} 原速应为 {expected} 帧，填写了 {length} 帧。请调整邻镜或源片范围")
            warnings.append(f"{name} {item['title']} 特效变速 {(last-first+1)*fps/rate/length:.3f}×，需复看")
        rect = item.get("rect", [0, 0, info["width"], info["height"]])
        x, y, w, h = rect
        require(all(map(integer, rect)) and x >= 0 and y >= 0 and w > 0 and h > 0 and
                x+w <= info["width"] and y+h <= info["height"], f"{name}取景范围越界")
        shots.append({**item, "id": i, "start": cursor, "end": cursor + length, "rect": rect,
                      "source_fps": rate, "path": info["path"], "kind": kind, "natural": natural,
                      "indices": source_indices(first, last, length, rate, fps, natural)})
        cursor += length

    # Piecewise mappings allow a manually spliced soundtrack without assuming a constant BPM.
    music = edit["music"]
    require(music and music[0]["frame"] == 0, "音乐须从成片第 0 帧开始映射")
    times = []
    for j, seg in enumerate(music):
        a, t = seg["frame"], seg["song_s"]
        b = music[j+1]["frame"] if j+1 < len(music) else cursor
        require(integer(a) and integer(b) and 0 <= a < b <= cursor and seconds(t),
                f"第 {j+1} 个乐段需填写原曲秒数并按成片帧递增")
        require(t+(b-a-1)/fps < media["song"]["duration_s"], f"第 {j+1} 个乐段越过原曲结尾")
        times.extend(t+k/fps for k in range(b-a))
    require(len(music) == 1 or edit.get("mix"), "多段拼曲须指定从成片零秒开始的完整混音 mix")
    for beat in edit["beats"]:
        n = beat["frame"]
        require(integer(n) and 0 <= n < cursor and seconds(beat["song_s"])
                and beat["song_s"] < media["song"]["duration_s"] and beat["event"].strip(),
                f"重拍标记无效 {beat}")
        delta = (times[n]-beat["song_s"])*fps
        require(abs(delta) <= 1.00001, f"{beat['event']} 指定的原曲时间与映射相差 {delta:+.2f} 帧")
        if "action_frame" in beat:
            action = beat["action_frame"]
            require(integer(action) and 0 <= action < cursor, f"{beat['event']} 的动作帧超出成片范围")
    if not edit["beats"]:
        warnings.append("未标记要对齐的重拍，需人工回听")
    return {"width": width, "height": height, "fps": fps, "frames": cursor,
            "audio": edit.get("mix") or media["song"]["path"],
            "audio_in_s": 0 if edit.get("mix") else music[0]["song_s"],
            "shots": shots, "times": times, "warnings": warnings}


COLUMNS = ["输出帧", "成片秒", "段号", "源片", "源帧", "源片秒", "原曲秒"]


def rows(plan):
    for shot in plan["shots"]:
        for frame, src in enumerate(shot["indices"], shot["start"]):
            yield [frame, f"{frame/plan['fps']:.6f}", shot["id"], Path(shot["path"]).name, src,
                   f"{src/shot['source_fps']:.6f}", f"{plan['times'][frame]:.6f}"]


def write_ledger(path, plan):
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS)
        writer.writerows(rows(plan))


def check_ledger(path, plan):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        require(next(reader, None) == COLUMNS, "逐帧表表头不符")
        for expected in rows(plan):
            require(next(reader, None) == list(map(str, expected)), f"逐帧记录不一致，成片第 {expected[0]} 帧")
        require(next(reader, None) is None, "逐帧表含计划外帧")
