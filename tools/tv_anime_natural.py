"""V3.15. Bind direction to timed inputs and to the version actually reviewed.

Geometry, text and frame statistics can invalidate evidence. They cannot give a
performance a passing grade. Read the sign-offs again at every formal selection.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

if __package__:
    from . import tv_anime as tv, tv_anime_staging as staging
else:
    import tv_anime as tv
    import tv_anime_staging as staging


RETURNS = {"drawing": "keys", "motion": "animatic", "camera": "photography",
           "sound": "mix", "render": "retake"}
# Escalate possible changes in degree. A documented match can clear a false alarm.
AMPLIFICATION = re.compile(
    r"\b(?:deep (?:crouch|squat)|much wider camera|whip pan|crash zoom|extreme pose)\b"
    r"|深蹲|大幅拉远|猛然变焦|极速甩镜", re.I)


def require_pilots(root, board, sid):
    shots = {s["id"]: s for s in board["shots"]}
    for pilot in staging.dependencies(board, sid):
        tv.selected(root, board, shots[pilot])


def outside_pilots(board, shots):
    if len(shots) == len(board["shots"]):
        return []
    included = {s["id"] for s in shots}
    return sorted({p for sid in included for p in staging.dependencies(board, sid)} - included)


def planned(shot):
    a, b = shot["use"]
    cuts = shot["direction"].get("cuts", [])
    tv.require(isinstance(cuts, list) and all(type(f) is int and a < f < b for f in cuts)
               and cuts == sorted(set(cuts)), "镜内计划切点按选段内源格递增，填切后首帧")
    if cuts:
        tv.described(shot["direction"], "cut_reason", "镜内切点")
    return cuts


def prompt_history(root, log, targets):
    """A hand-only edit can inherit an extreme pose from an earlier drawing."""
    rows = json.loads(tv.asset(root, log).read_text(encoding="utf-8-sig"))
    tv.require(isinstance(rows, list), "原画提示日志应为数组")
    by_file = {}
    for row in rows:
        tv.described(row, "file prompt", "原画提示日志")
        tv.require(row["file"] not in by_file and isinstance(row.get("refs", []), list)
                   and all(isinstance(f, str) for f in row.get("refs", [])), "提示日志文件重复或引用有误")
        by_file[row["file"]] = row
    pending, linked = list(targets), {}
    while pending:
        file = pending.pop()
        if file not in by_file or file in linked:
            continue
        row = by_file[file]
        if "sha256" in row:
            tv.require(tv.digest(tv.asset(root, file)) == row["sha256"], f"原画提示与文件不符 {file}")
        linked[file] = row
        pending.extend(row.get("refs", []))
    tv.require(linked, "原画日志与实投画稿无关联")
    return linked


def blocking(root, shot, files, references=None):
    """Confirm that pose witnesses really reach the renderer, not just refs."""
    sid = shot["id"]
    plan = shot["direction"]
    planned(shot)
    proof = shot.get("blocking")
    tv.described(proof, "silhouette camera_match", f"{sid} 作画监督")
    tv.require(proof.get("approved") is True, f"{sid} 整体原画未核准，退回作画")
    body = plan["risk"] in ("body", "interaction") or plan.get("weight_bearing") is True
    if body:
        tv.described(proof, "joints support recovery", f"{sid} 关节、支点和受力变化")
        if plan["intensity"] in staging.ACCENTS:
            tv.described(proof, "pose_choice", f"{sid} 对照姿势方案或沿用作者指定姿势的依据")
    complex_motion = plan["risk"] != "simple"
    if complex_motion:
        tv.described(proof, "previz_match art_prompt", f"{sid} 预演与原画提示或已有画稿依据")
    texts = [shot.get("description", ""), proof.get("art_prompt", "")]
    if proof.get("prompt_log"):
        targets = [shot[k] for k in ("first", "last") if shot.get(k)]
        targets.extend(g["file"] for g in shot.get("guides", []))
        targets.extend(shot.get("ref_images", []))
        history = prompt_history(root, proof["prompt_log"], targets)
        files[proof["prompt_log"]] = tv.signature(history)
        texts.extend(r["prompt"] for r in history.values())
    terms = sorted(set(AMPLIFICATION.findall("\n".join(texts))))
    if terms:
        tv.described(proof, "amplitude_check", f"{sid} 有动作或机位加重疑点 {terms}，回对分镜")
    # Bind the animation layout to the take even when the renderer uses redrawn keys.
    preview = shot.get("animatic", {}).get("file")
    if preview:
        files[preview] = tv.digest(tv.asset(root, preview))
    geometry = None
    if proof.get("pose_sheet"):
        if __package__:
            from . import tv_anime_pose as pose
        else:
            import tv_anime_pose as pose
        sheet = proof["pose_sheet"]
        check = pose.analyze(tv.READ(tv.asset(root, sheet)))
        tv.require(not check["issues"], f"{sid} 预演存在支点或定长骨架冲突 {check['issues'][:2]}")
        tv.require(check["frames"] == shot["use"][1] - shot["use"][0],
                   f"{sid} 骨架预演须对应选段时长")
        files[sheet] = check["spec_signature"]
        geometry = {shot["use"][0] + row[0] for row in check["events"]}
    limits = {name: references[f"video_{i}"]["used_frames"]
              for i, name in enumerate(shot.get("ref_videos", []), start=1)}
    continuous = set(limits)
    if plan["route"] == "External":
        continuous.add(shot["source"])
        sidecar = Path(shot["source"]).with_suffix(".layers.json").as_posix()
        path = tv.asset(root, sidecar)
        if path.is_file():
            if __package__:
                from . import tv_anime_layers as layers
            else:
                import tv_anime_layers as layers
            layers.render(root, tv.READ(path)["sheet"], shot["source"], verify=True)
            files[sidecar] = tv.signature(tv.READ(path))
    timed = {g["frame"]: g["file"] for g in shot.get("guides", [])}
    if shot.get("first"):
        timed[0] = shot["first"]
    if shot.get("last"):
        timed[shot["frames"] - 1] = shot["last"]
    events = proof.get("events", [])
    tv.require(isinstance(events, list), f"{sid} 事件须为列表")
    a, b = shot["use"]
    previous = a - 1
    hashes, last_ref = set(), {}
    for event in events:
        tv.described(event, "action file", f"{sid} 动作时点")
        f, file = event.get("frame"), event["file"]
        tv.require(type(f) is int and previous < f < b, f"{sid} 事件须在选段内按源格递增")
        tv.require(geometry is None or f in geometry, f"{sid} F{f} 不在骨架预演事件中")
        tv.require(file in files and (file in continuous or timed.get(f) == file),
                   f"{sid} F{f} 姿势没有实际接入对应源格，请核对 guides、视频或渲染源")
        index = event.get("ref_frame", f)
        if file in limits:
            tv.require(type(index) is int and last_ref.get(file, -1) < index < limits[file],
                       f"{sid} F{f} 对应视频帧已截断或倒序，实际只用 [0,{limits[file]})")
            last_ref[file] = index
        else:
            tv.require("ref_frame" not in event, "只有连续参考视频才有 ref_frame")
        hashes.add((files[file], index if file in continuous else None))
        previous = f
    if body:
        tv.require(len(hashes) >= 3, f"{sid} 缺少起势、受力或回应、回稳或出镜的独立动作依据")
    elif complex_motion:
        tv.require(events, f"{sid} 需给出预演到实拍的控制时点")
    return dict(events=events, preview=preview, amplitude_flags=terms, video_limits=limits)


def risks(shot, render):
    if "correction" not in shot:
        return []
    if __package__:
        from . import tv_anime_cels as cels, tv_anime_dynamics as dynamics
    else:
        import tv_anime_cels as cels
        import tv_anime_dynamics as dynamics
    tv.require(render.get("mode") in ("cel_correction", "motion_repair") and
               render.get("frames") == shot["frames"] and render.get("exposures") == cels.timeline(shot) and
               render.get("parent") == f"results/{shot['id']}/{shot['correction']['parent']}",
               "修正拍次与摄影表不一致")
    return dynamics.exposure_risks(render, use=shot["use"], offset=shot["use"][0],
                                   planned_cuts=planned(shot))["risks"]


def playback():
    return dict(speed=None, continuous=False, range=[], method="", observation="")


def check_playback(data, interval):
    view = data.get("playback")
    tv.described(view, "method observation", "原速合看")
    tv.require(type(view.get("speed")) in (int, float) and view["speed"] == 1
               and view.get("continuous") is True and view.get("range") == interval,
               "须按 1× 连续合看实际区间，原速证据不足请保留 pending 或 rough")


def take_form(shot, render):
    return dict(playback=playback(), supervision=dict(drawing="", motion="", direction=""),
                events=shot["blocking"].get("events", []), return_to="", risks=risks(shot, render),
                comparison="", risk_review=[])


def return_stage(data):
    target = data.get("return_to")
    tv.require(target in RETURNS, "返修请指定 drawing、motion、camera、sound 或 render")
    return RETURNS[target]


def take_check(shot, data, render, *, rough=False):
    if rough:
        tv.described(data, "repair", "试剪必须保留待修项")
        return_stage(data)
        return
    check_playback(data, shot["use"])
    tv.described(data.get("supervision"), "drawing motion direction", "作画、运动和演出复核")
    tv.require(not data.get("return_to") and not data.get("repair"), "有待修事项，请先处理或保留试剪")
    seen = {row["frame"] for row in data["evidence"]}
    for event in shot["blocking"].get("events", []):
        tv.require(event["frame"] in seen, f"缺少实际动作证据 F{event['frame']}")
    if "correction" in shot:
        tv.described(data, "comparison", "按接触/回应对齐原版与修正版，核对整幅停顿和动作缺失")
        required = {r["frame"] for r in risks(shot, render)}
        reviewed = set()
        for row in data.get("risk_review", []):
            tv.described(row, "observation", "摄影表风险复看")
            frames = row.get("frames")
            tv.require(isinstance(frames, list) and frames and
                       all(type(f) is int and f in required for f in frames), "逐项列出复看的摄影疑点帧")
            reviewed.update(frames)
        tv.require(required == reviewed, f"摄影表风险未复看 {sorted(required - reviewed)}")


def cut_timing(board, shots):
    remaps = board.get("cut_plan", {}).get("exposures", {})
    for shot in shots:
        if shot["id"] in remaps:
            frames = remaps[shot["id"]]
            for frame in planned(shot):
                i = frame - shot["use"][0]
                tv.require(frames[i-1:i+1] == [frame-1, frame], f"{shot['id']} 变更了计划切点 F{frame}")
            for frame in [e["frame"] for e in shot["blocking"].get("events", [])]:
                tv.require(frame in frames, f"{shot['id']} 二剪删掉关键事件或计划切点 F{frame}")


def film_form(board):
    shots = tv.cut_shots(board)
    cursor, internal = 0, []
    for s in shots:
        a, b = s["use"]
        internal.extend(cursor + f - a for f in planned(s))
        cursor += b-a
    return dict(playback=playback(), joins=[s["id"] for s in shots[1:]], joins_seen=[], internal=internal,
                sequence_review="", retimed={s: "" for s in board.get("cut_plan", {}).get("exposures", {})})


def motion_flags(root, version):
    if __package__:
        from . import tv_anime_dynamics as dynamics
    else:
        import tv_anime_dynamics as dynamics
    report = dynamics.audit(root, version)
    return [dict(id=r["id"], frame=r["frame"], kinds=r["kinds"]) for r in report["risks"]
            if {"possible_cut", "hold_jump"}.intersection(r["kinds"])]


def film_check(board, data, flags):
    shots = tv.cut_shots(board)
    check_playback(data, [0, sum(s["use"][1] - s["use"][0] for s in shots)])
    tv.described(data, "sequence_review", "静音、独听和连续合看的跨镜表演")
    tv.require(not data.get("repair") and not data.get("return_to"), "剪辑仍有待处理事项")
    tv.require(data.get("joins_seen", []) == [s["id"] for s in shots[1:]], "按镜序复看全部接点，登记后镜号")
    seen = {entry["frame"] for entry in data["evidence"]}
    for f in film_form(board)["internal"]:
        tv.require({f-1, f} <= seen, f"缺计划镜内切点 F{f} 前后实帧证据")
    remaining = {r["frame"] for r in flags}
    for item in data.get("motion_review", []):
        tv.described(item, "observation", "突跳疑点需记录原速观察")
        frames = item.get("frames")
        tv.require(isinstance(frames, list) and frames and all(type(f) is int and f in remaining
                   for f in frames), "请逐项引用成片突跳帧号，勿重复或越界")
        remaining.difference_update(frames)
    tv.require(not remaining, f"原速复核剪辑中的停后跳变或意外跳切 {sorted(remaining)}")
    for sid in board.get("cut_plan", {}).get("exposures", {}):
        tv.described(data.get("retimed"), sid, "复看二剪曝光变化")


def register(root, task, step):
    """Revalidate the bound stage. Reading an old receipt must never create a new one."""
    tv.require(tv.natural(root), "新任务缺少自然演出快照")
    steps = task["steps"]
    manifest = tv.READ(tv.asset(root, "workflow.snapshot.json"))
    spec = next(row for row in manifest["steps"] if row["id"] == step)
    for parent in spec["dependencies"]:
        tv.require(steps[parent]["status"] == "completed", f"{step} 尚缺上游 {parent}")
    entry = steps[step]
    output = tv.asset(root, entry["output"])
    if step == "intake":
        received = tv.asset(root, "inputs")
        tv.require(any(p.is_file() and p.stat().st_size for p in received.rglob("*")) or
                   tv.asset(root, "drafts/board.json").is_file(), "请保留实际来稿或已有工作板")
        return
    if step in ("storyboard", "assets"):
        return  # The original script/source/asset validators ran first.
    board = tv.READ(tv.asset(root, "drafts/board.json"))
    staging.validate(board)
    shots = tv.check(board)
    if step in ("acting", "animatic") and "directing" in manifest["natural_direction"]:
        directing = tv.planning().storyboard.directing
        decisions = directing.read(root, board["shots"])
        directing.transfer(decisions, board["shots"])
    selected = tv.cut_shots(board)
    if step == "acting":
        if __package__:
            from . import tv_anime_acting as acting
        else:
            import tv_anime_acting as acting
        state = acting.status_for_board(root, board)
        if state["status"] == "no_plan" and not (board.get("dub") or any(s["lines"] for s in selected)):
            tv.described(entry, "note", "无表演计划时注明不适用原因")
        else:
            tv.require(state["status"] == "current", f"请先核对表演与声音 {state}")
            if board.get("dub") or any(s["lines"] for s in selected):
                tv.require(state["cues"]["speech"] > 0, "有对白的镜头须登记实际语音及起收音")
    elif step == "animatic":
        if __package__:
            from . import tv_anime_animatic as animatic
        else:
            import tv_anime_animatic as animatic
        state = animatic.status_for_board(root, board)
        tv.require(state["state"] == "matched", f"预演时码或文件未匹配 {state}")
    elif step in ("keys", "pilot", "takes"):
        ids = {s["id"] for s in selected} | set(outside_pilots(board, selected))
        if step == "pilot":
            ids.intersection_update(staging.pilots(board))
        for sid in sorted(ids):
            if step == "keys":
                tv.prepare(root, board, shots[sid])
            else:
                tv.selected(root, board, shots[sid])
    elif step in ("cut", "finish", "delivery"):
        path = output.parent
        tv.require(path.parent == tv.asset(root, "exports") and re.fullmatch(r"v[0-9]{3,}", path.name),
                   "请登记 exports/vNNN 下对应的剪辑、留用版或交付凭证")
        edit = tv.READ(path / "edit.json")
        tv.require(not edit.get("rough"), "试剪不得登记完成")
        media = tv.READ(path / "media.json")
        tv.require(tv.digest(path / "film.mp4") == media["sha256"], "成片已经变化")
        if step == "cut":
            tv.require(output.name == "edit.json" and edit == tv.edl(root, board), "请登记本版正式剪辑表")
            return
        if step == "finish":
            tv.require(output.name == "film.mp4", "请指向最终选用的影片")
            if "finish" not in edit:
                tv.described(entry, "note", "留用剪辑原版请记录原因")
                tv.require(tv.asset(root, steps["cut"]["output"]) == path / "edit.json", "留用版与剪辑不符")
            else:
                if __package__:
                    from . import tv_anime_finish as finish
                else:
                    import tv_anime_finish as finish
                finish.verify_inputs(root, board, tv.edl(root, board), path, edit)
        else:
            tv.require(output.name == "delivery.json" and
                       tv.asset(root, steps["finish"]["output"]) == path / "film.mp4",
                       "请登记选用版本 verify 生成的交付凭证")
            receipt = tv.READ(output)
            tv.require(receipt == dict(film=f"exports/{path.name}/film.mp4", media=media,
                                      review_hash=tv.signature(tv.READ(path / "review.json")), edit=edit),
                       "交付凭证与当前剪辑或审片记录不匹配")
        data = tv.review(path / "review.json", media, tv.FILM_CHECKS)
        film_check(board, data, motion_flags(root, path.name))
