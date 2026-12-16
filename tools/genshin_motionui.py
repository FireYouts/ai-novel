"""Premiere timeline handoff and readback checks for the MotionUI scene."""
import argparse
from pathlib import Path
import subprocess
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import funk_cli as core, novel_tasks as tasks
from tools.funk_cut import require

SCENE = "genshin-motionui"


def timeline(task, folder, plan):
    edit = tasks.read_json(folder / "edit.json")
    clips = []
    for s in plan["shots"]:
        require(s["natural"], "变速光效请先预合成并核准，Premiere 主轨按原速回读")
        clips.append(dict(path=s["path"], source_fps=s["source_fps"], source_in=s["first"],
                          source_out=s["last"] + 1, start=s["start"], end=s["end"],
                          rect=s["rect"], speed=1))
    return dict(sequence=f"{task.name}_{folder.name}_{plan['signature'][:12]}",
                width=plan["width"], height=plan["height"], fps=plan["fps"],
                clips=clips, audio=dict(path=plan["audio"], start=0, end=plan["frames"],
                                      in_sample_48000=round(plan["audio_in_s"] * 48000)),
                marks=edit["beats"])


def handoff(task, folder):
    locked = (folder / "cut.json").exists()
    plan = core.locked_plan(task, folder)[0] if locked else core.load_plan(task, folder)
    sheet = timeline(task, folder, plan)
    phase = "final" if locked else "pilot"
    dest = tasks.local_path(task, folder / f"motionui-{phase}-{plan['signature'][:12]}.json")
    data = dict(task=task.name, phase=phase, signature=plan["signature"], timeline=sheet,
                ranges="zero based, exclusive out", audio_rate=48000)
    if dest.exists():
        require(tasks.read_json(dest) == data, "交接单已更改，请核查")
    else:
        tasks.write_json(dest, data)
    return dict(file=core.relative(dest), sequence=sheet["sequence"], phase=phase,
                next="通过 MotionUI 在 Premiere 新序列执行，按实际时间线独立回读")


def reconcile(task, folder, readback):
    plan, _ = core.locked_plan(task, folder)
    expected = timeline(task, folder, plan)
    sheet = folder / f"motionui-final-{plan['signature'][:12]}.json"
    require(tasks.read_json(sheet)["timeline"] == expected, "正式交接单不匹配")
    actual = tasks.read_json(readback)
    project = core.stored(actual["project"])
    require(project.suffix.lower() == ".prproj" and project.is_relative_to(task),
            "请另存本任务的 Premiere 工程副本")
    for k in ("sequence", "width", "height", "fps", "audio"):
        require(actual[k] == expected[k], f"Premiere 回读不符 {k}")
    require(len(actual["clips"]) == len(expected["clips"]), "主轨镜头数量不符")
    for n, (got, want) in enumerate(zip(actual["clips"], expected["clips"]), 1):
        for key, value in want.items():
            require(got[key] == value, f"主轨第 {n} 镜 {key} 不符，期望 {value}，实际 {got[key]}")
    receipt = dict(signature=plan["signature"], project=actual["project"], project_sha256=core.sha(project),
                   sequence=expected["sequence"], readback=core.relative(readback),
                   readback_sha256=core.sha(readback), clips=len(expected["clips"]))
    target = folder / "motionui-match.json"
    if target.exists():
        require(tasks.read_json(target) == receipt, "已比对其他回读或工程，修改请 revise")
    else:
        tasks.write_json(target, receipt)
    return dict(file=core.relative(target), **receipt)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] not in ("handoff", "reconcile", "accept"):
        if sys.argv[1:2] in (["--help"], ["-h"]):
            print("MotionUI 追加命令: handoff / reconcile / accept，详见各命令 --help")
        if sys.argv[1:2] in (["render"], ["verify"], ["review"]) and "--master" in sys.argv:
            if sys.argv[1] != "review" or "--external" not in sys.argv:
                sys.exit("正式版用 Premiere 导出、accept --movie 核验、review --master --external --focus 复核")
        core.main(SCENE, "原神 MotionUI")
        return
    parser = argparse.ArgumentParser(description="MotionUI 草稿或锁表交接、回读和正式导出验证")
    parser.add_argument("cmd", choices=["handoff", "reconcile", "accept"])
    parser.add_argument("task")
    parser.add_argument("--version", type=int)
    if sys.argv[1] == "reconcile":
        parser.add_argument("--readback", type=Path, required=True)
    if sys.argv[1] == "accept":
        parser.add_argument("--movie", type=Path, required=True)
    args = parser.parse_args()
    try:
        task = core.locate(args.task, SCENE)
        with tasks.edit_lock(task):
            folder = core.current(task, args.version)
            if args.cmd == "handoff":
                result = handoff(task, folder)
            elif args.cmd == "reconcile":
                path = tasks.local_path(folder, args.readback.absolute())
                result = reconcile(task, folder, path)
            else:
                match = tasks.read_json(folder / "motionui-match.json")
                reconcile(task, folder, core.stored(match["readback"]))
                require(args.movie.resolve().is_relative_to(task / "exports" / folder.name),
                        "请在本任务对应版本的 exports 目录导出")
                args.cmd, args.scene, args.master = "verify", SCENE, True
                result = core.execute(args)
            tasks.emit(result)
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
