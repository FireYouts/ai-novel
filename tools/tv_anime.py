"""Modern TV cel animation — board, H3 takes, signed-off edits and playback checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

if __package__:
    from . import novel_tasks as tasks, tv_anime_h3 as h3
else:
    import novel_tasks as tasks
    import tv_anime_h3 as h3

SCENE = "jp-tv-anime"
STYLE = "现代日系 TV 动画赛璐璐"
FPS = 24
ROLES = {"identity", "space", "layout", "action", "state", "continuity"}
EXAMPLE = tasks.ROOT / ".agents/skills" / SCENE / "assets/station.json"
READ, WRITE = tasks.read_json, tasks.write_json


def require(ok, message):
    if not ok:
        raise ValueError(message)


def described(obj, keys, label):
    require(isinstance(obj, dict), f"{label} 需要 JSON 对象")
    for key in keys.split():
        val = obj.get(key)
        require(isinstance(val, str) and val.strip() and val.strip() not in {"待填", "TODO", "待核"},
                f"{label} 缺少 {key}")


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def signature(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def asset(root, name):
    p = Path(name)
    require(not p.anchor and ".." not in p.parts and p.name, f"使用任务内相对路径 {name}")
    return tasks.local_path(root, root / p)


def project(ident):
    root = tasks.task_directory(ident)
    task = READ(root / "task.json")
    flow = tasks.task_workflow(root, task)
    require(root.parent.name == task["scene_id"] == flow["id"] == SCENE and
            task["id"] == ident and "intake" in task["steps"] and flow["version"] == 1,
            "需要 jp-tv-anime v1 制片任务，不能使用维护任务")
    return root


def alignment(shot):
    if not shot.get("last"):
        return "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced."
    return ("How the reference pictures align with the target video — Picture 1 (from Shot 1) "
            "aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) "
            f"aligns with the {shot['frames'] / FPS:.2f}-second mark of the target video.")


def prompt(shot):
    return (alignment(shot) + "\n\nintegrated_multimodal_description: [Shot 1] " + shot["description"].strip()
            + "\noverall_soundscape: " + shot["soundscape"].strip() + "\nnon_diegetic_music: N/A")


def check(board):
    require(board["schema"] == "tv-cel/1" and board["style"] == STYLE, "需要 tv-cel/1 和现代日系 TV 动画赛璐璐")
    require(isinstance(board["shots"], list), "shots 需要按镜序排列的列表")
    described(board["look"], "model line palette shadow light", "美术基准")
    width, height = board["canvas"]
    require(all(type(n) is int and 32 <= n <= 4096 and n % 32 == 0 for n in (width, height)),
            "画布需为 32 的正整数倍且不超过 4096")
    shots = {}
    total = 0
    for s in board["shots"]:
        sid = s["id"]
        require(re.fullmatch("S[0-9]{2,}", sid) and sid not in shots, f"镜号无效或重复 {sid}")
        described(s, "purpose layout start action end first description soundscape", sid)
        if shots:
            prev = next(reversed(shots.values()))
            require(prev["end"] == s["start"], f"{sid} 接镜状态与上镜不一致，跳时或换场请写明同一过渡事件")
        require(isinstance(s["refs"], dict) and s["refs"] and set(s["refs"]) <= ROLES, f"{sid} 参考类型有误")
        for role, ref in s["refs"].items():
            described(ref, "use", f"{sid} {role}")
            if "file" in ref:
                asset(Path("."), ref["file"])
        for key in ("first", "last"):
            if key in s:
                asset(Path("."), s[key])
        n = s["frames"]
        require(type(n) is int and 124 <= n <= 362 and (n - 5) % 17 == 0, f"{sid} 按本机预设取 124、141、158…362 帧")
        a, b = s["use"]
        require(type(a) is type(b) is int and 0 <= a < b <= n, f"{sid} 选段须为 [入帧,出帧) 且不越界")
        require(type(s["seed"]) is int and 0 <= s["seed"] < 2**63, f"{sid} 无效种子")
        require(not re.search(r"\[Shot \d+\]|<Picture |integrated_multimodal_description:|overall_soundscape:|non_diegetic_music:", s["description"] + s["soundscape"]),
                f"{sid} 每镜只填单镜正文和声音，勿添加图像标签或二次包装")
        require(not re.search(r"</?d>", s["soundscape"], re.I), f"{sid} 台词只能写在单镜正文中")
        require(re.search(r"\bcel[- ](?:shad|color)\w+", s["description"], re.I) and "2d" in s["description"].lower(),
                f"{sid} 英文画面正文需明确 2D cel-shaded 或 cel colors 风格")
        lines = s["lines"]
        require(isinstance(lines, list), f"{sid} lines 必须为列表")
        for line in lines:
            described(line, "speaker text", sid)
            x, y = line["frames"]
            require(type(x) is type(y) is int and a <= x < y <= b, f"{sid} 选段截断对白")
        spoken = re.findall(r"<d>\[[^\]\n]+\]\s*(.*?)</d>", s["description"], flags=re.S)
        require([x.strip() for x in spoken] == [line["text"] for line in lines],
                f"{sid} 对白标记内的原文或顺序与 lines 不符")
        require(len(lines) == s["description"].count("<d>") == s["description"].count("</d>"),
                f"{sid} 请逐句配对 <d> 与 lines")
        shots[sid] = s
        total += b - a
    require(board["pilot"] in shots, "请指定真实试拍镜号")
    require(board["edit_frames"] == total, f"实际剪辑共 {total} 帧，检查目标片长及选段")
    return shots


def prepare(root, board, shot):
    from PIL import Image
    described(shot, "key_review", shot["id"])
    require(shot.get("keys_ok") is True, "请先看原图并核准线色、角色、动作和接镜")
    files = {}
    for ref in shot["refs"].values():
        if "file" in ref:
            files[ref["file"]] = digest(asset(root, ref["file"]))
    for key in ("first", "last"):
        if key not in shot:
            continue
        path = asset(root, shot[key])
        with Image.open(path) as im:
            w, h = board["canvas"]
            require(im.format == "PNG" and im.mode == "RGB" and im.n_frames == 1,
                    f"{path} 需单张不透明 RGB PNG")
            require(abs(im.width * h / w - im.height) <= 1 and im.width >= w and im.height >= h,
                    f"{path} 分辨率不足或比例与画布不符，仅允许整数取整的 1 像素误差")
            im.load()
        files[shot[key]] = digest(path)
    if shot.get("last"):
        require(files[shot["first"]] != files[shot["last"]], "首尾图相同，请检查尾帧或改用首帧模式")
    return dict(style=board["style"], look=board["look"], canvas=board["canvas"],
                shot=shot, prompt=prompt(shot), sha256=files)


def version(root, parent):
    folder = asset(root, parent)
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(p.name[1:]) for p in folder.iterdir() if re.fullmatch("v[0-9]+", p.name)]
    path = folder / f"v{max(nums, default=0)+1:03}"
    path.mkdir()
    return path


def probe(path, canvas, frames):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_streams",
                                   "-of", "json", str(path)])
    streams = json.loads(raw)["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    require(video and audio, f"{path} 需要音轨和画面")
    require([video["width"], video["height"]] == canvas and Fraction(video["avg_frame_rate"]) == FPS,
            f"{path} 画幅或帧率不符")
    require(int(video["nb_read_frames"]) == frames, f"{path} 实际帧数与计划 {frames} 不符")
    require(abs(float(audio["duration"]) - frames/FPS) < .10, f"{path} 声画时长不同步")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
                    "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    return dict(frames=frames, fps=FPS, canvas=canvas, audio_hz=int(audio["sample_rate"]),
                channels=audio["channels"], sha256=digest(path))


def review_form(media, items):
    return dict(sha256=media["sha256"], watched=False, listened=False, verdict="pending",
                checks=dict.fromkeys(items.split(), ""), evidence=[], repair="")


def review(path, media, items):
    data = READ(path)
    require(data["sha256"] == media["sha256"], "审片对象已更换")
    require(data["watched"] is True and data["listened"] is True and data["verdict"] == "pass",
            "尚未实看实听并通过")
    described(data["checks"], items, "审片意见")
    require(data["evidence"], "需记录实看片段和具体所见所闻")
    for entry in data["evidence"]:
        described(entry, "seen heard", "审片证据")
        require(type(entry["frame"]) is int and 0 <= entry["frame"] < media["frames"], "证据帧越界")
    return data


TAKE_CHECKS = "identity line_shadow acting contact space speech sound"
FILM_CHECKS = "continuity palette rhythm dialogue mix mute audio_only"


def shoot(root, board, shot):
    sid = shot["id"]
    ready = prepare(root, board, shot)
    if sid != board["pilot"]:
        pilot = next(s for s in board["shots"] if s["id"] == board["pilot"])
        selected(root, board, pilot)
    path = version(root, f"results/{sid}")
    WRITE(path / "input.json", ready)
    width, height = board["canvas"]
    movie = path / "take.mp4"
    try:
        run = h3.render(first=asset(root, shot["first"]), prompt=ready["prompt"], output=movie,
                        last=asset(root, shot["last"]) if shot.get("last") else None,
                        width=width, height=height, frames=shot["frames"], seed=shot["seed"])
        WRITE(path / "render.json", run)
        media = probe(movie, board["canvas"], shot["frames"])
        require(ready == prepare(root, board, shot), f"{sid} 拍摄中原画发生变化")
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        WRITE(path / "failure.json", dict(type=type(exc).__name__, reason=str(exc)[-1800:]))
        raise
    WRITE(path / "media.json", media)
    WRITE(path / "review.json", review_form(media, TAKE_CHECKS))
    return dict(take=str(path), media=media)


def selection(root, board, shot, v):
    sid = shot["id"]
    require(re.fullmatch("v[0-9]{3,}", v), "需指定 v001 等实际版本")
    path = asset(root, f"results/{sid}/{v}")
    ready = prepare(root, board, shot)
    recorded = READ(path / "input.json")
    # Trimming is an editorial decision. Re-select without regenerating the underlying H3 take.
    recorded["shot"]["use"] = shot["use"]
    require(ready == recorded, f"{sid} 生成依据已变化，请复核版本")
    media = READ(path / "media.json")
    require(media["sha256"] == digest(path / "take.mp4"), f"{sid} 样片已变化")
    data = review(path / "review.json", media, TAKE_CHECKS)
    return dict(id=sid, version=v, use=shot["use"], input_hash=signature(ready),
                sha256=media["sha256"], review_hash=signature(data))


def selected(root, board, shot):
    sid = shot["id"]
    path = asset(root, f"results/{sid}/selected.json")
    require(path.is_file(), f"{sid} 未选片，请先完成审片和 select")
    current = READ(path)
    require(current == selection(root, board, shot, current["version"]), f"{sid} 选用后发生变化")
    return current


def edl(root, board):
    rows = []
    for s in board["shots"]:
        item = selected(root, board, s)
        rows.append(item)
    mix = board.get("mix")
    if mix is not None:
        described(mix, "mode file source", "整片外部声音")
        require(mix["mode"] in ("replace", "bed"), "mix.mode 仅 replace 或 bed")
        gain = mix.get("gain_db", 0)
        require(type(gain) in (int, float) and -80 <= gain <= 12, "gain_db 范围 -80 至 12")
        file = asset(root, mix["file"])
        info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                                   "-show_streams", "-of", "json", str(file)]))
        require(info["streams"] and float(info["streams"][0]["duration"]) + 0.01 >= board["edit_frames"]/FPS,
                "请准备从成片零点对齐、覆盖完整时长的混音轨")
        mix = dict(mix, sha256=digest(file))
    return dict(shots=rows, board_hash=signature(board), mix=mix, frames=board["edit_frames"])


def cut(root, board):
    edit = edl(root, board)
    args = ["ffmpeg", "-v", "error", "-nostdin", "-n"]
    filters, streams = [], []
    for i, item in enumerate(edit["shots"]):
        file = asset(root, f"results/{item['id']}/{item['version']}/take.mp4")
        args.extend(["-i", str(file)])
        a, b = item["use"]
        samples = (b-a)*2000
        filters += [
            f"[{i}:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v{i}]",
            f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=start_sample={a*2000}:end_sample={b*2000},"
            f"asetpts=PTS-STARTPTS,apad=whole_len={samples},atrim=end_sample={samples}[a{i}]",
        ]
        streams.append(f"[v{i}][a{i}]")
    n = len(streams)
    filters.append("".join(streams) + f"concat=n={n}:v=1:a=1[v][native]")
    track = "native"
    mix = edit["mix"]
    if mix:
        args.extend(["-i", str(asset(root, mix["file"]))])
        filters.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=end_sample={edit['frames']*2000},"
                       f"asetpts=PTS-STARTPTS,volume={mix.get('gain_db', 0)}dB[ext]")
        if mix["mode"] == "replace":
            filters.append("[native]anullsink")
            track = "ext"
        else:
            filters.append("[native][ext]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96:level=0:latency=1[out]")
            track = "out"
    path = version(root, "exports")
    WRITE(path / "edit.json", edit)
    movie = path / "film.mp4"
    subprocess.run([*args, "-filter_complex", ";".join(filters), "-map", "[v]", "-map", f"[{track}]",
                    "-c:v", "libx264", "-crf", "15", "-r", str(FPS), "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(movie)], check=True)
    media = probe(movie, board["canvas"], edit["frames"])
    WRITE(path / "media.json", media)
    WRITE(path / "review.json", review_form(media, FILM_CHECKS))
    return dict(candidate=str(movie), media=media)


def verify(root, board, v):
    require(re.fullmatch("v[0-9]{3,}", v), "无效成片版本")
    path = asset(root, f"exports/{v}")
    edit = edl(root, board)
    require(READ(path / "edit.json") == edit, "剪辑依据已经变化，重新出片并验收")
    media = probe(path / "film.mp4", board["canvas"], edit["frames"])
    require(media == READ(path / "media.json"), "成片已经变化，请重新出片")
    data = review(path / "review.json", media, FILM_CHECKS)
    receipt = dict(film=f"exports/{v}/film.mp4", media=media, review_hash=signature(data), edit=edit)
    target = path / "delivery.json"
    if target.exists():
        require(READ(target) == receipt, "交付记录已封存，另出新版本")
    else:
        WRITE(target, receipt)
    return receipt


def sample(root):
    """Populate only a fresh, explicitly chosen sample task. Never submit a job here."""
    pairs = [(EXAMPLE, asset(root, "drafts/board.json"))]
    for name in ("look.png", "S01.png", "S02.png", "S02-end.png"):
        pairs.append((EXAMPLE.parent / name, asset(root, "inputs/" + name)))
    require(not any(dst.exists() for _, dst in pairs), "样例目标已存在，保留现有文件")
    for src, dst in pairs:
        dst.parent.mkdir(exist_ok=True)
        with src.open("rb") as source, dst.open("xb") as target:
            shutil.copyfileobj(source, target)
    return dict(board=str(pairs[0][1]), status="needs_key_review")


def inspect(root, target, v, focus):
    """Export an overview, or every frame in a short problem window, plus the uncut mix."""
    require(re.fullmatch("v[0-9]{3,}", v), "需要 v001 等版本号")
    require(target == "film" or re.fullmatch("S[0-9]{2,}", target), "指定镜号或 film")
    parent = "exports" if target == "film" else f"results/{target}"
    folder = asset(root, f"{parent}/{v}")
    movie = folder / ("film.mp4" if target == "film" else "take.mp4")
    media = READ(folder / "media.json")
    require(digest(movie) == media["sha256"], "审片文件已变化")
    n = media["frames"]
    if focus:
        a, b = focus
        require(0 <= a < b <= n and b-a <= 24, "逐帧窗口须在片内且不超过 24 帧")
        frames = list(range(a, b))
    else:
        frames = sorted({round((n-1)*i/15) for i in range(16)})
    out = version(root, f"revisions/inspect/{target}/{v}")
    indices = "+".join(f"eq(n\\,{i})" for i in frames)
    scale = "384:216:force_original_aspect_ratio=decrease"
    vf = f"select={indices},scale={scale},pad=384:216:(ow-iw)/2:(oh-ih)/2,tile=4x{(len(frames)+3)//4}"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-n", "-i", str(movie),
                    "-map", "0:v", "-vf", vf, "-frames:v", "1", "-q:v", "2", str(out / "frames.jpg"),
                    "-map", "0:a:0", "-ac", "2", "-ar", "48000", str(out / "sound.wav")], check=True)
    mapping = dict(source=movie.relative_to(root).as_posix(), sha256=media["sha256"],
                   columns=4, frames=frames, seconds=[round(i/FPS, 4) for i in frames])
    WRITE(out / "index.json", mapping)
    return dict(mapping, evidence=str(out))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("doctor").add_argument("--nodes", action="store_true", help="用本机 ComfyUI 验图，不采样")
    cmds.add_parser("example", help="校验站台样例并打印可提交的正向文本")
    view = cmds.add_parser("inspect", help="生成带索引的审片图及整段声音，不自动判定")
    view.add_argument("task")
    view.add_argument("target", help="S01 等镜号或 film")
    view.add_argument("version")
    view.add_argument("--focus", nargs=2, type=int, metavar=("START", "STOP"))
    for key in ("sample", "check", "prepare", "shoot", "select", "cut", "verify"):
        p = cmds.add_parser(key)
        p.add_argument("task")
        if key in ("prepare", "shoot", "select"):
            p.add_argument("shot")
        if key in ("select", "verify"):
            p.add_argument("version")
    args = parser.parse_args()
    cmd = args.action
    if cmd == "doctor":
        info = h3.validate_local() if args.nodes else h3.doctor()
        for name in ("ffmpeg", "ffprobe"):
            info[name] = shutil.which(name)
            if not info[name]:
                info["errors"].append(f"缺少 {name}")
        if info["ffmpeg"]:
            enc = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"])
            if not all(c in enc for c in (b"libx264", b" aac ")):
                info["errors"].append("缺少 libx264 或 AAC 编码器")
        from importlib.util import find_spec
        if not find_spec("PIL"):
            info["errors"].append("缺少 Pillow")
        info["ok"] = not info["errors"]
        tasks.emit(info)
        return 0 if info["ok"] else 1
    if cmd == "example":
        board = READ(EXAMPLE)
    else:
        root = project(args.task)
        if cmd == "sample":
            tasks.emit(sample(root))
            return 0
        if cmd == "inspect":
            tasks.emit(inspect(root, args.target, args.version, args.focus))
            return 0
        board = READ(asset(root, "drafts/board.json"))
    shots = check(board)
    if cmd in ("example", "check"):
        result = dict(frames=board["edit_frames"], seconds=board["edit_frames"]/FPS,
                      prompts={sid: prompt(s) for sid, s in shots.items()})
    elif cmd == "cut":
        result = cut(root, board)
    elif cmd == "verify":
        result = verify(root, board, args.version)
    else:
        require(args.shot in shots, "未知镜号")
        s = shots[args.shot]
        if cmd == "prepare":
            result = prepare(root, board, s)
        elif cmd == "shoot":
            result = shoot(root, board, s)
        else:
            result = selection(root, board, s, args.version)
            WRITE(asset(root, f"results/{args.shot}/selected.json"), result)
    tasks.emit(result)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"TV anime: {error}")
