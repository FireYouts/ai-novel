"""日式 TV 动画跨镜作画检查。生成对照页或核对人工记录，不修改原片和分镜。"""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv

SCHEMA = "tv-consistency/1"
PARENT = "results/consistency"
QUESTIONS = {
    "pose": ("正常表演 · 姿势", "沿颈、胸廓、骨盆追到坐点。两膝、手肘与腕部能否接回身体？核对头身和透视缩短。"),
    "prop": ("正常表演 · 尺度", "对照同景深的手和道具、坐面和人物。检查接触、遮挡、大小、轮廓与装饰。"),
    "face": ("正常表演 · 脸", "优先比较相近转角。对齐眼线后检查颅形、下巴、眼距、发际与饰件，分辨表情和换脸。"),
    "exaggerated": ("有意夸张 · 另检", "对照变形前、峰值和收回。核对表演意图、辨识特征和恢复时点，检查是否带入正常镜头。"),
}
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
MOVIES = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def digest(path):
    # A Git checkout on Windows can change line endings of the plan and the report.
    if path.suffix.lower() in {".json", ".html"}:
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return tv.digest(path)


def inputs(root, plan):
    tv.require(plan.get("schema", SCHEMA) == SCHEMA, "作画检查计划版本不符")
    groups = plan.get("groups")
    tv.require(isinstance(groups, list) and groups, "需要分组 groups")
    sources = {}
    titles = set()
    for group in groups:
        tv.described(group, "title kind", "对照组")
        title = group["title"]
        tv.require(title not in titles and group["kind"] in QUESTIONS, f"组名重复或类型不明 {title}")
        titles.add(title)
        items = group.get("items")
        tv.require(isinstance(items, list) and len(items) >= 2, f"{title} 至少要有两张图或两帧")
        for item in items:
            tv.described(item, "file", title)
            name = item["file"]
            path = tv.asset(root, name)
            ext = path.suffix.lower()
            tv.require(path.is_file() and ext in IMAGES | MOVIES, f"缺少或不支持的素材 {name}")
            if ext in MOVIES:
                tv.require(type(item.get("frame")) is int and item["frame"] >= 0, f"{name} 需从 0 编号的整数帧")
            else:
                tv.require("frame" not in item, f"图片不填 frame {name}")
            if "label" in item:
                tv.described(item, "label", name)
            if "crop" in item:
                rect = item["crop"]
                tv.require(isinstance(rect, list) and len(rect) == 4 and
                           all(type(i) is int and i >= 0 for i in rect) and min(rect[2:]) > 0,
                           f"{name} crop 应为 [左, 上, 宽, 高] 像素")
            sources.setdefault(name, set()).add(item.get("frame", 0))
    return sources


def extract(root, sources, folder):
    """Decode each source once, preserving zero-based display order even for VFR."""
    pictures = {}
    for number, (name, frames) in enumerate(sources.items(), 1):
        path = tv.asset(root, name)
        prefix = f"s{number:03}-"
        ordered = sorted(frames)
        select = "+".join(f"eq(n\\,{i})" for i in ordered)
        flags = ["-f", "image2", "-pattern_type", "none"] if path.suffix.lower() in IMAGES else []
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-n", "-xerror", "-threads", "2",
                        *flags, "-i", str(path), "-map", "0:v:0", "-vf", f"select={select}",
                        "-fps_mode", "passthrough", "-frames:v", str(len(frames)), "-threads", "2",
                        prefix + "%03d.png"], cwd=folder, check=True)
        for n, frame in enumerate(ordered, 1):
            image = folder / f"{prefix}{n:03}.png"
            tv.require(image.is_file(), f"{name} 无法取到第 {frame} 帧，请检查帧号")
            with image.open("rb") as f:
                width, height = struct.unpack(">II", f.read(24)[16:24])
            pictures[name, frame] = (image.name, width, height)
    return pictures


def figure(item, pictures):
    source = item["file"]
    name, w, h = pictures[source, item.get("frame", 0)]
    x, y, cw, ch = item.get("crop", [0, 0, w, h])
    tv.require(x + cw <= w and y + ch <= h, f"{source} 裁切越界，原图 {w} × {h}")
    label = escape(item.get("label", source))
    location = f' · F{item["frame"]}' if "frame" in item else ""
    crop = f" · 局部 {x}, {y}, {cw} × {ch}" if "crop" in item else ""
    return f"""<figure><a href="{name}" target="_blank" rel="noopener">
<svg viewBox="0 0 {cw} {ch}"><svg width="{cw}" height="{ch}" viewBox="{x} {y} {cw} {ch}" overflow="hidden">
<image href="{name}" width="{w}" height="{h}"/></svg></svg>
<img src="{name}" alt="{label}"></a>
<figcaption><b>{label}{location}</b><br>{escape(source)} · {w} × {h}{crop}</figcaption></figure>"""


def page(groups, pictures):
    out = ["""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>跨镜作画检查</title>
<style>
body{margin:2em auto;padding:0 3%;max-width:1580px;background:#f5f4ef;color:#162e37;font:16px/1.6 "Microsoft YaHei",sans-serif}
h1,h2,p,figure{margin:0}h2{font-size:1.25em}h2 small{color:#985328;margin-right:1em}
section{border-top:1px solid #c5cdc8;margin-top:1.5em;padding-top:1em}
div{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:1em;margin-top:1em}
img,a>svg{width:100%;height:clamp(220px,27vw,490px);object-fit:contain;background:#e3e6e6;display:block;overflow:hidden}
figcaption{color:#495f65;overflow-wrap:anywhere;font-size:.85em}b{color:#172e35;font-size:1.12em}
img,#full:checked~section svg{display:none}#full:checked~section img{display:block}label{cursor:pointer}
</style><h1>跨镜作画检查</h1>
<p>点击画面看原尺寸。帧号从 0 起算。不同机位和裁切有不同放大率，量比例请回到同一张原图。</p>
<input id="full" type="checkbox"><label for="full">显示完整构图</label>"""]
    for group in groups:
        kind, tip = QUESTIONS[group["kind"]]
        out.append(f'<section><h2><small>{kind}</small>{escape(group["title"])}</h2><p>{tip}</p><div>')
        out.extend(figure(item, pictures) for item in group["items"])
        out.append("</div></section>")
    return "\n".join(out) + "\n</html>\n"


def build(root, plan_name):
    path = tv.asset(root, plan_name)
    plan_digest = digest(path)
    plan = tv.READ(path)
    sources = inputs(root, plan)
    hashes = {name: tv.digest(tv.asset(root, name)) for name in sources}
    parent = tv.asset(root, PARENT)
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp)
        pictures = extract(root, sources, stage)
        html = page(plan["groups"], pictures)
        (stage / "index.html").write_text(html, encoding="utf-8", newline="\n")
        tv.require(digest(path) == plan_digest and all(tv.digest(tv.asset(root, n)) == h
                   for n, h in hashes.items()), "生成期间输入发生变化，请重新生成")
        manifest = dict(schema=SCHEMA, plan=plan_name, plan_sha256=plan_digest, sources=hashes,
                        evidence={p.name: digest(p) for p in sorted(stage.iterdir())})
        tv.WRITE(stage / "manifest.json", manifest)
        output = tv.version(root, PARENT)
        tv.WRITE(stage / "review.json", dict(schema=SCHEMA, version=output.name,
                 sha256=digest(stage / "manifest.json"), groups=[
                     dict(title=g["title"], kind=g["kind"], verdict="pending", note="") for g in plan["groups"]]))
        for p in stage.iterdir():
            p.rename(output / p.name)
    return dict(schema=SCHEMA, version=output.name, index=(output / "index.html").relative_to(root).as_posix(),
                review=(output / "review.json").relative_to(root).as_posix(), groups=len(plan["groups"]))


def check(root, version):
    tv.require(re.fullmatch(r"v[0-9]{3,}", version), "检查版本应形如 v001")
    folder = tv.asset(root, f"{PARENT}/{version}")
    review = tv.READ(tv.asset(folder, "review.json"))
    path = tv.asset(folder, "manifest.json")
    manifest = tv.READ(path)
    tv.require(review["schema"] == manifest["schema"] == SCHEMA and review["version"] == version
               and review["sha256"] == digest(path), "检查版本或清单已变")
    path = tv.asset(root, manifest["plan"])
    tv.require(manifest["plan_sha256"] == digest(path), "检查计划已变，请重建对照页")
    plan = tv.READ(path)
    tv.require(inputs(root, plan).keys() == manifest["sources"].keys(), "素材列表已变")
    for base, entries in [(root, manifest["sources"]), (folder, manifest["evidence"])]:
        for name, expected in entries.items():
            tv.require(digest(tv.asset(base, name)) == expected, f"素材或对照页已变 {name}")
    rows = review["groups"]
    tv.require(isinstance(rows, list) and len(rows) == len(plan["groups"]), "逐组填写人工检查结果")
    status = dict(pass_count=0, retake=[], risk=[])
    for group, row in zip(plan["groups"], rows):
        title = group["title"]
        tv.require(row["title"] == title and row["kind"] == group["kind"], f"组名、类型或顺序变化 {title}")
        tv.require(row["verdict"] in ("pass", "retake", "risk"), f"待检查 {title}")
        tv.described(row, "note", title)
        if row["verdict"] == "pass":
            status["pass_count"] += 1
        else:
            status[row["verdict"]].append(dict(title=title, note=row["note"]))
    return dict(schema=SCHEMA, version=version, **status)


def latest(root):
    """Compact hand-off for director next. Never silently fall back to an older review."""
    parent = tv.asset(root, PARENT)
    versions = [p.name for p in parent.glob("v*") if p.is_dir() and re.fullmatch(r"v[0-9]{3,}", p.name)]
    if not versions:
        return dict(state="unplanned", action="按角色和道具分组，用 tv_anime_consistency.py 生成作画检查页")
    version = max(versions, key=lambda name: int(name[1:]))
    result = dict(version=version, review=f"{PARENT}/{version}/review.json")
    try:
        report = check(root, version)
        inputs_used = tv.READ(tv.asset(parent, f"{version}/manifest.json"))["sources"]
        films = sorted(path for path in inputs_used if re.fullmatch(r"exports/v[0-9]{3,}/film\.mp4", path))
        state = "retake" if report["retake"] else "risk" if report["risk"] else "pass"
        result.update(state=state, films=films, passed=report["pass_count"],
                      risk=[g["title"] for g in report["risk"]], retake=[g["title"] for g in report["retake"]])
    except (OSError, LookupError, ValueError, TypeError) as exc:
        result.update(state="needs_review", reason=str(exc))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", default="drafts/consistency.json", help="本任务内分组计划")
    mode.add_argument("--check", metavar="v001", help="只核对已有的人工检查和材料摘要")
    args = parser.parse_args()
    root = tv.project(args.task)
    result = check(root, args.check) if args.check else build(root, args.plan)
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 1 if result.get("retake") else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, LookupError, ValueError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"TV consistency: {exc}")
