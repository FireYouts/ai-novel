"""Read the design of the existing tv-cel/2 board on its 24 fps edit timeline.

The production entry point runs tv.check first for the camera canvas, renderer
inputs and other native board rules. This module never creates a second board,
chooses an engine, changes an exposure or approves a drawing.
"""
from __future__ import annotations

if __package__:
    from .tv_anime import FPS, described, require
else:
    from tv_anime import FPS, described, require


def template_shot() -> dict:
    """Extra fields for a 48-frame shot. Pose numbers are relative to the cut."""
    return dict(
        beat_id="B01",
        assets=["sleeve", "boat"],
        camera="桌沿侧面近景，机位固定，留出袖口前的船尖。",
        poses=[
            dict(frame=0, phase="prepare", pose="小雨的手腕悬在纸船上方，船尖朝画右。"),
            dict(frame=18, phase="contact", pose="右腕落桌，袖缘压住船身，船尖仍可见。",
                 contact="桌面托住船底，近侧袖缘遮住折边，布料堆在桌上，纸船停住。"),
            dict(frame=47, phase="result", pose="手腕停稳，纸船的右尖仍露在袖外。"),
        ],
    )


def _list(value, label):
    require(isinstance(value, list), f"{label} 需要列表")
    return value


def _ids(values, label):
    for key in _list(values, label):
        require(isinstance(key, str) and key and key == key.strip(), f"{label} 含空白或无效编号")
    require(len(set(values)) == len(values), f"{label} 编号重复")
    return list(values)


def _span(value, limit, label):
    require(isinstance(value, list) and len(value) == 2 and
            all(type(n) is int for n in value) and 0 <= value[0] < value[1] <= limit,
            f"{label} 需要非空的整数帧区间，不能超出 [0, {limit})")
    return value


def _beats(script, total):
    require(isinstance(script, dict) and script.get("beats"), "剧本需要非空 beats")
    result, cursor = [], 0
    for i, beat in enumerate(_list(script["beats"], "剧本 beats")):
        described(beat, "id", f"第 {i + 1} 拍")
        frames = beat.get("frames")
        require(type(frames) is int and frames > 0, f"{beat['id']} 帧数须为正整数")
        hold = beat.get("hold", 0)
        require(type(hold) is int and 0 <= hold <= frames, f"{beat['id']} 结尾留白无效")
        lines = _list(beat.get("lines", []), f"{beat['id']} lines")
        for line in lines:
            described(line, "speaker text", f"{beat['id']} 剧本对白")
        result.append(dict(id=beat["id"], start=cursor, end=cursor + frames, hold=hold, lines=lines))
        cursor += frames
    _ids([beat["id"] for beat in result], "剧本节拍")
    require(cursor == total, f"剧本共 {cursor} 帧，镜头板共 {total} 帧，请核实节拍与选段")
    return result


def _poses(shot, offset, duration, start):
    sid = shot["id"]
    poses = []
    previous = -1
    for pose in _list(shot.get("poses", []), f"{sid} poses"):
        described(pose, "pose", f"{sid} 关键姿势")
        frame = pose.get("frame")
        require(type(frame) is int and previous < frame < duration,
                f"{sid} 姿势须按选段相对帧递增，不重复且落在 [0, {duration})")
        if "phase" in pose:
            described(pose, "phase", f"{sid} F{frame}")
        if pose.get("phase") == "contact" or "contact" in pose:
            described(pose, "contact", f"{sid} F{frame} 请说明支点、遮挡和受力反馈")
        poses.append(dict(pose, source_frame=offset + frame, edit_frame=start + frame))
        previous = frame
    return poses


def _speech(rows, label, first, last, shift):
    """Normalize source-local lines and full-film dub cues to edit coordinates."""
    for cue in _list(rows, label):
        described(cue, "speaker text", label)
        a, b = _span(cue.get("frames"), last, f"{label} 台词")
        require(a >= first, f"{label} 台词被入点截断")
        yield dict(speaker=cue["speaker"], text=cue["text"], start=a + shift, end=b + shift,
                   origin=label)


def _match_speech(beats, speech):
    expected = [(beat, line) for beat in beats for line in beat["lines"]]
    require(len(speech) == len(expected),
            f"剧本 {len(expected)} 句，镜头板 {len(speech)} 句，请查漏句或 lines 与 dub 重复")
    for i, ((beat, line), cue) in enumerate(zip(expected, speech), 1):
        label = f"{beat['id']} 全片第 {i} 句与 {cue['origin']}"
        require((cue["speaker"], cue["text"]) == (line["speaker"], line["text"]),
                f"{label} 的说话人、原词或顺序不一致")
        require(beat["start"] <= cue["start"] and cue["end"] <= beat["end"] - beat["hold"],
                f"{label} 的对白超出节拍或挤占结尾留白，核实录音和节拍时长")
        if i > 1:
            require(speech[i - 2]["end"] <= cue["start"], f"{label} 的对白与上一句重叠")
        cue["beat_id"] = beat["id"]
        if "frames" in line:
            cue["planned_frames"] = line["frames"]
        if "reading" in line:
            cue["reading"] = line["reading"]


def check_board(board: dict, script: dict | None = None) -> dict:
    """Return a derived shot list, retaining the board's exact edits and dialogue."""
    require(isinstance(board, dict) and board.get("schema") == "tv-cel/2", "需要 tv-cel/2 镜头板")
    total = board.get("edit_frames")
    require(type(total) is int and total > 0, "edit_frames 须为正整数")
    beats = _beats(script, total) if script is not None else []
    shots, speech, cursor = [], [], 0
    for i, shot in enumerate(_list(board.get("shots"), "shots")):
        described(shot, "id", f"第 {i + 1} 镜")
        sid = shot["id"]
        described(shot, "purpose layout start action end camera", sid)
        frames = shot.get("frames")
        require(type(frames) is int and frames > 0, f"{sid} 源片帧数须为正整数")
        a, b = _span(shot.get("use"), frames, f"{sid} use")
        end = cursor + b - a
        assets = _ids(shot.get("assets"), f"{sid} assets")
        refs = shot.get("beat_id", [])
        ids = _ids([refs] if isinstance(refs, str) else refs, f"{sid} beat_id")
        if beats:
            # Intersect half-open ranges, including split beats and continuous
            # takes that cover the end of one beat and the start of another.
            expected = [beat["id"] for beat in beats if beat["start"] < end and cursor < beat["end"]]
            require(ids == expected, f"{sid} 成片 [{cursor}, {end}) 应对应 beat_id {expected}，实际 {ids}")
        poses = _poses(shot, a, b - a, cursor)
        speech.extend(_speech(shot.get("lines", []), f"{sid} lines", a, b, cursor - a))
        shots.append(dict(id=sid, start=cursor, end=end, assets=assets,
                          beat_id=ids[0] if len(ids) == 1 else ids,
                          purpose=shot["purpose"], layout=shot["layout"], camera=shot["camera"],
                          entry=shot["start"], action=shot["action"], exit=shot["end"], poses=poses))
        cursor = end
    _ids([shot["id"] for shot in shots], "镜头")
    require(cursor == total, f"选段共 {cursor} 帧，edit_frames 为 {total}")
    speech.extend(_speech(board.get("dub", []), "dub", 0, total, 0))
    speech.sort(key=lambda cue: cue["start"])
    if beats:
        _match_speech(beats, speech)
    return dict(fps=FPS, frames=total, shots=shots, speech=speech)
