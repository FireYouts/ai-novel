"""Shared command handlers for the project's Funk editing workflows."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from fractions import Fraction
from tempfile import TemporaryDirectory

from tools import funk_cut, funk_media, funk_music, funk_review, novel_tasks as tasks
from tools.funk_cut import require

ROOT = tasks.ROOT


def sha(path):
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def relative(path):
    return path.resolve().relative_to(ROOT).as_posix()


def stored(path):
    ref = Path(path)
    require(not ref.is_absolute() and not ref.drive and not ref.root, "媒体路径应相对项目根目录")
    value = tasks.local_path(ROOT, ROOT / ref)
    require(value.is_file() and value.stat().st_size, f"素材不存在或为空 {path}")
    return value


def cli_task(*args):
    return json.loads(subprocess.check_output([sys.executable, ROOT/"tools/novel_tasks.py", *args],
                                              encoding="utf-8"))


def locate(key, scene):
    task = tasks.task_directory(key)
    require(task.parent.name == scene, "不能变更其他场景的任务")
    state = tasks.read_json(task/"task.json")
    require(state["scene_id"] == scene and "intake" in state["steps"], "请指定本场景的短片剪辑任务")
    return task


def copy_notes(scene, folder):
    template = ROOT/".agents/skills"/f"{scene}-edit"/"assets/制作记录.md"
    shutil.copyfile(template, folder/"制作记录.md")


def probe_video(path):
    # Detect VFR from decoded timestamps, including containers with no nb_frames.
    result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
                             "format=start_time:stream=width,height,r_frame_rate,sample_aspect_ratio:"
                             "stream_side_data=rotation:frame=best_effort_timestamp_time",
                             "-of", "json", path], capture_output=True, encoding="utf-8", errors="replace")
    data = json.loads(result.stdout or "{}")
    require(not result.returncode and not result.stderr.strip() and data.get("streams") and data.get("frames"),
            f"无法完整读取视频 {path.name} {result.stderr.strip()}")
    stream = data["streams"][0]
    sar = stream.get("sample_aspect_ratio", "N/A")
    require(sar in ("N/A", "0:1") or Fraction(sar.replace(":", "/")) == 1,
            f"{path.name} 非方形像素，请保留原件并用方形像素副本核准帧号和画框")
    require(not any(float(row.get("rotation", 0)) % 360 for row in stream.get("side_data_list", [])),
            f"{path.name} 带旋转信息，请先另存正常朝向的工作副本")
    pts = [float(x["best_effort_timestamp_time"]) for x in data["frames"]]
    fps = float(Fraction(stream["r_frame_rate"]))
    zero = float(data.get("format", {}).get("start_time", 0))
    require(fps > 0 and math.isfinite(fps) and len(pts) > 1 and abs(pts[0]-zero)*fps < .1
            and all(abs((t-pts[0])*fps-i) < .1 for i, t in enumerate(pts)),
            f"{path.name} 首帧偏移或帧率不恒定，先保留原件并另存恒帧率副本。静态图请先合成为视频镜头")
    return dict(width=stream["width"], height=stream["height"], fps=fps, frames=len(pts))


def asset(task, path, kind):
    path = path.resolve(strict=True)
    require(path.is_file() and path.stat().st_size > 0, f"请提供有效的素材文件 {path}")
    meta = {} if kind in ("song", "reference") else probe_video(path)
    digest = sha(path)
    if not path.is_relative_to(ROOT):
        folder = tasks.local_path(task, task/"inputs"/digest[:16])
        folder.mkdir(parents=True, exist_ok=True)
        target = tasks.local_path(task, folder/path.name)
        if not target.exists():
            with path.open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        require(sha(target) == digest, f"素材副本校验失败 {target}")
        path = target
    return dict(kind=kind, path=relative(path), sha256=digest, **meta)


def game_name(value):
    value = value.strip()
    if not value or len(value.splitlines()) != 1:
        raise argparse.ArgumentTypeError("请填写单行游戏名，未定时可省略 --game")
    return value


def task_game(folder, state, media):
    # Only old snapshots, never user-entered titles, imply the original game.
    if "game" not in media and tasks.task_workflow(folder, state)["title"].startswith("原神 ·"):
        return "原神"
    return media.get("game")


def list_edits(args):
    """List editing tasks for one engine, excluding workflow maintenance."""
    rows = []
    for folder in tasks.task_directories(args.scene):
        state = tasks.read_json(folder/"task.json")
        if "intake" not in state["steps"] or state["scene_id"] != args.scene:
            continue
        catalog = tasks.local_path(folder, folder/"inputs/media.json")
        media = tasks.read_json(catalog) if catalog.is_file() else {}
        game = task_game(folder, state, media)
        if args.game and (game or "").casefold() != args.game.casefold():
            continue
        rows.append(dict(task=state["id"], title=state["title"], game=game,
                         character=media.get("character"), updated_at=state["updated_at"]))
    return sorted(rows, key=lambda row: row["updated_at"], reverse=True)


def start(args):
    game = getattr(args, "game", None)
    subject = f"《{game}》{args.character}" if game else args.character
    result = funk_music.analyze(args.music)
    title = args.title or f"{subject} × {args.music.stem}"
    key = args.task or cli_task("new", "--scene", args.scene, "--title", title,
                                "--goal", f"为{subject}制作指定音乐的横版二创，保留演出原速。")["id"]
    task = locate(key, args.scene)
    with tasks.edit_lock(task):
        catalog = task/"inputs/media.json"
        version = task/"drafts/v001"
        require(not catalog.exists() and not version.exists(), "任务已初始化，追加素材用 add，返修用 revise")
        catalog.parent.mkdir(exist_ok=True)
        (task/"results").mkdir(exist_ok=True)
        song = asset(task, args.music, "song")
        song["duration_s"] = result["duration_s"]
        videos = {}
        for path in args.video:
            try:
                videos[f"v{len(videos)+1}"] = asset(task, path, "official")
            except (ValueError, OSError, KeyError, ZeroDivisionError) as exc:
                raise ValueError(f"已登记任务 {task.name}，修正素材后用 start --task {task.name} 续做。{exc}") from exc
        tasks.write_json(task/"results/music.json", result)
        (task/"results/音乐分析.md").write_text(funk_music.markdown(result), encoding="utf-8")
        version.mkdir(parents=True)
        edit = dict(width=1920, height=1080, fps=60, style=args.style, skin=args.skin, approved={},
                    music=[{"frame": 0, "song_s": None}], beats=[], mix=None, shots=[])
        tasks.write_json(version/"edit.json", edit)
        copy_notes(args.scene, version)
        media = dict(character=args.character, song=song, videos=videos)
        if hasattr(args, "game"):
            media["game"] = game
        tasks.write_json(catalog, media)
        with (task/"brief.md").open("a", encoding="utf-8") as fh:
            fh.write(f"\n## 本片起点\n\n{subject} × {args.music.name}，{args.style}，{args.skin}。"
                     "默认横屏。先在[制作记录](drafts/v001/制作记录.md)中按乐句安排连续动作和切法，"
                     "再排[草稿镜表](drafts/v001/edit.json)，有分歧时先用 pilot 试剪。\n\n"
                     "[媒体清单](inputs/media.json) · [回听表](results/音乐分析.md)\n")
    return {"task": task.name, "edit": relative(version/"edit.json"), "bpm_hint": result["bpm_hint"],
            "videos": list(videos), "next": ("实听乐句，按动作看清的时刻安排镜长和接法。锁表前可用 pilot 试剪"
                                            if videos else "实听乐句，先定哪里蓄力、哪里释放，待补角色素材")}


def add(args):
    task = locate(args.task, args.scene)
    with tasks.edit_lock(task):
        path = task/"inputs/media.json"
        media = tasks.read_json(path)
        game = getattr(args, "game", None)
        bind_game = False
        if game:
            existing = task_game(task, tasks.read_json(task/"task.json"), media)
            require(not existing or existing.casefold() == game.casefold(),
                    f"本任务已登记《{existing}》，请核对任务 ID。")
            bind_game = not existing
        clip = asset(task, args.file, args.kind)
        videos = media["videos"]
        for key, entry in videos.items():
            if (entry["sha256"], entry["kind"]) == (clip["sha256"], clip["kind"]):
                if not bind_game:
                    return {key: entry}
                break
        else:
            key = f"v{len(videos)+1}"
            require(key not in videos, "媒体编号已被占用")
            videos[key] = clip
        if bind_game:
            media["game"] = game
            with (task/"brief.md").open("a", encoding="utf-8") as fh:
                fh.write(f"\n补充片源时确定游戏为《{game}》。\n")
        tasks.write_json(path, media)
        return {key: videos[key]}


def current(task, number):
    numbers = [int(p.name[1:]) for p in (task/"drafts").glob("v[0-9]*")
               if p.name[1:].isdigit() and (p/"edit.json").is_file()]
    require(numbers, "尚未初始化，请运行 start --task")
    n = number if number is not None else max(numbers)
    path = tasks.local_path(task, task/"drafts"/f"v{n:03d}")
    require((path/"edit.json").is_file(), f"找不到 {path.name} 镜表")
    return path


def revise(args):
    task = locate(args.task, args.scene)
    with tasks.edit_lock(task):
        old = current(task, args.version)
        n = int(current(task, None).name[1:]) + 1
        new = task/"drafts"/f"v{n:03d}"
        state = tasks.read_json(task/"task.json")
        stages = [s["id"] for s in tasks.task_workflow(task, state)["steps"]]
        require(args.stage in stages, "返修起点可选 " + "、".join(stages))
        new.mkdir()
        shutil.copyfile(old/"edit.json", new/"edit.json")
        copy_notes(args.scene, new)
        tasks.write_json(new/"before.json", state)
        (new/"修改.md").write_text(f"# {new.name} · 基于 {old.name}\n\n{args.reason}\n", encoding="utf-8")
        for key in stages[stages.index(args.stage):]:
            step = state["steps"][key]
            if step["status"] != "pending":
                step.update(status="needs_review", note=args.reason, updated_at=tasks.timestamp())
        state["updated_at"] = tasks.timestamp()
        tasks.write_json(task/"task.json", state)
    return {"edit": relative(new/"edit.json"), "from": old.name, "recheck": args.stage}


def load_plan(task, folder, *, edit=None):
    if edit is None:
        edit = tasks.read_json(folder/"edit.json")
    media = tasks.read_json(task/"inputs/media.json")
    plan = funk_cut.compile_cut(edit, media)
    for item in [media["song"], *(media["videos"][k] for k in {s["src"] for s in plan["shots"]})]:
        require(sha(stored(item["path"])) == item["sha256"], f"素材被替换 {item['path']}，请另登版本")
    for key in {s["src"] for s in plan["shots"]}:
        if media["videos"][key]["kind"] in ("composite", "ai"):
            stored(edit["approved"][key]["evidence"])
    audio = stored(plan["audio"])
    if edit.get("mix"):
        # Count real samples so mismatched music is never filled with seconds of silence.
        audio_s = len(subprocess.check_output(
            ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", audio, "-map", "0:a:0",
             "-ac", "1", "-ar", "48000", "-f", "s16le", "pipe:1"])) / 96000
        require(abs(audio_s - plan["frames"]/plan["fps"]) < 1/plan["fps"],
                f"混音 {audio_s:.4f} 秒与画面长度不符，请重新对齐尾音")
    digest = hashlib.sha256()
    for obj in [edit, plan, sha(audio)]:
        digest.update(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode())
    plan["signature"] = digest.hexdigest()
    return plan


def locked_plan(task, folder, *, create=False):
    plan = load_plan(task, folder)
    sig = plan["signature"]
    summary = {k: plan[k] for k in ("width", "height", "fps", "frames", "signature", "warnings")}
    summary["duration_s"] = round(plan["frames"]/plan["fps"], 6)
    summary["shots"] = [{k: val for k, val in shot.items() if k != "indices"} for shot in plan["shots"]]
    lock = folder/"cut.json"
    ledger = folder/"frames.csv"
    if lock.exists():
        require(tasks.read_json(lock)["signature"] == sig, "已锁定的镜表发生变化。恢复原表并用 revise 建新版")
        funk_cut.check_ledger(ledger, plan)
    elif not create:
        raise ValueError("先运行 check，确认拍点与时长，锁定该版镜表")
    else:
        funk_cut.write_ledger(ledger, plan)
        tasks.write_json(lock, summary)
    return plan, summary


def execute(args):
    task = locate(args.task, args.scene)
    folder = current(task, args.version)
    plan, summary = locked_plan(task, folder, create=args.cmd == "check")
    sig = plan["signature"]
    status = dict(task=task.name, version=folder.name, shots=len(plan["shots"]),
                  frames=plan["frames"], duration_s=summary["duration_s"], warnings=plan["warnings"])
    if args.cmd == "check":
        return status
    preview = not args.master
    mode = "preview" if preview else "master"
    movie = folder/"preview.mp4" if preview else task/"exports"/folder.name/"master.mp4"
    record = folder/(mode + ".json")
    if args.cmd == "render":
        from tools.funk_render import render
        movie.parent.mkdir(parents=True, exist_ok=True)
        require(not movie.exists() and not record.exists(), "已有成片或试剪，请用 revise 另存新版")
        render(plan, ROOT, movie, preview=preview)
        tasks.write_json(record, {"signature": sig, "file": relative(movie), "sha256": sha(movie)})
        return {**status, "file": relative(movie)}
    if args.movie:
        movie = stored(relative(args.movie))
        mode = "external-" + mode
    else:
        ref = tasks.read_json(record)
        require(ref["signature"] == sig and ref["sha256"] == sha(movie), "渲染记录和待测媒体不一致")
    divisor = 2 if preview else 1
    report = funk_media.inspect(movie, width=plan["width"]//divisor, height=plan["height"]//divisor,
                                fps=plan["fps"], frames=plan["frames"])
    report.update(file=relative(movie), sha256=sha(movie), signature=sig, external=bool(args.movie))
    target = folder/(mode + "-qc.json")
    if target.exists():
        require(tasks.read_json(target)["sha256"] == report["sha256"], "同版已有其他文件的检查，请另存新版本")
    tasks.write_json(target, report)
    require(not report["errors"], "；".join(report["errors"]))
    return {**status, "report": relative(target), "media_warnings": report["warnings"]}


def audition(args):
    task = locate(args.task, args.scene)
    song = tasks.read_json(task/"inputs/media.json")["song"]
    source = stored(song["path"])
    require(sha(source) == song["sha256"], "指定音源已被替换，请核对入库记录")
    with tasks.edit_lock(task):
        folder = tasks.local_path(task, task/"results"/"listen")
        clip = funk_review.audition(source, folder, args.from_s, args.to_s, song["duration_s"])
    return dict(task=task.name, file=relative(clip), source=song["path"], from_s=args.from_s,
                to_s=args.to_s, next="选乐句，先决定哪一拍让镜内动作完成、哪一处换镜更有力")


def pilot(args):
    """Keep each audible draft and its exact edit together, without locking the timeline."""
    from tools.funk_render import SR, render

    task = locate(args.task, args.scene)
    with tasks.edit_lock(task):
        folder = current(task, args.version)
        require(not (folder/"cut.json").exists() and not (folder/"frames.csv").exists(),
                "镜表已锁。请用 revise --stage pilot 建新版再试剪")
        edit = tasks.read_json(folder/"edit.json")
        plan = load_plan(task, folder, edit=edit)
        start = args.from_frame
        end = plan["frames"] if args.to_frame is None else args.to_frame
        require(0 <= start < end <= plan["frames"], f"试剪区间须在 [0, {plan['frames']}) 内且非空")
        # Slice the existing exposures. Recompiling partial shots would restart the cadence.
        shots = []
        for shot in plan["shots"]:
            a, b = max(start, shot["start"]), min(end, shot["end"])
            if a < b:
                indices = shot["indices"][a-shot["start"]:b-shot["start"]]
                shots.append(dict(shot, indices=indices, start=a-start, end=b-start,
                                  first=indices[0], last=indices[-1]))
        fps = plan["fps"]
        sample = round(plan["audio_in_s"] * SR) + round(start * SR / fps)
        clip = dict(width=plan["width"], height=plan["height"], fps=fps, frames=end-start,
                    shots=shots, audio=plan["audio"], audio_in_s=sample / SR)
        target = tasks.local_path(task, folder/"pilot"/f"f{start}-{end}-{plan['signature'][:12]}")
        target.parent.mkdir(exist_ok=True)
        movie = tasks.local_path(task, target/"preview.mp4")
        snapshot = tasks.local_path(task, target/"edit.json")
        record = tasks.local_path(task, target/"take.json")
        timing = dict(frames=end-start, fps=fps, start_frame=start, end_frame=end,
                      audio=plan["audio"], audio_start_sample=sample)
        if target.exists():
            require(movie.is_file() and snapshot.is_file() and record.is_file()
                    and tasks.read_json(snapshot) == edit
                    and tasks.read_json(record) == dict(timing, signature=plan["signature"], sha256=sha(movie)),
                    "试剪文件与原记录不符，请保留原样并检查目录")
        else:
            with TemporaryDirectory(dir=target.parent) as tmp:
                stage = Path(tmp)/"pilot"
                render(clip, ROOT, stage/movie.name, preview=True)
                tasks.write_json(stage/snapshot.name, edit)
                tasks.write_json(stage/record.name, dict(timing, signature=plan["signature"],
                                                        sha256=sha(stage/movie.name)))
                stage.rename(target)
        return dict(task=task.name, version=folder.name, file=relative(movie), edit=relative(snapshot),
                    **timing, warnings=plan["warnings"],
                    next="草稿未锁。连听前后乐句，选择留镜或切换。可继续改原草稿，定稿后再 check")


def verified_export(task, folder, mode):
    qc_file = tasks.local_path(task, folder/f"{mode}-qc.json")
    require(qc_file.is_file(), f"{folder.name} 缺少 {mode} 核验报告，请先 verify")
    qc = tasks.read_json(qc_file)
    plan, _ = locked_plan(task, folder)
    require(qc["decoded"] and not qc["errors"] and qc["signature"] == plan["signature"]
            and qc["external"] == mode.startswith("external-"), "核验未通过或与锁定镜表不符")
    scale = 2 if mode.endswith("preview") else 1
    video = qc["video"]
    require(video["frames"] == plan["frames"] and abs(video["fps"] - plan["fps"]) <= .001
            and all(video[k] * scale == plan[k] for k in ("width", "height")),
            "核验报告的尺寸、帧数或帧率与本次复核不符")
    movie = stored(qc["file"])
    require(sha(movie) == qc["sha256"], f"{folder.name} 待复核视频与核验记录不一致")
    if not qc["external"]:
        ref = tasks.read_json(folder/f"{mode}.json")
        require(all(ref[k] == qc[k] for k in ("file", "sha256", "signature")), "渲染记录与核验记录不符")
    info = dict(version=folder.name, file=qc["file"], sha256=qc["sha256"], signature=qc["signature"],
                qc=relative(qc_file), fps=plan["fps"], frames=plan["frames"],
                warnings=plan["warnings"] + qc["warnings"])
    return info, plan, tasks.read_json(folder/"edit.json")


def review(args):
    task = locate(args.task, args.scene)
    mode = ("external-" if args.external else "") + ("master" if args.master else "preview")
    with tasks.edit_lock(task):
        folder = current(task, args.version)
        info, plan, edit = verified_export(task, folder, mode)
        other = old_plan = old_edit = None
        name = f"review-{mode}"
        if args.against is not None:
            old = current(task, args.against)
            require(old != folder, "请对照另一个已核验的版本")
            other, old_plan, old_edit = verified_export(task, old, mode)
            name += f"-vs-{old.name}"
        windows = funk_review.windows(plan, edit, old_plan, old_edit)
        data = dict(schema_version=1, task=task.name, mode=mode, current=info, baseline=other,
                    windows=windows)
        if args.focus:
            from tools import funk_focus
            target = tasks.local_path(task, folder/(name + "-focus"))
            media = tasks.read_json(task/"inputs/media.json")
            focus = funk_focus.write_focus(ROOT, target, data, media, plan, edit, old_plan, old_edit)
            result = dict(task=task.name, version=folder.name, review=relative(target/"focus.json"),
                          guide=relative(target/"focus.md"), pages=len(focus["pages"]),
                          samples=len(focus["samples"]), shots=len(plan["shots"]),
                          next="先听看实际成片，再展开逐镜组图和重点声画窗。生成计划不计入实看。")
            if other:
                result["scope"] = (f"组图、波形偏移和实看范围仅针对 {folder.name}。"
                                   f"要逐镜复核 {old.name}，请互换 --version 与 --against，分开记录。")
            if args.seen:
                seen = tasks.read_json(stored(relative(args.seen)))
                result.update(coverage=funk_focus.coverage(focus, plan, seen),
                              next="按实报范围补看缺口。统计不代表动作对拍或艺术验收。")
            return result
        target = tasks.local_path(task, folder/(name + ("-clips" if args.clips else "")))
        funk_review.write_pack(ROOT, target, data, clips=args.clips)
    return dict(task=task.name, version=folder.name, review=relative(target/"review.json"),
                guide=relative(target/"review.md"), windows=len(windows),
                next="按时间码实际看听并填写本版制作记录，尚未登记审看结论")


def main(scene, label, *, multi_game=False):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=f"{label}放克短片 · 编排、试剪与核验")
    ap.set_defaults(scene=scene)
    cmds = ap.add_subparsers(dest="cmd", required=True)
    p = cmds.add_parser("start", help="建任务、探测可选视频、分析指定音乐")
    p.add_argument("--task", help=f"已登记的空白 {scene} 剪辑任务 ID")
    p.add_argument("--title")
    if multi_game:
        p.add_argument("--game", type=game_name, help="游戏名，支持任意游戏。只有音乐时可留待确定")
        listing = cmds.add_parser("list", help="按当前引擎和游戏查找剪辑任务")
        listing.add_argument("--game", type=game_name, help="只列出指定游戏的任务")
    p.add_argument("--character", default="角色待定")
    p.add_argument("--music", type=Path, required=True)
    p.add_argument("--video", type=Path, action="append", default=[], help="用户提供的官方视频，登记为 official，可重复")
    p.add_argument("--style", default="2d")
    p.add_argument("--skin", default="原皮")
    p = cmds.add_parser("add", help="向已有任务追加来源，默认只供参考")
    p.add_argument("task")
    if multi_game:
        p.add_argument("--game", type=game_name, help="给只录入音乐的任务补充游戏名")
    p.add_argument("file", type=Path)
    p.add_argument("--kind", choices=["official", "capture", "ai", "composite", "reference"],
                   default="reference", help="用户自录实机用 capture，官方片源用 official")
    p = cmds.add_parser("audition", help="按原曲秒数导出原速回听 WAV")
    p.add_argument("task")
    p.add_argument("--from-s", type=float, required=True)
    p.add_argument("--to-s", type=float, required=True)
    for key, label in [("pilot", "锁表前按草稿原速试剪，可取一段有声乐句"),
                       ("check", "检查并锁定该版镜表"), ("render", "渲染预剪或正式横片"),
                       ("verify", "实测导出成片"), ("review", "生成声画回看清单或版本对照"),
                       ("revise", "从选定版本创建返修版本")]:
        p = cmds.add_parser(key, help=label)
        p.add_argument("task")
        p.add_argument("--version", type=int, help="默认最新版本，可传 1、2 等数字")
        if key == "pilot":
            p.add_argument("--from-frame", type=int, default=0, help="草稿起始输出帧，含此帧，默认 0")
            p.add_argument("--to-frame", type=int, help="草稿结束输出帧，不含此帧，默认至末尾")
        if key in ("render", "verify", "review"):
            p.add_argument("--master", action="store_true", help="全尺寸，默认半尺寸试剪")
        if key == "review":
            p.add_argument("--external", action="store_true", help="使用 verify --movie 的外部成片报告")
            p.add_argument("--against", type=int, help="按原曲时间对照另一已核验版本")
            kind = p.add_mutually_exclusive_group()
            kind.add_argument("--clips", action="store_true", help="另存拍点附近的原速声画片段")
            kind.add_argument("--focus", action="store_true", help="逐镜出图，核对画框、音轨与双向切点")
            p.add_argument("--seen", type=Path, help="配合 --focus 核对实际听看范围 JSON，列出遗漏")
        if key == "verify":
            p.add_argument("--movie", type=Path, help="项目中的外部精剪文件，只核参数和解码，需另对剪辑内容")
        if key == "revise":
            p.add_argument("--reason", required=True)
            p.add_argument("--stage", default="edit", help="需复核的最早步骤")
    args = ap.parse_args()
    if args.cmd == "review" and args.seen and not args.focus:
        ap.error("--seen 需要 --focus")
    try:
        handler = {"start": start, "list": list_edits, "add": add, "revise": revise,
                   "audition": audition, "pilot": pilot, "review": review}.get(args.cmd, execute)
        tasks.emit(handler(args))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError, ZeroDivisionError,
            subprocess.CalledProcessError) as exc:
        ap.error(f"请检查输入或镜表字段，{exc}")
