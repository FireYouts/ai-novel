"""《绝区零》动画短视频。项目根目录下运行 py -3 tools/zzz_shorts.py -h。"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import novel_tasks as tasks

SCENE = "zzz-shorts"
SKILLS = tasks.ROOT / ".agents/skills"
WRITER = SKILLS / "write-zzz-shorts/scripts"
STUDIO = SKILLS / "produce-cn-shorts/scripts"
COMFY = Path(os.getenv("ZZZ_COMFY_DIR") or r"E:\ComfyUI-aki-v1\ComfyUI-aki-v1.7\ComfyUI").resolve()
WAN_PY = Path(os.getenv("ZZZ_WAN_PYTHON") or COMFY.parent / "python/python.exe")
TTS = Path(os.getenv("INDEXTTS_HOME") or r"E:\Tool\index-tts-windows").resolve()
TTS_PY = Path(os.getenv("ZZZ_TTS_PYTHON") or TTS / ".venv/Scripts/python.exe")


def run(*args, capture=False):
    proc = subprocess.run([str(a) for a in args], check=True,
                          stdout=subprocess.PIPE if capture else None)
    if capture:
        return proc.stdout.decode("utf-8", "replace")


def script(name, *args, python=sys.executable):
    run(python, "-B", "-s", STUDIO / (name + ".py"), *args)


def doctor():
    """Probe independent routes without loading weights or generating shots."""
    def media():
        for exe in ("ffmpeg", "ffprobe"):
            print(shutil.which(exe), run(exe, "-version", capture=True).splitlines()[0])
        enc = run("ffmpeg", "-hide_banner", "-encoders", capture=True)
        if not all(f" {name} " in enc for name in ("libx264", "aac")):
            raise ValueError("需要 libx264 和 AAC 编码器")

    def wan():
        print(COMFY, WAN_PY, flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp) / "pilot.json"
            run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=256x144",
                "-frames:v", "1", job.with_name("key.png"))
            job.write_text(json.dumps(dict(stage="trial", shots=[
                dict(id="S01", start="key.png", seconds=1, seed=1, prompt="test chart")
            ])), encoding="utf-8")
            script("wan_local", job, "--comfy", COMFY, "--check", python=WAN_PY)

    def tts():
        print(TTS, TTS_PY, flush=True)
        script("voice", "--check-engine", python=TTS_PY)

    print(f"工程盘可用 {shutil.disk_usage(tasks.ROOT).free / 2**30:.1f} GiB")
    failures = []
    for label, fn in [("FFmpeg", media), ("Wan", wan), ("IndexTTS 2", tts)]:
        try:
            fn()
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            failures.append(f"{label} 未通过 {exc}")
    if failures:
        raise ValueError("\n".join(failures))


def task_path(ident):
    path = tasks.task_directory(ident)
    task = tasks.read_json(path / "task.json")
    if (path.parent.name != SCENE or task["scene_id"] != SCENE or task["id"] != ident
            or "intake" not in task["steps"] or tasks.task_workflow(path, task)["id"] != SCENE):
        raise ValueError("请指定 zzz-shorts 制片任务，排除维护任务")
    return path


def prepare(task, source):
    data = tasks.read_json(source)
    revision = data["revision"]
    if not re.fullmatch(r"r[0-9]{2,}", revision):
        raise ValueError("revision 使用 r01、r02 等版本号")
    project = tasks.local_path(task, task / "drafts" / revision)
    if project.exists():
        raise ValueError(f"{project} 已存在，继续使用该目录或更换 revision")
    project.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=project.parent) as tmp:
        staging = Path(tmp) / revision
        story = staging / "handoff.json"
        summary = json.loads(run(sys.executable, "-B", WRITER / "handoff.py",
                                 source, "--freeze", story, capture=True))
        if tasks.read_json(story)["revision"] != revision:
            raise ValueError("交接版本发生变化")
        result = json.loads(run(sys.executable, "-B", STUDIO / "prepare.py", story, capture=True))
        staging.rename(project)
    tasks.emit({**result, "project": str(project), "handoff": summary})


def voice(project, args):
    config = project / "voices.json"
    settings = tasks.read_json(config)
    synth = any(row.get("mode") == "indextts2" for row in settings["actors"].values())
    options = [] if args.mode == "check" else ["--" + args.mode]
    for key in args.redo:
        options.extend(["--redo", key])
    script("voice", project / "handoff.json", config, "--out", project / "vo",
           "--edit", project / "edit.json", *options,
           python=TTS_PY if synth and args.mode == "generate" else sys.executable)


def wan(project, args):
    job = project / (args.stage + "-job.json")
    shots = project / "shots"
    story = project / "handoff.json"
    d = tasks.read_json(story)
    trial = d["trial"]
    ids = [s["id"] for s in d["shots"] if s["id"] != trial]
    batch = args.stage == "batch"
    if batch and not ids:
        raise ValueError("单镜工程无需批次")
    spec = tasks.read_json(job)
    selected = [s["id"] for s in spec["shots"]]
    # A mixed production can use supplied clips, or rerender only one failed shot.
    expected = [key for key in ids if key in selected] if batch else [trial]
    if (spec.get("stage") != ("production" if batch else "trial")
            or not selected or selected != expected):
        raise ValueError("任务阶段或镜号与冻结交接表不符")
    options = ["--batch-size", args.batch_size]
    if args.mode == "plan":
        return script("wan_local", job, "--plan", *options)
    if args.mode == "check":
        options.append("--check")
    else:
        if shots.exists():
            options.append("--resume")
        if batch:
            script("review", "trial-check", story, project / "trial.json")
            options.extend(["--handoff", story, "--trial-review", project / "trial.json"])
    script("wan_local", job, "--comfy", COMFY, "--out", shots, *options, python=WAN_PY)


def post(project, movie, args):
    edit = project / "edit.json"
    if args.command == "export":
        options = []
        if args.draft:
            options.append("--draft")
        if args.check:
            options.append("--check-only")
        if args.burn_font:
            options.extend(["--burn-font", args.burn_font])
        script("assemble", edit, movie, *options)
        return
    if args.mode.startswith("trial-"):
        params = [project / "handoff.json", project / "trial.json"]
        if args.mode == "trial-new":
            trial = tasks.read_json(params[0])["trial"]
            shot = next(s for s in tasks.read_json(edit)["shots"] if s["id"] == trial)
            params.extend([shot["file"], "--route", shot["route"], "--basis", shot.get("basis", "")])
            if shot.get("raw"):
                params.extend(["--raw", shot["raw"]])
    else:
        params = [edit]
        if args.mode.startswith("final-"):
            params.append(movie)
    script("review", args.mode, *params)


def main():
    os.environ.update(PYTHONUTF8="1", INDEXTTS_HOME=str(TTS))
    if os.getenv("ZZZ_FFMPEG_BIN"):
        os.environ["PATH"] = os.environ["ZZZ_FFMPEG_BIN"] + os.pathsep + os.environ.get("PATH", "")
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    cmd.add_parser("doctor", help="预检编码器、Wan 和配音环境，不推理")
    start = cmd.add_parser("start", help="新建制片任务")
    start.add_argument("--title", required=True)
    start.add_argument("--goal", default="按简报制作绝区零动画短视频")
    prep = cmd.add_parser("prepare", help="按交接表 revision 冻结并初始化工程")
    prep.add_argument("task")
    prep.add_argument("source", type=Path)
    for name, desc in [("voice", "配音与实测"), ("wan", "镜头计划、预检与生成"),
                       ("review", "创建或校验审片记录"), ("export", "合成 MP4 和字幕")]:
        sub = cmd.add_parser(name, help=desc)
        sub.add_argument("task")
        sub.add_argument("revision")
        if name == "voice":
            sub.add_argument("mode", choices=["check", "inspect", "generate"])
            sub.add_argument("--redo", action="append", default=[])
        if name == "wan":
            sub.add_argument("stage", choices=["pilot", "batch"])
            sub.add_argument("mode", choices=["plan", "check", "generate"])
            sub.add_argument("--batch-size", type=int, default=1)
        if name in ("review", "export"):
            sub.add_argument("--name", default="film", help="导出文件主名，不含扩展名")
        if name == "review":
            sub.add_argument("mode", choices=["trial-new", "trial-check", "new", "check",
                                              "final-new", "final-check"])
        if name == "export":
            sub.add_argument("--check", action="store_true")
            sub.add_argument("--draft", action="store_true")
            sub.add_argument("--burn-font")
    args = parser.parse_args()
    if args.command == "doctor":
        return doctor()
    if args.command == "start":
        args.scene, args.work_id = SCENE, None
        return tasks.new_task(args)
    task = task_path(args.task)
    if args.command == "prepare":
        return prepare(task, args.source)
    if not re.fullmatch(r"r[0-9]{2,}", args.revision):
        parser.error("请指定版本号，如 r01")
    project = tasks.local_path(task, task / "drafts" / args.revision)
    if tasks.read_json(project / "handoff.json")["revision"] != args.revision:
        parser.error("工程版本与交接表不符")
    if args.command == "voice":
        return voice(project, args)
    if args.command == "wan":
        return wan(project, args)
    if not re.fullmatch(r"[\w-]+", args.name):
        parser.error("导出主名只用文字、数字、下划线或连字符")
    movie = tasks.local_path(task, task / "exports" / args.revision / (args.name + ".mp4"))
    post(project, movie, args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode or 1)
    except (KeyError, TypeError, ValueError, OSError, StopIteration) as exc:
        sys.exit(f"动画工作流中止 {exc}")
