"""Review a script-based storyboard or supplied board, artwork and key drawings.

Existing boards without a production file use the original camera workflow.
No subprojects, inference, author approvals or task-state changes are implicit.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import sys

if __package__:
    from . import tv_anime as tv, tv_anime_art as art, tv_anime_story as story
    from . import tv_anime_shot_bridge as timing, tv_anime_short as short, tv_anime_supplied as supplied
    from . import tv_anime_storyboard as storyboard
else:
    import tv_anime as tv, tv_anime_art as art, tv_anime_story as story
    import tv_anime_shot_bridge as timing
    import tv_anime_short as short
    import tv_anime_supplied as supplied
    import tv_anime_storyboard as storyboard

DOC = "drafts/production.json"
BOARD = "drafts/board.json"
ENTRIES = ("idea", "novel", "script", "board", "keys")
STAGES = ("story", "script", "board", "assets", "keys")
CHECKS = (*STAGES, "storyboard")
HINTS = {
    "story": "第一步写完整短篇小说，回读精修，导出并登记正文.md。",
    "script": "第二步对照小说改编动画短剧本，核对动作、对白与时长，导出并登记动画剧本.md。已有剧本保留原词。",
    "board": "第三步按短剧本设计分镜，以 beat_id 关联节拍，安排表演、机位与切口。",
    "assets": "根据预演可见范围核对造型、场景、关键道具与共同比例。",
    "keys": "先看高风险样镜，再选画并核对实际源帧。补齐适用的姿势与接触关系。",
}


def read_plan(root):
    path = tv.asset(root, DOC)
    return tv.READ(path) if path.exists() else None


def production_options(root):
    """Read the bound workflow, keeping older productions on their original rules."""
    path = root / "task.json"
    if not path.is_file():
        return {}
    task = tv.READ(path)
    if task.get("scene_id") != tv.SCENE or not task.get("workflow_manifest"):
        return {}
    flow = tv.READ(tv.asset(root, task["workflow_manifest"]))
    return flow.get("production", {})


def novel_first(root):
    return production_options(root).get("idea_story_mode") == "novel"


def supplied_board(root):
    return production_options(root).get("supplied_board") is True


def ai_storyboard(root):
    return bool(production_options(root).get("ai_storyboard"))


def check_storyboard(root, task, data):
    tv.require(data and ai_storyboard(root), "请先登记制片入口")
    step = task["steps"]["storyboard"]
    if data["entry"] == "script":
        report = inspect(root, "storyboard", data=data)
        storyboard.registered(root, step, report)
        return report
    original = supplied.sources(root, data)["board"]["file"]
    tv.require(step.get("status") == "completed" and step.get("output") and
               tv.asset(root, step["output"]) == tv.asset(root, original),
               f"请直接登记已有分镜 {original}")


def uses_short_skill(root):
    config = production_options(root).get("short_write")
    if config is None:
        return False
    tv.require(config.get("skill") == short.SKILL and config.get("directory") == short.FOLDER,
               "短篇技能或目录与任务快照不符")
    return True


def check_text_output(root, step, record, data, report):
    if __package__:
        from . import tv_anime_drawing as drawing
    else:
        import tv_anime_drawing as drawing
    name = "正文.md" if step == "story" else "动画剧本.md"
    tv.require(record.get("status") == "completed" and record.get("output"), f"请先导出并登记{name}")
    output = tv.asset(root, record["output"])
    expected = data["story"]["text"] if step == "story" else drawing.screenplay(report)
    tv.require(output.name == name and output.is_file() and
               output.read_text(encoding="utf-8-sig").strip() == expected.strip(),
               f"请核对本版{name}与制作资料，修订后重新导出并登记")


def check_registration(root, task, step):
    """Apply the checks of the bound workflow without upgrading an existing project."""
    if supplied_board(root):
        if step == "storyboard":
            check_storyboard(root, task, read_plan(root))
        if step == "assets":
            supplied.check_registration(root, task["steps"][step], inspect(root, step))
        return
    if step == "assets":
        return
    if not novel_first(root):
        return
    data = read_plan(root)
    if data is None and step == "board" and (root / BOARD).is_file():
        return  # Existing camera-only projects have no production file.
    tv.require(data and data.get("entry") in ENTRIES, "请先用 tv_anime_plan.py init 声明创作或已有稿件入口")
    if data["entry"] != "idea":
        return
    report = inspect(root, step, data=data)
    if step in ("story", "script"):
        check_text_output(root, step, task["steps"][step], data, report)


def start(root, entry=None, frames=None, source=None, kind=None, *, novel=None, script=None):
    received = supplied_board(root)
    if received and entry is None:
        entry = ("script" if ai_storyboard(root) and script and not source
                 and not (root / BOARD).exists() else "board")
    tv.require(entry in ENTRIES, "未知起点")
    draft = dict(entry=entry)
    if received:
        tv.require(entry in ("board", "keys") or (entry == "script" and ai_storyboard(root)),
                   "本快照请从作者分镜 board 或已有原画 keys 进入")
        if entry == "script":
            tv.require(not source and not (root / BOARD).exists(), "已有分镜请用 board 入口")
        if novel is not None:
            draft["novel_source"] = novel
        if script is not None:
            draft["script_source"] = script
    else:
        tv.require(novel is None and script is None, "请按旧片快照使用原入口")
    writing = entry == "idea" and uses_short_skill(root)
    if kind is not None:
        tv.require(writing and kind in short.KINDS, "--kind 只用于启用短篇技能的新作")
        draft["story_kind"] = kind
    if frames is not None:
        tv.require(type(frames) is int and frames > 0, "成片目标需为正整数帧")
        draft["frames"] = frames
    if source is not None:
        src = tv.asset(root, source)
        tv.require(src.is_file() and src.stat().st_size, "原稿为空或不可读")
        draft["source"] = source
    with tv.tasks.edit_lock(root):
        path = tv.asset(root, DOC)
        tv.require(not path.exists(), "已有演出资料，请继续编辑，不能用 init 覆盖")
        if received:
            supplied.sources(root, draft)
        path.parent.mkdir(parents=True, exist_ok=True)
        if writing:
            tv.asset(root, short.FOLDER).mkdir(exist_ok=True)
        tv.WRITE(path, draft)
    first = next_stage(draft)
    if received:
        first = "storyboard" if ai_storyboard(root) else {"board": "assets", "keys": "keys"}[entry]
    return dict(file=DOC, **draft, next=first)


def next_stage(data):
    return {"idea": "story", "novel": "script", "script": "script",
            "board": "board", "keys": "board"}[data["entry"]]


def _source(root, data, out):
    if "source" not in data:
        return
    name = data["source"]
    tv.require(isinstance(name, str) and name.strip(), "原稿须为任务内相对路径")
    src = tv.asset(root, name)
    tv.require(src.is_file() and src.stat().st_size, "来源文件为空或不存在")
    out["source"] = dict(file=name, sha256=tv.digest(src))


def _duration(data, count):
    if "frames" in data:
        tv.require(type(data["frames"]) is int and data["frames"] == count,
                   f"成片约定 {data['frames']} 帧，本次 {count} 帧，请先重排节拍和镜头")


def _anchors(shot):
    positions = [(0, shot.get("first"), "first"), (shot["frames"] - 1, shot.get("last"), "last")]
    positions.extend((g["frame"], g["file"], "guide") for g in shot.get("guides", []))
    return sorted(p for p in positions if p[1])


def _reuse_keys(board):
    """Read only explicit timed bindings. Do not invent frames for untimed references."""
    rows = []
    for s in board["shots"]:
        a, b = s["use"]
        keys = [dict(frame=f-a, file=name, slot=slot) for f, name, slot in _anchors(s) if a <= f < b]
        row = dict(id=s["id"], keys=keys)
        if s["engine"]["mode"] == "External" and s.get("render_review"):
            row["render"] = s["render_review"]
        rows.append(row)
    pilot = next(s for s in board["shots"] if s["id"] == board["pilot"])
    return dict(pilot=pilot["id"], review=pilot.get("key_review"), shots=rows)


def _keys(root, data, board, shot=None):
    poses = data.get("poses")
    if poses is None:
        poses = _reuse_keys(board)
    tv.require(isinstance(poses, dict), "需先选用原画或记录直接渲染的姿势")
    if shot is None:
        return art.check_poses(root, poses, data, board)
    # A pilot can be shot before later drawings exist. A later shot must
    # still refer to the same representative key review.
    sid = shot["id"]
    wanted = {sid, poses.get("pilot")}
    part = dict(board, shots=[s for s in board["shots"] if s["id"] in wanted])
    chosen = dict(poses, shots=[r for r in poses["shots"] if r["id"] in wanted])
    ids = {idx for s in part["shots"] for idx in s["assets"]}
    selected = dict(data, assets=[a for a in data.get("assets", []) if a["id"] in ids])
    if "scale_board" in selected:
        selected["assets"] = data["assets"]
    return art.check_poses(root, chosen, selected, part)


def inspect(root, through, *, data=None, board=None, shot=None, _checked=None):
    """Derive each layer from the same text, edit and selected art, without side effects."""
    tv.require(through in CHECKS, "未知复核范围")
    data = read_plan(root) if data is None else data
    tv.require(isinstance(data, dict) and data.get("entry") in ENTRIES,
               "请先初始化 drafts/production.json，或使用普通动画板")
    entry = data["entry"]
    received = supplied_board(root)
    if through == "storyboard":
        tv.require(received and ai_storyboard(root) and entry == "script", "已有分镜直接登记原件，无需重新拆镜")
        return storyboard.inspect(root, data, supplied.sources(root, data))
    design = None
    original = entry == "idea" and novel_first(root)
    out = dict(entry=entry, through=through, fps=tv.FPS)
    if received:
        tv.require(through not in ("story", "script"), "小说和剧本沿用作者原稿，请从 assets 开始")
        if _checked is not None:
            design = _checked
        elif ai_storyboard(root):
            design = check_storyboard(root, tv.READ(root / "task.json"), data)
        out["sources"] = design["sources"] if design else supplied.sources(root, data)
        if design and (through == "assets" or _checked is None):
            storyboard.check_assets(data, design)
            if through != "assets":
                selection = supplied.asset_report(root, data, out["sources"])
                step = tv.READ(root / "task.json")["steps"]["assets"]
                supplied.check_registration(root, step, dict(selection, sources=out["sources"]))
        if through == "assets":
            out.update(supplied.asset_report(root, data, out["sources"]))
            return out
    else:
        _source(root, data, out)
    if not received and (entry == "idea" or "story" in data or through == "story"):
        out["story"] = story.check_story(data.get("story"))
        if original:
            tv.require(out["story"]["mode"] == "novel", "第一步需要完整小说正文（story.mode=novel），不可只交梗概")
            if uses_short_skill(root):
                out["short_write"] = short.validate(root, data)
    if through == "story":
        return out
    if original:
        steps = tv.READ(root / "task.json")["steps"]
        check_text_output(root, "story", steps["story"], data, out)
    if not received and (entry in ("idea", "novel", "script") or "script" in data or through == "script"):
        script = data.get("script")
        if entry == "script" and "source" in data and isinstance(script, dict):
            src = tv.asset(root, data["source"])
            if src.suffix.lower() in (".md", ".txt"):
                script = dict(script, text=src.read_text(encoding="utf-8-sig"))
        out["script"] = story.check_script(script, data.get("story"))
        out["frames"] = out["script"]["frames"]
        _duration(data, out["frames"])
    if through == "script":
        return out
    if original:
        check_text_output(root, "script", steps["script"], data, out)
    if board is None:
        board = tv.READ(tv.asset(root, BOARD))
    if tv.natural(root):
        tv.direction().staging.validate(board)
    tv.check(board)
    if entry in ("board", "keys"):
        # An existing layout can already contain the camera instructions.
        board = dict(board, shots=[{"camera": s["layout"], "assets": [], **s} for s in board["shots"]])
    if "assets" not in data and not any(s.get("assets") for s in board["shots"]):
        data = dict(data, assets=[])
    out.update(timing.check_board(board, None if received else data.get("script")))
    if design:
        storyboard.check_board(board, out, design)
    directing = storyboard.directing
    if directing.enabled(root):
        decisions = design["directing"] if design else directing.read(root, board["shots"])
        directing.transfer(decisions, board["shots"])
        if not design:
            out["sources"]["directing"] = dict(file=directing.FILE, signature=tv.signature(decisions))
    out["outside_cut"] = []
    out["cut_review"] = []
    previous = None
    for s in board["shots"]:
        a, b = s["use"]
        for f, file, _ in _anchors(s):
            if not a <= f < b:
                out["outside_cut"].append(dict(id=s["id"], source_frame=f, file=file))
        if previous and a > 0 and previous["use"][1] < previous["frames"]:
            if s.get("first") and previous.get("last") == s["first"]:
                out["cut_review"].append(dict(
                    before=previous["id"], after=s["id"], file=s["first"],
                    left_frame=previous["use"][1] - 1, right_frame=a, state=s["start"]))
        previous = s
    _duration(data, out["frames"])
    if through == "assets" or (received and through == "board"):
        out["art"] = art.check_assets(root, data, out)
    if through == "keys":
        out["art"] = _keys(root, data, board, shot)
    return out


def shot_files(root, board, shot):
    """Only attach design dependencies for the actual shot, never a separate trial."""
    data = read_plan(root)
    if data is None:
        return []
    # Standalone experiment boards need not satisfy the complete film's timeline.
    main = tv.asset(root, BOARD)
    if main.is_file() and shot["id"] not in {s["id"] for s in tv.READ(main)["shots"]}:
        return []
    result = inspect(root, "keys", data=data, board=board, shot=shot)
    selected = result["art"]["files_by_shot"][shot["id"]]
    if storyboard.directing.enabled(root):
        tv.described(shot.get("blocking"), "style_match", shot["id"] + " 在实际画幅复核线影、主次和场景色")
        return [*selected, storyboard.directing.FILE]
    return selected


def edit_signature(root, board):
    """Make a source revision or a changed approved input visible at cut and verify."""
    if not (root / DOC).exists():
        return None
    data = read_plan(root)
    result = inspect(root, "keys", data=data, board=board)
    return tv.signature(dict(production=data, source=result.get("sources", result.get("source")),
                             art={p: tv.digest(tv.asset(root, p)) for p in result["art"]["files"]}))


def summary(report):
    if report["through"] == "storyboard":
        return dict(through="storyboard", entry="script", frames=report["frames"], shots=len(report["shots"]),
                    assets=len(report["assets"]), lines=len(report["speech"]), warnings=report["warnings"],
                    manual_review=True)
    return dict(through=report["through"], entry=report["entry"], frames=report.get("frames"),
                beats=len(report.get("script", {}).get("beats", [])),
                shots=len(report.get("shots", [])), files=len(report.get("art", {}).get("files", [])),
                outside_cut=[(i["id"], i["source_frame"]) for i in report.get("outside_cut", [])],
                cut_review=report.get("cut_review", []),
                manual_review=True)


def status(root, board=None):
    data = read_plan(root)
    if supplied_board(root):
        if data is None and (board is not None or (root / BOARD).is_file()):
            # Keep native camera-only exercises and direct retakes usable without a manifest.
            return None
        return supplied.status(root, data, board)
    if data is None:
        if board is None and not (root / BOARD).exists() and novel_first(root):
            if uses_short_skill(root):
                return dict(next="story", action="读取 story-short-write。新作用 init --entry idea --kind original 或 fanwork，二创先查原作。")
            return dict(next="story", action="新作先用 init --entry idea 建立制作资料。" + HINTS["story"])
        return None
    tv.require(data.get("entry") in ENTRIES, "未知制片起点")
    first = next_stage(data)
    original = data["entry"] == "idea" and novel_first(root)
    if original and uses_short_skill(root) and "short_write" not in data:
        return dict(next="story", action=short.guidance(root, data))
    for stage in STAGES[STAGES.index(first):]:
        if original and ((stage in ("story", "script") and stage not in data) or
                         (stage == "board" and board is None and not (root / BOARD).is_file())):
            return dict(next=stage, action=HINTS[stage])
        try:
            current = inspect(root, stage, data=data, board=board)
            if original and stage in ("story", "script"):
                check_text_output(root, stage, tv.READ(root / "task.json")["steps"][stage], data, current)
        except (TypeError, ValueError, OSError, LookupError, AttributeError) as exc:
            return dict(next=stage, reason=str(exc), action=HINTS[stage])
    return dict(next="pilot", action="检查动态分镜与原画审看证据，按实际试拍情况续制。", **summary(current))


def assemble(root):
    data = read_plan(root)
    tv.require(data and data.get("poses"), "请先给出要装配的 poses")
    board = tv.READ(tv.asset(root, BOARD))
    candidate = art.assemble(board, data["poses"])
    inspect(root, "assets", data=data, board=candidate)
    path = tv.version(root, "revisions/assembly") / "board.json"
    tv.WRITE(path, candidate)
    return dict(candidate=path.relative_to(root).as_posix(),
                changed=[s["id"] for s, before in zip(candidate["shots"], board["shots"]) if s != before],
                action="将候选与原板对读，采纳后目检受影响镜头，保留原板历史。")


def sheet(root, through):
    if __package__:
        from . import tv_anime_sheet as page, tv_anime_drawing as drawing
    else:
        import tv_anime_sheet as page
        import tv_anime_drawing as drawing
    data = read_plan(root)
    use_board = through in ("board", "keys") or (through == "assets" and not supplied_board(root))
    board = tv.READ(tv.asset(root, BOARD)) if use_board else None
    report = inspect(root, through, data=data, board=board)
    if through == "storyboard":
        return summary(report) | storyboard.export(root, report)
    report["production_hash"] = tv.signature(data)
    if board is not None:
        report["board_hash"] = tv.signature(board)
    if "files" not in report:
        report["files"] = {p: tv.digest(tv.asset(root, p)) for p in report.get("art", {}).get("files", [])}
    orders = drawing.drawing_list(data, board, report) if board else None
    folder = tv.version(root, "revisions/plan")
    html = page.render(root, folder, data, board, report)
    if orders:
        tv.WRITE(folder / "drawing.json", orders)
    if "story" in report and data["story"]["mode"] == "novel":
        (folder / "正文.md").write_text(data["story"]["text"], encoding="utf-8")
    if "script" in report:
        (folder / "动画剧本.md").write_text(drawing.screenplay(report), encoding="utf-8")
    tv.WRITE(folder / "plan.json", report)
    (folder / "index.html").write_text(html, encoding="utf-8")
    return dict(**summary(report), page=(folder / "index.html").relative_to(root).as_posix())


def example():
    """One unapproved production for studying the file formats. No selected art is invented."""
    info = dict(entry="idea", frames=168, **story.templates(), **art.templates())
    info["assets"][0]["design"] = "小雨浅黄色的右袖，圆袖扣在手腕外侧"
    info["assets"][1]["design"] = "红色折边的象牙白纸船，船身中间有一条竖折痕"
    info["assets"].extend([
        dict(id="blue", kind="prop", file="inputs/blue.png", scale="比红船大半个折边。",
             design="蓝色折边的象牙白纸船", review=""),
        dict(id="pair", kind="character", file="inputs/pair.png",
             limited="仅两人坐姿正面同框，注意小雨袖口与前两镜一致。", scale="小雨的眼高到外婆肩线。", review=""),
    ])
    look = dict(model="小雨黄袖、外婆绿袖，红蓝纸船。", line="近细远淡的彩色线条",
                palette="蜜黄和海蓝", shadow="颌下和袖口一层硬影", light="左上窗光")
    common = dict(engine={"mode": "FL2VA", "sampler": "standard", "steps": 20},
                  lines=[], keys_ok=False)
    plan = timing.template_shot()
    shots = []
    prev = "红船在左，小雨右手悬在船上方。"
    setup = [
        ("怕被发现", "木桌近景，小雨在左，右侧留白。",
         "A little yellow sleeve covers a red paper boat, leaving the tip exposed.",
         "Two footsteps stop behind the child.", plan),
        ("外婆也要玩", "蓝船从桌面右边靠近左侧袖口。",
         "A green cuff approaches from the right. The blue paper boat stops beside the sleeve. Fingers open.",
         "A short paper scrape fades into room tone.",
         dict(camera="同轴，固定桌面近景，给停船和松手留时间。", assets=["sleeve", "boat", "blue"],
              poses=[dict(frame=0, pose="红尖在左，蓝船刚从右侧入画。"),
                     dict(frame=36, pose="蓝船停，拇指仍贴着折边。", phase="contact",
                          contact="船底贴桌，食指在折边后，松手后船不再跟手。")])),
        ("得到回应", "小雨左、外婆右，桌沿在下。",
         "The girl lifts her yellow sleeve to reveal the red boat. The two exchange a quiet smile.",
         "A cuff rustles and the room falls quiet.",
         dict(camera="双人中景，固定机位，看两人先后抬眼。", assets=["sleeve", "boat", "blue", "pair"],
              poses=[dict(frame=0, pose="外婆看着小雨，蓝船已停在袖口前。"),
                     dict(frame=47, pose="红船露出，两人对视微笑。")])),
    ]
    for i, (beat, scene) in enumerate(zip(info["script"]["beats"], setup, strict=True), 1):
        sid = f"S{i:02}"
        purpose, layout, action, sound, extras = scene
        extras["beat_id"] = beat["id"]
        shot = dict(**deepcopy(common), **extras, id=sid, frames=56 if i == 1 else 73,
                    use=[0, beat["frames"]], seed=2000+i, first=f"inputs/{sid}/00.png",
                    purpose=purpose, layout=layout, start=prev, action=beat["action"], end=beat["result"],
                    description="Japanese 2D cel-shaded animation. Locked camera. " + action, soundscape=sound,
                    refs={"layout": {"use": layout}, "action": {"use": beat["action"]}})
        shots.append(shot)
        prev = shot["end"]
        if i != 1:
            keys = [dict(frame=p["frame"], file=f"inputs/{sid}/{p['frame']:02}.png",
                         slot="guide" if p["frame"] else "first") for p in extras["poses"]]
            info["poses"]["shots"].append(dict(id=sid, keys=keys))
    board = dict(schema="tv-cel/2", style=tv.STYLE, canvas=[1344, 768], edit_frames=168,
                 look=look, shots=shots, pilot="S01")
    return {"production": info, "board": art.assemble(board, info["poses"])}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    sample = actions.add_parser("example", help="显示作者来稿与素材登记范例，不写文件")
    sample.add_argument("--legacy", action="store_true", help="显示旧任务的创作资料格式")
    for name in ("init", "check", "assemble", "sheet", "next"):
        p = actions.add_parser(name)
        p.add_argument("task")
        if name == "init":
            p.add_argument("--entry", choices=ENTRIES, help="无分镜用 script，已有分镜用 board，已有原画用 keys")
            p.add_argument("--kind", choices=short.KINDS, help="仅供旧任务的小说入口")
            p.add_argument("--source", help="作者分镜或旧任务原稿，使用任务内相对路径")
            p.add_argument("--novel", help="作者提供的小说文件")
            p.add_argument("--script", help="作者提供的剧本文件")
            p.add_argument("--frames", type=int)
        if name in ("check", "sheet"):
            p.add_argument("--through", choices=CHECKS, required=True)
    args = parser.parse_args()
    if args.action == "example":
        tv.tasks.emit(example() if args.legacy else supplied.example())
        return
    root = tv.project(args.task)
    if args.action == "init":
        result = start(root, args.entry, args.frames, args.source, args.kind,
                       novel=args.novel, script=args.script)
    elif args.action == "check":
        result = summary(inspect(root, args.through))
    elif args.action == "next":
        result = status(root)
        if result is None:
            if supplied_board(root):
                result = dict(next="assets", action="已有原生分镜，按需用 init --entry board 制作素材，已有原画可从 keys 接续。")
            else:
                result = dict(next="board", action="沿用原生镜头板，按需初始化演出资料。")
    else:
        with tv.tasks.edit_lock(root):
            result = assemble(root) if args.action == "assemble" else sheet(root, args.through)
    tv.tasks.emit(result)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, LookupError, TypeError, AttributeError, OSError, RuntimeError) as error:
        sys.exit(f"TV plan: {error}")
