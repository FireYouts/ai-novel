"""Modern TV cel animation — board, H3 takes, signed-off edits and playback checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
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
EXAMPLE_V2 = EXAMPLE.with_name("station-v2.json")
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


def planning():
    if __package__:
        from . import tv_anime_plan
    else:
        import tv_anime_plan
    return tv_anime_plan


def natural(root):
    # Only an explicit feature in the bound snapshot upgrades a production.
    snapshot = asset(root, "workflow.snapshot.json")
    if not snapshot.is_file() or "natural_direction" not in (flow := READ(snapshot)):
        return False
    require(direction().staging.enabled(flow), "未识别的自然演出版本")
    return True


def direction():
    if __package__:
        from . import tv_anime_natural
    else:
        import tv_anime_natural
    return tv_anime_natural


def project(ident):
    root = tasks.task_directory(ident)
    task = READ(root / "task.json")
    flow = tasks.task_workflow(root, task)
    require(root.parent.name == task["scene_id"] == flow["id"] == SCENE and
            task["id"] == ident and "intake" in task["steps"] and flow["version"] in (1, 2, 3),
            "需要 jp-tv-anime V1–V3 制片任务，不能使用维护任务")
    return root


def alignment(shot):
    if not shot.get("last"):
        return "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced."
    return ("How the reference pictures align with the target video — Picture 1 (from Shot 1) "
            "aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) "
            f"aligns with the {shot['frames'] / FPS:.2f}-second mark of the target video.")


def prompt(shot):
    if shot.get("engine", {}).get("mode") == "External":
        return ""
    if shot.get("engine", {}).get("mode") == "Ref2VA":
        return "\n\n".join(f"{k}: {v.strip()}" for k, v in (
            ("subject_definitions", shot["subject_definitions"]), ("summary", shot["summary"]),
            ("retention_analysis", shot["retention_analysis"]),
            ("detailed_description", "[Shot 1] " + shot["description"].strip()),
            ("overall_soundscape", shot["soundscape"]), ("non_diegetic_music", "N/A")))
    return (alignment(shot) + "\n\nintegrated_multimodal_description: [Shot 1] " + shot["description"].strip()
            + "\noverall_soundscape: " + shot["soundscape"].strip() + "\nnon_diegetic_music: N/A")


GROUPS = ("ref_images", "ref_videos", "ref_audios")


def external_source(path, canvas, frames):
    """Accept a finished render, never execute scripts supplied on a board."""
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames",
                                   "-show_streams", "-of", "json", str(path)])
    streams = json.loads(raw)["streams"]
    video = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    require(len(video) == 1 and len(audio) <= 1, "渲染源片需单视频流，原声至多一轨")
    v = video[0]
    require([v["width"], v["height"]] == canvas and int(v["nb_read_frames"]) == frames,
            "渲染源片画幅或帧数与分镜不符")
    require(all(v[k] != "0/0" and Fraction(v[k]) == FPS for k in ("avg_frame_rate", "r_frame_rate")),
            "渲染源片需要恒定 24 fps")
    if audio:
        require(abs(float(audio[0]["duration"]) - frames/FPS) < .10, "渲染源片音画不同步")
    return dict(codec=v["codec_name"], audio="original" if audio else "silence")


def import_render(root, ready, movie):
    shot = ready["shot"]
    path = asset(root, shot["source"])
    meta = ready["source_media"]
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-xerror", "-i", str(path)]
    if meta["audio"] == "silence":
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v:0",
                "-map", "1:a:0", "-t", str(shot["frames"]/FPS)]
    else:
        cmd += ["-map", "0:v:0", "-map", "0:a:0"]
    cmd += (["-c:v", "copy"] if meta["codec"] == "h264" else
            ["-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p"])
    subprocess.run([*cmd, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(movie)],
                   check=True)
    return dict(mode="External", source=shot["source"], sha256=ready["sha256"][shot["source"]], **meta)


def cels():
    if __package__:
        from . import tv_anime_cels
    else:
        import tv_anime_cels
    return tv_anime_cels


def shot_profile(shot, root=None):
    """Resolve an implicit sampler using the shot's own workflow, including legacy boards."""
    if "engine" not in shot:  # tv-cel/1 had no engine field.
        return h3.profile(sampler="turbo")
    engine = shot["engine"]
    if engine == {"mode": "FL2VA"} and root is not None:
        snapshot = asset(root, "workflow.snapshot.json")
        if snapshot.is_file():
            defaults = READ(snapshot).get("fl2va")
            if defaults is None:  # Implicit FL2VA in snapshots through V3.5.
                return h3.profile(sampler="turbo")
            return h3.profile(sampler=defaults["sampler"], steps=defaults["steps"])
    return h3.profile(**engine)


def inputs(s, root=None):
    """Map explicit, numbered model inputs. Artistic refs stay outside this graph."""
    def resolve(name):
        asset(root if root is not None else Path("."), name)
        return asset(root, name) if root is not None else Path(name).name

    engine = shot_profile(s, root)
    if "guides" in s:
        guides = s["guides"]
        require(isinstance(guides, list) and guides and all(
            isinstance(g, dict) and set(g) == {"frame", "file"} and isinstance(g["file"], str)
            for g in guides), "中间姿势按顺序填写 frame 和 file")
        engine["guides"] = [dict(frame=g["frame"], file=resolve(g["file"])) for g in guides]
    for key in GROUPS:
        require(isinstance(s.get(key, []), list), f"{key} 需要文件路径列表")
    return dict(**engine, first=resolve(s["first"]) if "first" in s else None,
                last=resolve(s["last"]) if "last" in s else None,
                **{k: [resolve(f) for f in s.get(k, [])] for k in GROUPS})


def shot_canvas(board, shot):
    canvas = shot.get("canvas", board["canvas"])
    if "canvas" in shot:
        require(board["schema"] == "tv-cel/2" and "master" in board
                and isinstance(canvas, list) and len(canvas) == 2
                and all(type(n) is int and 32 <= n <= 4096 and n % 32 == 0 for n in canvas)
                and canvas[0] * board["canvas"][1] == canvas[1] * board["canvas"][0],
                "单镜画幅需要 V2 母版、同一比例和 32 倍数边长")
    return canvas


def check_master(board, ids):
    master = board["master"]
    require(isinstance(master, dict) and isinstance(master.get("canvas"), list)
            and len(master["canvas"]) == 2, "母版需填写宽高")
    w, h = master["canvas"]
    x, y = board["canvas"]
    require(board["schema"] == "tv-cel/2" and
            all(type(n) is int and 32 <= n <= 4096 and n % 2 == 0 for n in (w, h))
            and w*y == h*x, "母版需同一比例、偶数边长且不超过 4096")
    colors = master.get("source_rgb", {})
    require(isinstance(colors, dict), "模型源片校色需按镜号填写")
    for sid, matrix in colors.items():
        require(sid in ids, "校色镜号不在本次剪辑中")
        cels().color_filter(matrix)
    areas = master.get("static_areas", {})
    require(isinstance(areas, dict), "固定背景按镜号列矩形")
    for sid, rects in areas.items():
        require(sid in ids and isinstance(rects, list) and rects,
                "固定背景需要有效镜号与矩形")
        a, b = next(s["use"] for s in board["shots"] if s["id"] == sid)
        for rect in rects:
            require(isinstance(rect, list) and len(rect) in (4, 5) and
                    (len(rect) == 4 or (type(rect[4]) is int and 0 <= rect[4] < b-a)) and
                    all(type(n) is int and n % 2 == 0 for n in rect[:4]) and
                    0 <= rect[0] < rect[2] <= w and 0 <= rect[1] < rect[3] <= h,
                    "背景区域填母版偶数坐标，可选第 5 项为选段内起帧，均不能越界")


def check(board):
    v2 = board["schema"] == "tv-cel/2"
    require((v2 or board["schema"] == "tv-cel/1") and board["style"] == STYLE,
            "需要 tv-cel/1 或 tv-cel/2 和现代日系 TV 动画赛璐璐")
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
        described(s, "purpose layout start action end description soundscape", sid)
        if v2:
            described(s["engine"], "mode", sid)
        else:
            require(not any(k in s for k in ("engine", "guides", "canvas", *GROUPS)), "多参和选档须使用 tv-cel/2")
        mode = s.get("engine", {}).get("mode")
        multi, external = mode == "Ref2VA", mode == "External"
        if not external:
            require("source" not in s, f"{sid} 只有 External 可填写渲染源片 source")
        if external:
            require(set(s["engine"]) == {"mode"} and not any(
                k in s for k in ("first", "last", "guides", "seed", *GROUPS)),
                f"{sid} 外部渲染不接 H3 采样参数、首尾帧或模型参考")
            described(s, "source", sid)
            asset(Path("."), s["source"])
            require(Path(s["source"]).suffix.lower() in (".mp4", ".mov"), "渲染源片须为 MP4 或 MOV")
        elif multi:
            described(s, "subject_definitions summary retention_analysis", sid)
            require(re.match(r"^\[[a-zA-Z -]+\]", s["summary"]), "Ref2VA summary 需以任务类型方括号开头")
        else:
            described(s, "first", sid)
            require(not re.search(r"<(?:Picture|Video|Audio)\b", s["description"] + s["soundscape"], re.I),
                    f"{sid} FL2VA 不要手填参考标签")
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
        if external:
            require(type(n) is int and n > 0, f"{sid} 源片帧数须为正整数")
        else:
            minimum = 56 if v2 and not multi else 124
            require(type(n) is int and minimum <= n <= 362 and (n - 5) % 17 == 0,
                    f"{sid} 按本机预设取 {minimum} 至 362 帧，步长 17")
        a, b = s["use"]
        require(type(a) is type(b) is int and 0 <= a < b <= n, f"{sid} 选段须为 [入帧,出帧) 且不越界")
        require(external or (type(s["seed"]) is int and 0 <= s["seed"] < 2**63), f"{sid} 无效种子")
        require(external or not re.search(r"\[Shot \d+\]|integrated_multimodal_description:|overall_soundscape:|non_diegetic_music:|detailed_description:", s["description"] + s["soundscape"]),
                f"{sid} 每镜只填单镜正文和声音，勿添加图像标签或二次包装")
        require(not re.search(r"</?d>", s["soundscape"], re.I), f"{sid} 台词只能写在单镜正文中")
        require(external or (re.search(r"\bcel[- ](?:shad|color)\w+", s["description"], re.I) and "2d" in s["description"].lower()),
                f"{sid} 英文画面正文需明确 2D cel-shaded 或 cel colors 风格")
        lines = s["lines"]
        require(isinstance(lines, list), f"{sid} lines 必须为列表")
        for line in lines:
            described(line, "speaker text", sid)
            x, y = line["frames"]
            require(type(x) is type(y) is int and a <= x < y <= b, f"{sid} 选段截断对白")
        if not external:
            spoken = re.findall(r"<d>\[[^\]\n]+\]\s*(.*?)</d>", s["description"], flags=re.S)
            require([x.strip() for x in spoken] == [line["text"] for line in lines],
                    f"{sid} 对白标记内的原文或顺序与 lines 不符")
            require(len(lines) == s["description"].count("<d>") == s["description"].count("</d>"),
                    f"{sid} 请逐句配对 <d> 与 lines")
        if v2:
            width, height = shot_canvas(board, s)
        if v2 and not external:
            h3.build_graph(**inputs(s), prompt=prompt(s), width=width, height=height, frames=n, seed=s["seed"])
        if "correction" in s:
            require(v2, "摄影表需要 V2")
            cels().timeline(s)
        shots[sid] = s
        total += b - a
    require(board["pilot"] in shots, "请指定真实试拍镜号")
    require(board["edit_frames"] == total, f"实际剪辑共 {total} 帧，检查目标片长及选段")
    for cue in board.get("dub", []):
        described(cue, "speaker text", "后配对白")
        a, b = cue["frames"]
        require(v2 and type(a) is type(b) is int and 0 <= a < b <= total, "后配台词超出成片")
    if "master" in board:
        check_master(board, set(shots))
    return shots


def prepare(root, board, shot):
    from PIL import Image
    if natural(root):
        direction().staging.validate(board)
    described(shot, "key_review", shot["id"])
    require(shot.get("keys_ok") is True, "请先看原图并核准线色、角色、动作和接镜")
    files = {}
    if asset(root, "drafts/production.json").is_file():
        for name in planning().shot_files(root, board, shot):
            files[name] = digest(asset(root, name))
    for ref in shot["refs"].values():
        if "file" in ref:
            files[ref["file"]] = digest(asset(root, ref["file"]))
    canvas = shot_canvas(board, shot)
    pictures = [shot[key] for key in ("first", "last") if key in shot]
    for picture in pictures + [guide["file"] for guide in shot.get("guides", [])]:
        path = asset(root, picture)
        with Image.open(path) as im:
            w, h = canvas
            require(im.format == "PNG" and im.mode == "RGB" and im.n_frames == 1,
                    f"{path} 需单张不透明 RGB PNG")
            tolerance = 2 if board.get("schema") == "tv-cel/2" else 1
            if picture not in pictures:
                tolerance = 3  # Same rounding as correction cels.
            require(abs(im.width * h / w - im.height) <= tolerance and im.width >= w and im.height >= h,
                    f"{path} 分辨率不足或比例与画布不符，仅允许取整误差 {tolerance} 像素")
            im.load()
        files[picture] = digest(path)
    if shot.get("last"):
        require(files[shot["first"]] != files[shot["last"]], "首尾图相同，请检查尾帧或改用首帧模式")
    references = {}
    if shot.get("engine", {}).get("mode") == "Ref2VA":
        params = inputs(shot, root)
        for group in GROUPS:
            for name, path in zip(shot.get(group, []), params[group]):
                files[name] = digest(path)
                if group == "ref_images":
                    with Image.open(path) as im:
                        require(im.n_frames == 1 and im.mode == "RGB", f"{name} 需单张 RGB 参考图")
                        im.load()
        references = h3.check_media(params["ref_videos"], params["ref_audios"], shot["frames"])
    extra = {}
    if shot.get("engine", {}).get("mode") == "External":
        path = asset(root, shot["source"])
        extra["source_media"] = external_source(path, canvas, shot["frames"])
        files[shot["source"]] = digest(path)
    if "correction" in shot:
        files.update(cels().basis(root, board, shot))
    if natural(root):
        extra["blocking"] = direction().blocking(root, shot, files, references)
    return dict(style=board["style"], look=board["look"], canvas=canvas,
                shot=shot, prompt=prompt(shot), sha256=files, **extra)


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


def film_form(root, board, media, items, version):
    form = review_form(media, items)
    if natural(root):
        form.update(direction().film_form(board))
        form.update(motion_flags=direction().motion_flags(root, version), motion_review=[])
    return form


def review(path, media, items, *, use=None, verdict="pass"):
    data = READ(path)
    require(data["sha256"] == media["sha256"], "审片对象已更换")
    require(verdict in ("pass", "repair", "rough") and data["watched"] is True and data["listened"] is True
            and data["verdict"] == verdict, "尚未实看实听或结论不符")
    if verdict in ("repair", "rough"):
        described(data, "repair", "返修原因")
    described(data["checks"], items, "审片意见")
    require(data["evidence"], "需记录实看片段和具体所见所闻")
    for entry in data["evidence"]:
        described(entry, "seen heard", "审片证据")
        require(type(entry["frame"]) is int and 0 <= entry["frame"] < media["frames"], "证据帧越界")
    if use is not None:
        require(data.get("use") == use, "审片选段与当前剪辑不同，请复核入出帧")
        if verdict in ("pass", "rough"):
            require(any(use[0] <= e["frame"] < use[1] for e in data["evidence"]), "缺少选段内的审片证据")
    return data


TAKE_CHECKS = "identity line_shadow acting contact space speech sound"
FILM_CHECKS = "continuity palette rhythm dialogue mix mute audio_only"


def shoot(root, board, shot, *, correction=False):
    # Lock GPU work per scene. Offline exposure work uses its own task lock.
    uses_gpu = (not correction and shot.get("engine", {}).get("mode") != "External"
                or bool(shot.get("correction", {}).get("bridges")))
    if uses_gpu and root.parent.name == SCENE and root.is_relative_to(tasks.ROOT):
        with tasks.edit_lock(root.parent):
            return _produce(root, board, shot, correction=correction)
    return _produce(root, board, shot, correction=correction)


def _produce(root, board, shot, *, correction):
    require(correction == ("correction" in shot), "已有修正表，请用 tv_anime_cels.py 曝光，重拍须先移除修正表")
    sid = shot["id"]
    ready = prepare(root, board, shot)
    if natural(root):
        direction().require_pilots(root, board, sid)
    elif sid != board["pilot"]:
        pilot = next(s for s in board["shots"] if s["id"] == board["pilot"])
        selected(root, board, pilot)
    path = version(root, f"results/{sid}")
    WRITE(path / "input.json", ready)
    width, height = ready["canvas"]
    movie = path / "take.mp4"
    try:
        if correction:
            run = cels().expose(root, board, shot, movie)
        elif "source_media" in ready:
            run = import_render(root, ready, movie)
        else:
            run = h3.render(**inputs(shot, root), prompt=ready["prompt"], output=movie,
                            width=width, height=height, frames=shot["frames"], seed=shot["seed"])
        WRITE(path / "render.json", run)
        media = probe(movie, ready["canvas"], shot["frames"])
        require(ready == prepare(root, board, shot), f"{sid} 拍摄中原画发生变化")
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        WRITE(path / "failure.json", dict(type=type(exc).__name__, reason=str(exc)[-1800:]))
        raise
    WRITE(path / "media.json", media)
    form = review_form(media, TAKE_CHECKS)
    if board.get("schema") == "tv-cel/2":
        form["use"] = shot["use"]
    if natural(root):
        form.update(direction().take_form(shot, run))
    WRITE(path / "review.json", form)
    return dict(take=str(path), media=media)


def selection(root, board, shot, v, *, rough=False):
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
    require(not rough or natural(root), "试剪候选仅适用于 V3.15 新任务")
    data = review(path / "review.json", media, TAKE_CHECKS, verdict="rough" if rough else "pass",
                  use=shot["use"] if board.get("schema") == "tv-cel/2" else None)
    if natural(root):
        direction().take_check(shot, data, READ(path / "render.json"), rough=rough)
    return dict(id=sid, version=v, use=shot["use"], input_hash=signature(ready),
                sha256=media["sha256"], review_hash=signature(data))


def selected(root, board, shot):
    sid = shot["id"]
    path = asset(root, f"results/{sid}/selected.json")
    require(path.is_file(), f"{sid} 未选片，请先完成审片和 select")
    current = READ(path)
    require(current == selection(root, board, shot, current["version"]), f"{sid} 选用后发生变化")
    return current


def cut_shots(board):
    """An explicit partial cut keeps the complete production board and its validations."""
    shots = board["shots"]
    if "cut_plan" not in board:
        return shots
    plan = board["cut_plan"]
    described(plan, "through reason", "分段剪辑")
    ids = [s["id"] for s in shots]
    require(plan["through"] in ids, "剪辑结束镜号不存在")
    return shots[:ids.index(plan["through"]) + 1]


def conform():
    if __package__:
        from . import tv_anime_conform
    else:
        import tv_anime_conform
    return tv_anime_conform


def edl(root, board, *, rough=False):
    rows = []
    shots = cut_shots(board)
    frames = board["edit_frames"]
    if "cut_plan" in board:
        frames = sum(s["use"][1] - s["use"][0] for s in shots)
    if natural(root):
        direction().staging.validate(board)
        direction().cut_timing(board, shots)
        for sid in direction().outside_pilots(board, shots):
            selected(root, board, next(s for s in board["shots"] if s["id"] == sid))
    for s in shots:
        candidate = asset(root, f"results/{s['id']}/rough.json")
        if rough and candidate.is_file():
            item = READ(candidate)
            require(item == selection(root, board, s, item["version"], rough=True), "试剪候选已变化")
            item = dict(item, rough=True)
        else:
            item = selected(root, board, s)
        rows.append(item)
    mix = board.get("mix")
    require(not board.get("dub") or mix is not None, "有后配对白，剪辑前须准备覆盖整片的 mix")
    if any("correction" in s for s in shots):
        require(mix and mix.get("mode") == "replace", "有修正摄影表，请按动作重新对齐独立整片混音")
    if mix is not None:
        described(mix, "mode file source", "整片外部声音")
        require(mix["mode"] in ("replace", "bed"), "mix.mode 仅 replace 或 bed")
        gain = mix.get("gain_db", 0)
        require(type(gain) in (int, float) and -80 <= gain <= 12, "gain_db 范围 -80 至 12")
        file = asset(root, mix["file"])
        info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                                   "-show_streams", "-of", "json", str(file)]))
        require(info["streams"] and float(info["streams"][0]["duration"]) + 0.01 >= frames/FPS,
                "请准备从成片零点对齐、覆盖完整时长的混音轨")
        mix = dict(mix, sha256=digest(file))
    edit = dict(shots=rows, board_hash=signature(board), mix=mix, frames=frames)
    if rough:
        require(natural(root) and any(x.get("rough") for x in rows), "未指定试剪候选")
        edit["rough"] = True
    if asset(root, "drafts/production.json").is_file():
        edit["production_hash"] = planning().edit_signature(root, board)
    if "master" in board:
        check_master(board, {r["id"] for r in rows})
        edit["master"] = board["master"]
    if "cut_plan" in board:
        edit["master"] = conform().master(root, board, edit)
    return edit


def cut(root, board, *, rough=False):
    edit = edl(root, board, rough=rough)
    with tempfile.TemporaryDirectory(prefix="tv-master-") as tmp:
        if "cut_plan" in board:
            return conform().encode(root, board, edit, Path(tmp))
        return _encode(root, board, edit, Path(tmp))


def _encode(root, board, edit, work):
    master = edit.get("master", {})
    canvas = master.get("canvas", board["canvas"])
    args = ["ffmpeg", "-v", "error", "-nostdin", "-n"]
    filters, streams = [], []
    for i, item in enumerate(edit["shots"]):
        file = asset(root, f"results/{item['id']}/{item['version']}/take.mp4")
        shot = board["shots"][i]
        rebuild = "correction" in shot and not shot["correction"].get("bridges")
        if master and rebuild:
            # Re-expose the selected originals directly at master resolution. Only H3 frames upscale.
            file = work / f"{item['id']}.mp4"
            cels().expose(root, board, shot, file, canvas=canvas, color=master.get("source_rgb", {}).get(item["id"]))
        args.extend(["-i", str(file)])
        a, b = item["use"]
        samples = (b-a)*2000
        scale = f",scale={canvas[0]}:{canvas[1]}:flags=lanczos,setsar=1" if master else ""
        # Corrected shots were graded at exposure time, before inserting original drawings.
        color = master.get("source_rgb", {}).get(item["id"])
        if color is not None and not rebuild:
            scale = "," + cels().color_filter(color) + scale + ",format=yuv420p"
        # Freeze empty space from the first unobstructed frame (relative to the edit in-point).
        for j, rect in enumerate(master.get("static_areas", {}).get(item["id"], [])):
            x, y, right, bottom = rect[:4]
            start = rect[4] if len(rect) == 5 else 0
            prefix = f"area{i}_{j}"
            # Feather inward. Never borrow pixels outside a declared empty area.
            margin = max(1, min(min(canvas)//18, (right-x)//4, (bottom-y)//4))
            distance = str(margin)
            for boundary, gap in ((x, "X"), (y, "Y"), (canvas[0]-right, "W-1-X"), (canvas[1]-bottom, "H-1-Y")):
                if boundary:
                    distance = f"min({distance},{gap})"
            scale += (f",split[base{prefix}][ref{prefix}];[ref{prefix}]trim=start_frame={start}:end_frame={start+1},"
                      f"crop={right-x}:{bottom-y}:{x}:{y},format=yuva420p,"
                      f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*{distance}/{margin}':i=nearest[still{prefix}];"
                      f"[base{prefix}][still{prefix}]overlay={x}:{y}:eof_action=repeat:enable='gte(n,{start})'")
        filters += [
            f"[{i}:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS{scale}[v{i}]",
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
    media = probe(movie, canvas, edit["frames"])
    require(edl(root, board, rough=edit.get("rough", False)) == edit, "合成过程中输入发生变化，请复核后重出")
    WRITE(path / "media.json", media)
    WRITE(path / "review.json", film_form(root, board, media, FILM_CHECKS, path.name))
    return dict(candidate=str(movie), media=media)


def verify(root, board, v):
    require(re.fullmatch("v[0-9]{3,}", v), "无效成片版本")
    path = asset(root, f"exports/{v}")
    stored = READ(path / "edit.json")
    require(not stored.get("rough"), "试剪版不可交付，请解决待修项后正式选片并重新出片")
    edit = edl(root, board)
    if "finish" in stored:
        if __package__:
            from . import tv_anime_finish
        else:
            import tv_anime_finish
        media, data = tv_anime_finish.verify_inputs(root, board, edit, path, stored)
    else:
        require(stored == edit, "剪辑依据已经变化，重新出片并验收")
        media = probe(path / "film.mp4", edit.get("master", {}).get("canvas", board["canvas"]), edit["frames"])
        data = review(path / "review.json", media, FILM_CHECKS)
    require(media == READ(path / "media.json"), "成片已经变化，请重新出片")
    if natural(root):
        direction().film_check(board, data, direction().motion_flags(root, v))
    receipt = dict(film=f"exports/{v}/film.mp4", media=media, review_hash=signature(data), edit=stored)
    target = path / "delivery.json"
    if target.exists():
        require(READ(target) == receipt, "交付记录已封存，另出新版本")
    else:
        WRITE(target, receipt)
    return receipt


def example_board(v2, fl2va=None):
    """Derive the current exercise from its historical shot list without changing old projects."""
    board = READ(EXAMPLE_V2 if v2 else EXAMPLE)
    if v2 and fl2va:
        board["canvas"] = list(fl2va["canvas"])
        for shot in board["shots"]:
            if shot["engine"]["mode"] == "FL2VA":
                shot["engine"] = h3.profile(sampler=fl2va["sampler"], steps=fl2va["steps"])
    check(board)
    return board


def sample(root, *, v2=False):
    """Populate only a fresh, explicitly chosen sample task. Never submit a job here."""
    source = EXAMPLE_V2 if v2 else EXAMPLE
    snapshot = asset(root, "workflow.snapshot.json")
    fl2va = READ(snapshot).get("fl2va") if v2 and snapshot.is_file() else None
    board = example_board(v2, fl2va)
    if natural(root):
        for shot in board["shots"]:
            shot["direction"] = direction().staging.pending()
    dest = asset(root, "drafts/board.json")
    pairs = []
    files = set()
    keys = set()
    for s in board["shots"]:
        keys.update(s[k] for k in ("first", "last") if k in s)
        files.update(r["file"] for r in s["refs"].values() if "file" in r)
    for name in sorted(files | keys):
        pairs.append((source.parent / Path(name).name, asset(root, name), name in keys))
    require(not dest.exists() and not any(dst.exists() for _, dst, _ in pairs), "样例目标已存在，保留现有文件")
    for src, dst, key in pairs:
        dst.parent.mkdir(exist_ok=True)
        if fl2va and key:
            # The stock keys are roughly 16:9; fit the 7:4 exercise without stretching.
            from PIL import Image
            w, h = board["canvas"]
            divisor = math.gcd(w, h)
            a, b = w // divisor, h // divisor
            with Image.open(src) as image:
                scale = min(image.width // a, image.height // b)
            require(scale * a >= w, "样例原画不足以覆盖目标画布")
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-n", "-i", str(src),
                            "-vf", f"crop={a*scale}:{b*scale}", "-frames:v", "1", "-pix_fmt", "rgb24",
                            str(dst)], check=True)
            continue
        with src.open("rb") as origin, dst.open("xb") as target:
            shutil.copyfileobj(origin, target)
    dest.parent.mkdir(exist_ok=True)
    with dest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(board, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return dict(board=str(dest), status="needs_key_review")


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
    doctor = cmds.add_parser("doctor")
    group = doctor.add_mutually_exclusive_group()
    group.add_argument("--nodes", action="store_true", help="用本机 ComfyUI 验图，不采样")
    group.add_argument("--ref-inputs", action="store_true", help="仅验多参输入节点，不载入主权重")
    doctor.add_argument("--mode", choices=("FL2VA", "Ref2VA"))
    doctor.add_argument("--sampler", choices=("turbo", "standard"))
    doctor.add_argument("--steps", type=int)
    cmds.add_parser("example", help="校验站台样例并打印可提交的正向文本").add_argument("--v1", action="store_true")
    view = cmds.add_parser("inspect", help="生成带索引的审片图及整段声音，不自动判定")
    view.add_argument("task")
    view.add_argument("target", help="S01 等镜号或 film")
    view.add_argument("version")
    view.add_argument("--focus", nargs=2, type=int, metavar=("START", "STOP"))
    trial = cmds.add_parser("trial", help="隔离参数试验，仅用分支镜号拍一镜，保留正式板和选片")
    trial.add_argument("task")
    trial.add_argument("board", help="任务下的独立单镜 V2 板，如 drafts/ref2va.json")
    trial.add_argument("--run", action="store_true", help="默认只核对输入，指定后才实际拍摄")
    for key in ("sample", "check", "prepare", "shoot", "select", "cut", "verify"):
        p = cmds.add_parser(key)
        p.add_argument("task")
        if key in ("prepare", "shoot", "select"):
            p.add_argument("shot")
        if key in ("select", "verify"):
            p.add_argument("version")
        if key in ("select", "cut"):
            p.add_argument("--rough", action="store_true", help="试剪候选单独保存，不可用于交付")
    args = parser.parse_args()
    cmd = args.action
    if cmd == "doctor":
        config = h3.profile(args.mode or ("Ref2VA" if args.ref_inputs else "FL2VA"), args.sampler, args.steps)
        if args.ref_inputs:
            require(config["mode"] == "Ref2VA", "--ref-inputs 仅检查 Ref2VA")
            info = h3.validate_ref_nodes()
        else:
            info = h3.validate_local(**config) if args.nodes else h3.doctor(**config)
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
        info["ok"] = not args.ref_inputs and not info["errors"]
        tasks.emit(info)
        return 0 if info["ok"] or info.get("input_nodes_ok") else 1
    if cmd == "example":
        board = example_board(not args.v1, READ(tasks.SCENE_ROOT / SCENE / "workflow.json").get("fl2va"))
    else:
        root = project(args.task)
        if cmd == "trial":
            with tasks.edit_lock(root):
                production = check(READ(asset(root, "drafts/board.json")))
                board = READ(asset(root, args.board))
                shots = check(board)
                require(board["schema"] == "tv-cel/2" and len(shots) == 1 and board["pilot"] not in production,
                        "独立试验须使用单独的 V2 镜号，不能覆盖主板")
                shot = shots[board["pilot"]]
            tasks.emit(shoot(root, board, shot) if args.run else prepare(root, board, shot))
            return 0
        if cmd == "sample":
            flow = tasks.task_workflow(root, READ(root / "task.json"))
            tasks.emit(sample(root, v2=flow["version"] >= 2))
            return 0
        if cmd == "inspect":
            tasks.emit(inspect(root, args.target, args.version, args.focus))
            return 0
        board = READ(asset(root, "drafts/board.json"))
        if natural(root):
            direction().staging.validate(board)
    shots = check(board)
    if cmd in ("example", "check"):
        result = dict(frames=board["edit_frames"], seconds=board["edit_frames"]/FPS,
                      prompts={sid: prompt(s) for sid, s in shots.items()})
        if cmd == "check" and natural(root):
            result["pilots"] = direction().staging.pilots(board)
        if cmd == "check" and asset(root, "drafts/production.json").is_file():
            plan = planning()
            result["production"] = plan.summary(plan.inspect(root, "board", board=board))
        if cmd == "example":
            result.update(canvas=board["canvas"], engines={sid: shot_profile(s) for sid, s in shots.items()})
    elif cmd == "cut":
        result = cut(root, board, rough=args.rough)
    elif cmd == "verify":
        result = verify(root, board, args.version)
    else:
        require(args.shot in shots, "未知镜号")
        s = shots[args.shot]
        if cmd == "prepare":
            result = prepare(root, board, s)
            if s.get("engine", {}).get("mode") != "External":
                result["resolved_engine"] = shot_profile(s, root)
            if s.get("ref_videos") or s.get("ref_audios"):
                names = inputs(s, root)
                result["reference_media"] = h3.check_media(names["ref_videos"], names["ref_audios"], s["frames"])
        elif cmd == "shoot":
            result = shoot(root, board, s)
        else:
            if natural(root):
                direction().require_pilots(root, board, s["id"])
            result = selection(root, board, s, args.version, rough=args.rough)
            name = "rough" if args.rough else "selected"
            WRITE(asset(root, f"results/{args.shot}/{name}.json"), result)
    tasks.emit(result)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"TV anime: {error}")
