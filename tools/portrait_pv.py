"""Versioned Remotion production for Codex-directed still-art PVs."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageOps, ImageDraw

from novel_tasks import ROOT, task_directory, task_workflow, read_json, write_json

APP = ROOT / "apps/portrait-pv"
SCENE = "portrait-pv"
EXT = {".png", ".jpg", ".jpeg", ".webp"}
STAGES = ["intake", "direction", "preview", "render", "delivery"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args):
    return subprocess.check_output([str(x) for x in args])


def task(*args):
    return json.loads(run(sys.executable, ROOT / "tools/novel_tasks.py", *args).decode("utf8"))


def step(root, name, output=None):
    if output:
        task("step", root.name, "--id", name, "--status", "completed",
             "--output", output.relative_to(root))
    else:
        task("step", root.name, "--id", name, "--status", "needs_review")


def sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def text_hash(path):
    return hashlib.sha256(path.read_text(encoding="utf-8-sig").encode("utf8")).hexdigest()


def inputs(paths):
    files = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(p for p in path.iterdir() if p.suffix.lower() in EXT and p.is_file()))
        else:
            files.append(path)
    require(files, "没有可用立绘")
    images = {}
    for i, file in enumerate(files, 1):
        require(file.suffix.lower() in EXT, f"图片格式不支持 {file}")
        with Image.open(file) as src:
            require(not getattr(src, "is_animated", False), "请使用静帧")
            img = ImageOps.exif_transpose(src)
            img.load()
            key = f"I{i:03d}"
            images[key] = dict(file=key + file.suffix.lower(), source=file.name, sha256=sha(file),
                               width=img.width, height=img.height,
                               alpha=img.convert("RGBA").getextrema()[3][0] < 255)
    return files, images


def sheet(pairs, path, cols=3):
    cols = min(cols, len(pairs))
    page = Image.new("RGB", (cols*336, math.ceil(len(pairs)/cols)*214), "#131920")
    draw = ImageDraw.Draw(page)
    for i, (label, img) in enumerate(pairs):
        x, y = i % cols*336, i // cols*214
        thumb = ImageOps.contain(img.convert("RGBA"), (328, 184))
        page.paste(thumb, (x+168-thumb.width//2, y+92-thumb.height//2), thumb)
        draw.text((x+8, y+188), label, fill="#e1e6ed", font_size=16)
    page.save(path, quality=92)


def music_info(path):
    # Approximate onsets, in seconds of the original track. No inferred beat grid.
    data = run("ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", 1,
               "-ar", 8000, "-f", "f32le", "-")
    samples = np.frombuffer(data, dtype="<f4")
    require(len(samples) >= 160 and np.isfinite(samples).all(), "无有效音频")
    rms = np.sqrt(np.mean(samples[:len(samples)//160*160].reshape(-1, 160)**2, axis=1))
    flux = np.diff(rms, prepend=0)
    peaks = []
    for k in np.flatnonzero(flux > max(.001, np.percentile(flux, 94))):
        if peaks and k-peaks[-1] < 10:
            if flux[k] > flux[peaks[-1]]:
                peaks[-1] = k
        else:
            peaks.append(k)
    return dict(file="music"+path.suffix.lower(), source=path.name, sha256=sha(path),
                seconds=len(samples)/8000, onsets=[float(i)/50 for i in peaks])


def start(a):
    files, images = inputs(a.images)
    music = music_info(a.music) if a.music else None
    if a.task:
        root = locate(a.task)
        require(not (root / "inputs.json").exists(), "该任务已有素材")
    else:
        root = task_directory(task("new", "--scene", SCENE, "--title", a.title,
                                   "--goal", a.story)["id"])
    print(root, flush=True)
    media = root / "inputs"
    media.mkdir()
    draft = root / "drafts/v001"
    draft.mkdir(parents=True)
    pairs = []
    for (key, info), src in zip(images.items(), files):
        shutil.copyfile(src, media / info["file"])
        with Image.open(src) as img:
            pairs.append((key, ImageOps.contain(ImageOps.exif_transpose(img), (328, 184))))
    if music:
        shutil.copyfile(a.music, media / music["file"])
    sheet(pairs, root / "index.jpg")
    write_json(root / "inputs.json", dict(story=a.story, images=images, music=music, demo=a.demo))
    write_json(draft / "plan.json", dict(width=1920, height=1080, fps=30, color="#07111a",
               fade=8, audio=dict(start=0, gain=1) if music else None, shots=[]))
    step(root, "intake", root / "inputs.json")


def locate(tid):
    root = task_directory(tid)
    meta = read_json(root / "task.json")
    require(meta["scene_id"] == SCENE and task_workflow(root, meta)["version"] == 1,
            "非立绘 PV V1 任务")
    return root


def number(value, lo, hi):
    return type(value) in (int, float) and lo <= value <= hi


def unit(x):
    return number(x, 0, 1)


def plane(item, images):
    require(item["image"] in images, "未登记图片")
    require(item.get("ease", "soft") in ("soft", "linear", "out", "in"), "未知缓动")
    require(item.get("fit", "cover") in ("contain", "cover"), "未知适配")
    require(unit(item.get("opacity", 1)), "透明度越界")
    keys = item["keys"]
    require(len(keys) >= 2 and keys[0][0] == 0 and keys[-1][0] == 1, "路径须从 0 到 1")
    last = -1
    for t, x, y, zoom in keys:
        require(unit(t) and t > last and unit(x) and unit(y) and number(zoom, 1, 20),
                f"关键帧错误 {item['image']}")
        last = t


def timeline(plan, bank):
    w, h, fps = plan["width"], plan["height"], plan["fps"]
    require(all(type(x) is int and 240 <= x <= 7680 and x % 4 == 0 for x in (w, h)),
            "画幅须为 240 到 7680 范围内的 4 的倍数")
    require(type(fps) is int and 1 <= fps <= 60, "帧率无效")
    require(re.fullmatch("#[0-9A-Fa-f]{6}", plan["color"]), "请用六位颜色")
    shots, total = [], 0
    for s in plan["shots"]:
        n, tr = s["frames"], s.get("transition", 0)
        enter = s.get("enter", "cut")
        require(type(n) is int and n >= 2 and s["intent"].strip(), "需要镜长和镜头意图")
        require(type(tr) is int and ((enter == "cut" and tr == 0) or
                (shots and enter in ("wipe", "iris", "shutter", "dissolve", "flash")
                 and 2 <= tr < n)), "入镜转场无效")
        plane(s, bank["images"])
        for layer in s.get("layers", []):
            plane(layer, bank["images"])
        require(set(s.get("fx", [])) <= {"snow", "dust", "sweep", "vignette"}, "未知特效")
        if "light" in s:
            require(len(s["light"]) == 2 and all(map(unit, s["light"])), "光源坐标越界")
        if "caption" in s:
            c = s["caption"]
            require(c["text"].strip() and unit(c["x"]) and unit(c["y"]) and
                    number(c["size"], .01, .8), "标题参数错误")
        if shots:
            shots[-1]["duration"] += tr
        shots.append(dict(s, start=total, duration=n, enter=enter, transition=tr))
        total += n
    require(shots and type(plan["fade"]) is int and 0 <= plan["fade"] <= total/2, "检查镜头与淡入淡出")
    audio = plan["audio"]
    if audio is not None:
        require(bank["music"] and number(audio["start"], 0, bank["music"]["seconds"]) and
                audio["start"]+total/fps <= bank["music"]["seconds"]+.001 and
                number(audio["gain"], .001, 4), "检查音乐、起点、长度和增益")
    return dict(plan, shots=shots, frames=total, images=bank["images"])


def prepare(root, draft):
    bank = read_json(root / "inputs.json")
    for asset in [*bank["images"].values(), bank["music"]]:
        if asset:
            require(re.fullmatch(r"(I\d+|music)\.[a-z0-9]+", asset["file"]) and
                    sha(root/"inputs"/asset["file"]) == asset["sha256"], "原素材发生变化")
    props = timeline(read_json(draft / "plan.json"), bank)
    if props["audio"]:
        props["music"] = bank["music"]["file"]
    signature = hashlib.sha256("".join(text_hash(p) for p in (
        root/"inputs.json", draft/"plan.json", APP/"package-lock.json", APP/"film.jsx",
        APP/"render.cjs", Path(__file__))).encode()).hexdigest()
    return props, signature

def runtime():
    require(shutil.which("node") and shutil.which("npm") and shutil.which("ffmpeg")
            and shutil.which("ffprobe"), "需要 Node、npm、FFmpeg 和 ffprobe")
    browser = next((str(p) for p in (os.getenv("PV_BROWSER"),
        "C:/Program Files/Google/Chrome/Application/chrome.exe",
        "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
        shutil.which("chromium"), shutil.which("google-chrome")) if p and Path(p).is_file()), None)
    require(browser, "请用 PV_BROWSER 指定 Chrome 或 Edge 可执行文件")
    cache = Path(os.getenv("LOCALAPPDATA", Path.home()/".cache")) / "ai-novel-pv"
    cache /= text_hash(APP / "package-lock.json")[:16]
    cache.mkdir(parents=True, exist_ok=True)
    if not (cache / ".ready").exists():
        for name in ("package.json", "package-lock.json"):
            shutil.copyfile(APP / name, cache / name)
        subprocess.run([shutil.which("npm.cmd" if os.name == "nt" else "npm"),
                        "ci", "--prefer-offline", "--no-fund", "--no-audit"], cwd=cache, check=True)
        (cache / ".ready").touch()
    subprocess.run(["node", "-e", "require('@remotion/bundler');require('@remotion/renderer');"
                    "console.log('Remotion',require('remotion').VERSION)"], cwd=cache, check=True)
    return cache, browser


def verify(file, props, preview):
    streams = json.loads(run("ffprobe", "-v", "error", "-count_frames", "-show_streams",
                             "-of", "json", file))["streams"]
    v = next(i for i in streams if i["codec_type"] == "video")
    audio = [i for i in streams if i["codec_type"] == "audio"]
    factor = 2 if preview else 1
    num, den = map(int, v["avg_frame_rate"].split("/"))
    require(v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p" and
            v["width"]*factor == props["width"] and v["height"]*factor == props["height"]
            and num == props["fps"]*den and int(v["nb_read_frames"]) == props["frames"],
            f"视频格式或帧数不符 {v['width']}x{v['height']} {v['avg_frame_rate']}fps "
            f"{v['nb_read_frames']}帧 {v['codec_name']} {v['pix_fmt']}")
    seconds = props["frames"]/props["fps"]
    require(bool(audio) == bool(props["audio"]), "音轨不符")
    if audio:
        require(audio[0]["codec_name"] == "aac" and
                abs(float(audio[0]["duration"])-seconds) < .06, "音轨长度或编码不符")
    report = dict(width=v["width"], height=v["height"], frames=props["frames"], fps=props["fps"],
                  seconds=seconds, video="h264", audio="aac" if audio else None, sha256=sha(file))
    return report


def contact(file, props, dest):
    frames = {0, props["frames"]-1}
    for s in props["shots"]:
        at, tr = s["start"], s["transition"]
        frames.update([max(0, at-1), at, at+tr//2, at+tr, at+s["frames"]//2])
    select = "+".join(f"eq(n\\,{f})" for f in sorted(frames))
    w, h = props["width"], props["height"]
    k = min(328/w, 184/h)
    size = (round(w*k), round(h*k))
    raw = run("ffmpeg", "-v", "error", "-i", file, "-vf", f"select={select},scale={size[0]}:{size[1]}",
              "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
    stride = size[0]*size[1]*3
    require(len(raw) == stride*len(frames), "抽帧不完整")
    sheet([(f"F{f:04}   {f/props['fps']:.2f}s",
            Image.frombytes("RGB", size, raw[i*stride:(i+1)*stride]))
           for i, f in enumerate(sorted(frames))], dest, 4)


def produce(root, props, sig, dest, preview):
    video = dest / ("preview.mp4" if preview else "film.mp4")
    require(not video.exists(), "已有输出，请 revise")
    cache, browser = runtime()
    with TemporaryDirectory(dir=cache) as tmp:
        work = Path(tmp)
        write_json(work/"props.json", props)
        for name in ("film.jsx", "render.cjs"):
            shutil.copyfile(APP/name, work/name)
        assets = work / "public"
        assets.mkdir()
        for image in props["images"].values():
            shutil.copyfile(root/"inputs"/image["file"], assets/image["file"])
        subprocess.run(["node", "render.cjs", work/"props.json", assets, work/"raw.mp4", browser,
                        "preview" if preview else "film"], cwd=work, check=True)
        cmd = ["ffmpeg", "-v", "error", "-i", work/"raw.mp4"]
        audio = props["audio"]
        if audio:
            sec = props["frames"]/props["fps"]
            fade = min(.45, sec/4)
            cmd += ["-ss", str(audio["start"]), "-i", root/"inputs"/props["music"],
                    "-map", "0:v:0", "-map", "1:a:0", "-af",
                    f"atrim=duration={sec},asetpts=PTS-STARTPTS,volume={audio['gain']},"
                    f"afade=t=in:d=0.02,afade=t=out:st={sec-fade}:d={fade}",
                    "-c:a", "aac", "-ar", "48000", "-b:a", "256k"]
        run(*cmd, "-c:v", "copy", "-movflags", "+faststart", work/"out.mp4")
        report = verify(work/"out.mp4", props, preview)
        contact(work/"out.mp4", props, work/"frames.jpg")
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work/"frames.jpg", dest/"frames.jpg")
        shutil.copyfile(work/"out.mp4", video)
        write_json(dest/"check.json", dict(report, signature=sig, file=video.name))
        print(video, report)


def match(folder, sig):
    report = read_json(folder/"check.json")
    require(report["signature"] == sig and sha(folder/report["file"]) == report["sha256"],
            "工程或输出发生变化，需 revise 后重新试剪")
    return report


def work(a):
    root = locate(a.task)
    versions = sorted((root/"drafts").glob("v[0-9][0-9][0-9]"))
    draft = versions[-1]
    version = draft.name
    dest = root / "exports" / version
    cmd = a.cmd
    print(version, flush=True)
    if cmd == "revise":
        next_dir = draft.parent / f"v{int(version[1:])+1:03d}"
        next_dir.mkdir()
        shutil.copyfile(draft/"plan.json", next_dir/"plan.json")
        (next_dir/"change.md").write_text(a.note, encoding="utf8")
        for key in STAGES[1:]:
            step(root, key)
        print(next_dir)
        return
    props, sig = prepare(root, draft)
    print(props["frames"], "frames,", props["frames"]/props["fps"], "s", flush=True)
    if cmd in ("check", "preview"):
        if (draft/"check.json").exists():
            match(draft, sig)
        step(root, "direction", draft/"plan.json")
        if cmd == "preview":
            produce(root, props, sig, draft, True)
        return
    match(draft, sig)
    if cmd == "review":
        require(not dest.exists(), "已出片，请 revise")
        write_json(draft/"review.json", dict(signature=sig, note=a.note))
        step(root, "preview", draft/"review.json")
        return
    require(read_json(draft/"review.json")["signature"] == sig, "缺少本版复核")
    if cmd == "render":
        produce(root, props, sig, dest, False)
        step(root, "render", dest/"check.json")
        return
    report = match(dest, sig)
    require(all(x["status"] == "completed" for k, x in read_json(root/"task.json")["steps"].items()
                if k != "delivery"), "尚有未复核阶段")
    write_json(dest/"delivery.json", dict(version=version, plan=f"drafts/{version}/plan.json",
               output=report, assessment=a.note))
    step(root, "delivery", dest/"delivery.json")
    print(task("validate", a.task))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("doctor", "list"):
        sub.add_parser(name)
    new = sub.add_parser("start")
    group = new.add_mutually_exclusive_group(required=True)
    group.add_argument("--title")
    group.add_argument("--task")
    new.add_argument("--images", nargs="+", type=Path, required=True)
    new.add_argument("--story", required=True)
    new.add_argument("--music", type=Path)
    new.add_argument("--demo", action="store_true")
    for name in ("check", "preview", "review", "revise", "render", "finish"):
        cmd = sub.add_parser(name)
        cmd.add_argument("task")
        if name in ("review", "revise", "finish"):
            cmd.add_argument("--note", required=True)
    a = parser.parse_args()
    if a.cmd == "doctor":
        print(runtime())
    elif a.cmd == "list":
        for t in task("list", "--scene", SCENE):
            file = ROOT/t["task_path"]/"inputs.json"
            if file.exists() and not read_json(file).get("demo"):
                print(t["id"], t["title"], next((k for k,v in t["steps"].items()
                      if v["status"] != "completed"), "completed"))
    elif a.cmd == "start":
        require(a.story.strip(), "背景不能为空")
        start(a)
    else:
        require(getattr(a, "note", "ok").strip(), "请记录意见")
        work(a)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    sys.stderr.reconfigure(encoding="utf8")
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as e:
        sys.exit(f"立绘 PV | {e}")
