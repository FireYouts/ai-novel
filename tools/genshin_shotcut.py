"""Game GMVs via Shotcut MCP. MLT in/out values use project frames."""
import argparse
from fractions import Fraction
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import funk_cli as core, novel_tasks as tasks
from tools.funk_cut import require
from tools.shotcut_stdio import connect

SCENE = "genshin-shotcut"


def mlt_in(first, rate, fps):
    # MLT avformat samples the nearest source frame, rounding half up.
    # Start at the leading edge of that frame's exposure on the project grid.
    if rate >= fps:
        return math.floor(first * fps / rate + 0.5)
    return max(0, math.ceil(Fraction((2 * first - 1) * fps, 2) / Fraction(str(rate))))


def timeline(plan, media, edit):
    clips = []
    fps = plan["fps"]
    for s in plan["shots"]:
        require(s["natural"], "主轨只用原速素材，变速光效须先合成核准")
        v = media["videos"][s["src"]]
        x, y, w, h = s["rect"]
        require(w * plan["height"] == h * plan["width"], "主轨裁切须保持画布比例")
        crop = dict(left=x, top=y, right=v["width"]-x-w, bottom=v["height"]-y-h)
        clips.append(dict(track="V1", path=str(core.stored(s["path"])), start=s["start"],
                          length=s["end"]-s["start"], caption=s["title"], crop=crop,
                          offset=mlt_in(s["first"], s["source_fps"], fps)))
    offset = plan["audio_in_s"] * fps
    require(abs(offset-round(offset)) < 1e-6, "音乐入点不在整帧，先用采样精确的混音")
    clips.append(dict(track="A1", path=str(core.stored(plan["audio"])), start=0,
                      length=plan["frames"], caption="音乐", offset=round(offset)))
    markers = [(b["frame"], b["event"]) for b in edit["beats"]]
    return clips, sorted(markers)


def operations(clips, markers):
    ops = [dict(op="update_track", track="V1", muted=True)]
    for i, c in enumerate(clips):
        ops.append(dict(op="add_clip", track=c["track"], path=c["path"], caption=c["caption"],
                        in_frame=c["offset"], out_frame=c["offset"]+c["length"]-1))
        if any(c.get("crop", {}).values()):
            ops.append(dict(op="add_filter", target="clip", track="V1", item_index=i,
                            service="crop", properties=c["crop"]))
    ops.extend(dict(op="add_marker", start_frame=f, text=t) for f, t in markers)
    require(len(ops) <= 500, "工程超出单次操作上限，请按乐句拆分")
    return ops


def reconcile(state, plan, clips, markers):
    require(state["shotcut_editable"] and not state["missing_resources"], "工程不可编辑或缺少素材")
    require(state["duration_frames"] == plan["frames"], "工程总长不符")
    for k in ("width", "height", "fps"):
        require(float(state["profile"][k]) == plan[k], f"工程参数不符 {k}")
    tracks = state["tracks"]
    require([t["name"] for t in tracks] == ["V1", "A1"], "轨道不符")
    require(not state["filters"] and not state["links"] and not state["subtitles"], "发现额外效果或字幕")
    for t, hide in zip(tracks, ("2", "1")):
        require(not t["filters"] and t["properties"].get("hide") == hide, "混音或轨道效果不符")
        items = [c for c in clips if c["track"] == t["name"]]
        require(len(items) == len(t["items"]), "素材数量不符")
        for c, item in zip(items, t["items"]):
            label = c["caption"]
            require(item["type"] == "clip" and Path(item["resource"]).resolve() == Path(c["path"]),
                    f"片源不符 {label}")
            require((item["start_frame"], item["duration_frames"], item["in_frame"], item["out_frame"]) ==
                    (c["start"], c["length"], c["offset"], c["offset"]+c["length"]-1), f"入出点不符 {label}")
            filters = item["filters"]
            if any(c.get("crop", {}).values()):
                require(len(filters) == 1 and filters[0]["service"] == "crop" and filters[0]["enabled"]
                        and all(int(filters[0]["properties"][k]) == v for k,v in c["crop"].items()),
                        f"裁切不符 {label}")
            else:
                require(not filters, f"出现额外滤镜 {label}")
    require(sorted((m["start_frame"], m["text"]) for m in state["markers"]) == markers, "标记不符")


def assemble(call, plan, project, clips, markers, *, game=None):
    path = str(project)
    z = call("create_project", project_path=path, width=plan["width"], height=plan["height"],
             fps_num=plan["fps"], fps_den=1, tracks=[dict(kind="audio", name="A1")],
             notes=f"游戏 · {game}" if game else "")
    call("edit_project", project_path=path, expected_revision=z["revision"],
         operations=operations(clips, markers), timeout_seconds=120)


def readback(call, plan, project, clips, markers):
    state = call("inspect_project", path=str(project), limit=500)
    require(state["revision"] == core.sha(project), "工程修订号不一致")
    reconcile(state, plan, clips, markers)
    return state

def project_for(task, folder, plan, call, runtime):
    project = folder / f"Shotcut-{plan['signature'][:12]}.mlt"
    media = tasks.read_json(task/"inputs/media.json")
    args = timeline(plan, media, tasks.read_json(folder/"edit.json"))
    if not project.exists():
        with tempfile.TemporaryDirectory(dir=runtime) as tmp:
            copy = Path(tmp)/project.name
            assemble(call, plan, copy, *args, game=media.get("game"))
            readback(call, plan, copy, *args)
            shutil.copyfile(copy, project)
    state = readback(call, plan, project, *args)
    return project, state


def pilot(call, project, state, first, end, runtime):
    require(0 <= first < end <= state["duration_frames"] and end-first <= state["profile"]["fps"]*30,
            "试剪区间按帧左闭右开，最长 30 秒")
    dest = project.with_name(f"{project.stem}-{first}-{end}.mp4")
    require(not dest.exists(), "该试剪已存在")
    with tempfile.TemporaryDirectory(dir=runtime) as tmp:
        # MCP stores managed previews and locks beside the project.
        copy = Path(tmp)/project.name
        shutil.copyfile(project, copy)
        res = call("render_review_clip", project_path=str(copy), expected_revision=state["revision"],
                   in_frame=first, out_frame=end-1)
        require(res["duration_frames"] == end-first, "试剪长度不符")
        shutil.copyfile(res["path"], dest)
    return dict(project=core.relative(project), revision=state["revision"], file=core.relative(dest))


def export(call, project, state, dest):
    require(not dest.exists(), "已有成片，请另存新版本")
    dest.parent.mkdir(parents=True, exist_ok=True)
    job = call("start_render", project_path=str(project), expected_revision=state["revision"],
               output_path=str(dest), preset="h264-high", consumer_properties={"ar":48000, "ab":"320k"})
    while True:
        status = call("render_status", job_id=job["job_id"], detail="summary")
        if status["status"] not in ("running", "queued"):
            break
        time.sleep(2)
    require(status["status"] == "completed", f"Shotcut 渲染异常 {status}")
    require(core.sha(project) == state["revision"], "导出期间工程已修改")
    return dict(job_id=job["job_id"], revision=state["revision"], file=core.relative(dest),
                sha256=core.sha(dest), preset="h264-high", status=status["status"])


def run(args):
    task = core.locate(args.task, SCENE)
    runtime = args.runtime.resolve(strict=True)
    with tasks.edit_lock(task):
        folder = core.current(task, args.version)
        if args.cmd == "analyze":
            dest = folder/"candidates.json"
            env = dict(os.environ, TORCH_HOME=str(runtime/"torch"), PYTHONUTF8="1")
            subprocess.run([runtime/"beat/Scripts/python.exe", Path(__file__).with_name("shotcut_analyze.py"),
                            task/"inputs/media.json", dest], cwd=core.ROOT, env=env, check=True)
            return dict(file=core.relative(dest))
        final = args.cmd in ("export", "accept")
        plan = core.locked_plan(task, folder)[0] if final else core.load_plan(task, folder)
        with connect(runtime) as call:
            if args.cmd == "pilot":
                project, state = project_for(task, folder, plan, call, runtime)
                end = args.end if args.end is not None else min(args.first+plan["fps"]*30, plan["frames"])
                return pilot(call, project, state, args.first, end, runtime)
            project = folder / f"Shotcut-{plan['signature'][:12]}.mlt"
            require(project.is_file(), "请先用 pilot 组接并试听本版")
            project, state = project_for(task, folder, plan, call, runtime)
            if args.cmd == "inspect":
                return dict(project=core.relative(project), revision=state["revision"], frames=state["duration_frames"])
            dest = task/"exports"/folder.name/"master.mp4"
            proof = folder/"shotcut-export.json"
            if args.cmd == "export":
                require(not proof.exists(), "已有导出记录")
                tasks.write_json(folder/"readback.json", state)
                receipt = export(call, project, state, dest)
                receipt.update(signature=plan["signature"], project=core.relative(project))
                tasks.write_json(proof, receipt)
            record = tasks.read_json(proof)
            require(record["signature"] == plan["signature"] and record["sha256"] == core.sha(dest)
                    and record["revision"] == state["revision"] == tasks.read_json(folder/"readback.json")["revision"],
                    "成片、工程或锁表在导出后改变")
    args.cmd, args.scene, args.master, args.movie = "verify", SCENE, True, dest
    return core.execute(args)


def main():
    extra = ("analyze", "pilot", "inspect", "export", "accept")
    if sys.argv[1:2] in (["--help"], ["-h"]):
        print("Shotcut MCP: analyze / pilot [--first F --end F] / inspect / export / accept")
    if len(sys.argv) < 2 or sys.argv[1] not in extra:
        if sys.argv[1:2] in (["render"], ["verify"]):
            sys.exit("用 pilot 预览、export 渲染并核验、accept 复核")
        if sys.argv[1:2] == ["review"] and not {"--master", "--external"}.issubset(sys.argv):
            sys.exit("请用 review 任务 --master --external --focus")
        core.main(SCENE, "游戏 A 版 Shotcut ", multi_game=True)
        return
    parser = argparse.ArgumentParser(description="Shotcut A 版实机组接与回读")
    parser.add_argument("cmd", choices=extra)
    parser.add_argument("task")
    parser.add_argument("--version", type=int)
    parser.add_argument("--runtime", type=Path, default=os.getenv("GENSHIN_RUNTIME", "E:/AI/GenshinFunkRuntime"))
    if sys.argv[1] == "pilot":
        parser.add_argument("--first", type=int, default=0)
        parser.add_argument("--end", type=int)
    try:
        tasks.emit(run(parser.parse_args()))
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
