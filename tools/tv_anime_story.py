"""Animation story, screen action and time budgets. All ranges are half-open at 24 fps."""
from __future__ import annotations

from copy import deepcopy

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def templates() -> dict:
    """Small, editable original scene. Keep all dialogue optional."""
    story = dict(
        mode="novel",
        text=("外婆的布鞋走到我背后就没声了。我赶紧拿袖子盖住纸船。糟糕，靠她那头还翘着个红尖。\n\n"
              "桌上沙的一响。我等着那只手来抽我的船，等了半天，袖边倒添了一艘蓝的。\n\n"
              "我把胳膊抬起来。两只船刚好挨在一起。一抬头，外婆也在抿着嘴笑。"),
        emotion="从担心挨说到发现有人陪她玩。",
        characters=[dict(name="小雨", want="再玩一会儿", limit="以为外婆会收走纸船"),
                    dict(name="外婆", want="陪小雨玩", limit="不想揭穿她")],
        keep=["小雨的红船始终在桌面上。", "外婆用蓝船作答，等小雨自己掀袖。"],
    )
    script = dict(beats=[
        dict(id="B01", frames=48, cause="身后传来脚步", actor="小雨",
             action="小雨把船压在袖下", result="船尖还露着", sound="脚步停在身后", lines=[]),
        dict(id="B02", frames=60, cause="外婆看见露出的红船尖", actor="外婆",
             action="从右侧推来一艘蓝船，船停后松手", result="蓝船停在袖口前",
             sound="纸边擦过木桌，停下后只留房间底声", hold=8, lines=[]),
        dict(id="B03", frames=60, cause="小雨认出袖边的蓝船", actor="小雨",
             action="小雨掀起袖口，抬眼和外婆对笑", result="两船并排，红左蓝右",
             sound="衣料窸窣，笑容留在静默中", hold=12, lines=[]),
    ])
    return dict(story=story, script=script)


def _list(obj, key, label):
    items = obj.get(key, [])
    tv.require(isinstance(items, list), f"{label}.{key} 需要列表")
    return items


def _frames(value, label, *, zero=False):
    tv.require(type(value) is int and value >= (0 if zero else 1),
               f"{label} 需要{'非负' if zero else '正'}整数帧数")
    return value


def check_story(data: dict) -> dict:
    """Summarise a short story, prose draft, or unchanged passage without rewriting it."""
    tv.described(data, "mode text emotion", "故事")
    tv.require(data["mode"] in ("story", "novel", "existing"),
               "故事 mode 取 story、novel 或 existing")
    cast = []
    for i, person in enumerate(_list(data, "characters", "故事")):
        tv.described(person, "name want limit", f"人物 {i + 1}")
        name = person["name"].strip()
        tv.require(name not in cast, f"人物重名 {name}，请给出不同的角色名")
        cast.append(name)
    keep = _list(data, "keep", "故事")
    for i, item in enumerate(keep):
        tv.described({"keep": item}, "keep", f"保留内容 {i + 1}")
    sections = _list(data, "sections", "故事")
    for i, section in enumerate(sections):
        tv.described(section, "event emotion end", f"小节 {i + 1}")
    return dict(mode=data["mode"], chars=len("".join(data["text"].split())),
                emotion=data["emotion"], cast=cast, keep=list(keep), sections=len(sections))


def check_script(data: dict, story: dict | None = None) -> dict:
    """Plan contiguous beats and serial lines. A line budget is not a timed voice take."""
    tv.require(isinstance(data, dict), "剧本需要 JSON 对象")
    if story is not None:
        tv.require(isinstance(story, dict), "故事需要 JSON 对象")
        if "text" in story:
            story = check_story(story)
        tv.require(isinstance(story.get("cast"), list), "需要故事原文数据或 check_story 结果")
    cast = story["cast"] if story else []
    tv.require(data.get("fps", tv.FPS) == tv.FPS, f"剧本按 {tv.FPS} fps 计时")
    beats = _list(data, "beats", "剧本")
    tv.require(beats, "剧本需要至少一个表演节拍")
    if "text" in data:
        tv.described(data, "text", "已有剧本")
    source_offset = 0
    seen, rows, cursor = set(), [], 0
    for i, beat in enumerate(beats):
        tv.described(beat, "id cause action result", f"节拍 {i + 1}")
        bid = beat["id"]
        tv.require(bid == bid.strip() and bid not in seen, f"节拍编号有首尾空格或重复 {bid}")
        seen.add(bid)
        for key in ("actor", "sound"):
            if key in beat:
                tv.described(beat, key, bid)
        if cast and "actor" in beat:
            tv.require(beat["actor"] in cast, f"{bid} 发起者 {beat['actor']} 与故事人物不符")
        frames = _frames(beat.get("frames"), f"{bid}.frames")
        hold = _frames(beat.get("hold", 0), f"{bid}.hold", zero=True)
        tv.require(hold <= frames, f"{bid} 留白超出节拍")
        lines = _list(beat, "lines", bid)
        spoken = end = 0
        for j, line in enumerate(lines):
            label = f"{bid} 第 {j + 1} 句"
            tv.described(line, "speaker text reading", label)
            if cast:
                tv.require(line["speaker"] in cast or line["speaker"] == "旁白",
                           f"{label} 说话人 {line['speaker']} 与故事人物不符")
            at = _frames(line.get("at", end), f"{label}.at", zero=True)
            duration = _frames(line.get("frames"), f"{label}.frames")
            tv.require(at >= end, f"{label} 台词时间倒置或重叠")
            end = at + duration
            tv.require(end + hold <= frames, f"{label} 台词越界或挤占结尾留白")
            spoken += duration
            if "text" in data:
                pos = data["text"].find(line["text"], source_offset)
                tv.require(pos >= 0, f"{label} 台词原文或顺序与已有剧本不符")
                source_offset = pos + len(line["text"])
        row = deepcopy(beat)
        row.update(range=[cursor, cursor + frames], hold=hold, speech_frames=spoken,
                   free_frames=frames - spoken - hold)
        row.setdefault("lines", [])
        rows.append(row)
        cursor += frames
    if "frames" in data:
        tv.require(_frames(data["frames"], "剧本.frames") == cursor,
                   f"节拍合计 {cursor} 帧，与剧本目标不符")
    return dict(fps=tv.FPS, frames=cursor, seconds=cursor / tv.FPS, beats=rows)
