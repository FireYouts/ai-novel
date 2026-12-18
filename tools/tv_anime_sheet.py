"""Offline production contact sheet, generated from the checked animation plan."""
from __future__ import annotations

from html import escape
import os
from pathlib import Path, PureWindowsPath
from urllib.parse import quote


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f5f3ed;color:#182d39;font:16px/1.65 system-ui,'Microsoft YaHei',sans-serif;overflow-wrap:anywhere}
header{background:#142e3c;color:#fffaf3;border-top:6px solid #d67651}
main,.wrap{width:min(1160px,92%);margin:auto;padding:30px 0}main{padding-top:0}
h1,h2,h3,p,figure{margin:0}h1,h2{font-family:'Noto Serif SC',SimSun,serif;line-height:1.35}
h1{margin:12px 0;font-size:clamp(27px,4vw,45px)}h2{margin:32px 0 12px;font-size:25px}
small,dt,figcaption,footer{color:#526874;font-size:14px}header small{color:#f0c092;letter-spacing:.12em}
nav{background:#fffdf8;border-bottom:1px solid #dbd8ce;position:sticky;top:0;z-index:2}
nav div.wrap{display:flex;gap:22px;padding:11px 0;overflow:auto;white-space:nowrap}
a{color:#15655f;text-underline-offset:4px}nav a{text-decoration:none;font-weight:700}
a:hover,a:focus,summary:hover{color:#ae4625}section,article{scroll-margin-top:70px}
article{background:#fffefa;border:1px solid #dedfd5;border-radius:9px;padding:20px;margin:0 0 14px}
article:target{border-color:#ba623f}h3{font-size:19px}h3 b{color:#b04725;margin-right:.75em}
.row{display:flex;align-items:baseline;justify-content:space-between;gap:6px 22px;flex-wrap:wrap}
code{font:14px/1.8 Consolas,monospace;color:#25575d;font-variant-numeric:tabular-nums}
dl{display:grid;grid-template-columns:5em minmax(0,1fr);gap:7px 12px;margin:14px 0 4px}dd{margin:0;white-space:pre-wrap}
.mosaic{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:14px}
.mosaic article{margin:0}.poses{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,235px),1fr));gap:12px;margin:14px 0}
figure{border-top:2px solid #d4ded7;padding-top:8px}figcaption{padding:5px 0}img{display:block;width:100%;height:190px;object-fit:contain;background:#edf0ee;border-radius:5px}
.notes{background:#f4f2e9;padding:9px 13px;margin:10px 0;border-left:3px solid #ca7347}
details{margin-top:13px;border-top:1px solid #dedfd5;padding-top:10px}summary{cursor:pointer;color:#14645f}
.strip{display:flex;overflow:auto;gap:4px;padding:8px 0 14px}.strip a{padding:6px 14px;min-width:65px;white-space:nowrap;text-align:center;background:#285160;color:white;text-decoration:none;border-radius:4px;flex-basis:0}
.strip a:nth-child(even){background:#23685e}.strip a:hover{background:#a04b30}footer{border-top:1px solid #dad9cf;padding-top:20px;margin-top:32px}
@media(max-width:600px){article{padding:14px}dl{grid-template-columns:4.5em minmax(0,1fr);gap:5px}}
@media print{nav,.strip{display:none}article,figure{break-inside:avoid}body{background:white}}
"""


def _e(value):
    return escape(str(value), quote=True)


def _fields(*pairs):
    cells = "".join(f"<dt>{key}</dt><dd>{_e(value)}</dd>" for key, value in pairs if value)
    return f"<dl>{cells}</dl>" if cells else ""


def _range(a, b):
    return f"<code>F{a}–{b - 1} · {b - a} 格</code>"


def _image(root, folder, name, label, allowed):
    """Only show selected in-task files that survived the art checks."""
    if (not name or name not in allowed or PureWindowsPath(name).anchor
            or ".." in PureWindowsPath(name).parts or ":" in name):
        return ""
    path = (root / name).resolve()
    if (not path.is_relative_to(root) or not path.is_file() or
            path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".avif"}):
        return ""
    url = quote(Path(os.path.relpath(path, folder)).as_posix(), safe="/")
    return (f'<a href="{url}" target="_blank" rel="noopener">'
            f'<img loading="lazy" alt="{_e(label)}" src="{url}"></a>')


def _beats(beats):
    cards = []
    for beat in beats:
        a, b = beat["range"]
        body = _fields(("缘起", beat.get("cause")), ("结果", beat.get("result")),
                       ("声音", beat.get("sound")), ("尾部留白", f'{beat["hold"]} 格' if beat.get("hold") else ""))
        for line in beat.get("lines", []):
            body += (f'<p class="notes"><b>{_e(line["speaker"])}</b>　{_e(line["text"])}<br>'
                     f'<small>{_e(line.get("reading", ""))} · 计划 {line["frames"]} 格</small></p>')
        cards.append(f'<article><div class="row"><h3><b>{_e(beat["id"])}</b>{_e(beat["action"])}</h3>'
                     f'{_range(a, b)}</div>{body}</article>')
    return "".join(cards)


def _shots(plan, shots, art, image):
    rows = plan["shots"]
    links = "".join(f'<a href="#s{i}" style="flex-grow:{row["end"] - row["start"]}">{_e(row["id"])}</a>'
                    for i, row in enumerate(rows))
    out = [f'<div class="strip">{links}</div>']
    for cue in plan.get("cut_review", []):
        out.append(f'<p class="notes"><b>{_e(cue["before"])} → {_e(cue["after"])}　共同的姿势图在切点两边都被剪掉</b><br>'
                   f'{_e(cue["state"])} 请看前镜源 F{cue["left_frame"]} 与后镜源 F{cue["right_frame"]} 及其邻帧，'
                   '确认观众能看清这一变化。若动作缺失，调整切点或把必要姿势画在选段内。</p>')
    for i, row in enumerate(rows):
        sid = row["id"]
        shot = shots[sid]
        start, end = row["start"], row["end"]
        a, b = shot["use"]
        ref = row.get("beat_id", [])
        beats = ref if isinstance(ref, str) else " · ".join(ref)
        out.append(f'<article id="s{i}"><div class="row"><h3><b>{_e(sid)}</b>{_e(shot["purpose"])}</h3>'
                   f'{_range(start, end)}</div><small>源片 F{a}–{b - 1}　{_e(shot["engine"]["mode"])}　'
                   f'{_e(beats)}</small>')
        out.append(_fields(("机位", shot.get("camera")), ("空间", shot["layout"]), ("入镜", shot["start"]),
                           ("变化", shot["action"]), ("切出", shot["end"]),
                           ("素材", " · ".join(row.get("assets", [])))))
        for anchor in plan.get("outside_cut", []):
            if anchor["id"] != sid:
                continue
            f = anchor["source_frame"]
            out.append(f'<p class="notes"><b>剪点复看</b>　源 F{f} 的参考图在选段外。'
                       '它会影响生成。请在选段内和相邻镜核实动作是否真正出现。</p>')
            pic = image(anchor["file"], f"{sid} 源 F{f} 选段外", art.get("files_by_shot", {}).get(sid, []))
            if pic:
                out.append(f'<details><summary>查看选段外的参考图</summary><div class="poses">{pic}</div></details>')
        for cue in plan.get("speech", []):
            if cue["start"] < end and start < cue["end"]:
                voice = "后配" if cue["origin"] == "dub" else "镜内生成"
                out.append(f'<p class="notes"><b>{_e(cue["speaker"])}</b>　{_e(cue["text"])}　'
                           f'<small>{voice}</small>　{_range(cue["start"], cue["end"])}</p>')
        poses = {p["frame"]: p for p in row.get("poses", [])}
        keys = {p["frame"]: p for p in art.get("shots", {}).get(sid, [])}
        if poses or keys:
            out.append('<div class="poses">')
            for f in sorted(poses.keys() | keys.keys()):
                p, key = poses.get(f, {}), keys.get(f, {})
                pic = image(key.get("file"), f"{sid} 选段 F{f}", art.get("files_by_shot", {}).get(sid, []))
                roles = dict(study="仅预演", guide="引导图", first="首帧", last="尾帧",
                             render="直接渲染", ref_image="多参图")
                role = roles.get(key.get("slot"), "参考图") if pic else "预排姿势"
                out.append(f'<figure>{pic}<figcaption>{role}　全片 F{start+f} · 源 F{a+f} · 选段 F{f}</figcaption>'
                           f'<p>{_e(p.get("pose",""))}</p><small>{_e(p.get("contact",""))}</small></figure>')
            out.append("</div>")
        out.append('<details><summary>展开作画与声音要求</summary>' +
                   _fields(("拍摄说明", shot.get("description")), ("声音", shot.get("soundscape")),
                           ("原画复核", shot.get("key_review") if art.get("shots") else None)) +
                   "</details></article>")
    return "".join(out)

def _art(data, art, image):
    out = []
    kinds = dict(character="人物", prop="道具", scene="场景", effect="效果", style="画风")
    for asset in data.get("assets", []):
        idx = asset["id"]
        allowed = art.get("files_by_asset", {}).get(idx, [])
        if not allowed:
            continue
        views = {asset["file"]: "选用图"}
        for view, name in asset.get("views", {}).items():
            title = dict(front="正面", side="侧面", back="背面").get(view, view)
            views[name] = " · ".join(filter(None, [views.get(name), title]))
        pics = []
        for name, title in views.items():
            thumb = image(name, f"{idx} {title}", allowed)
            if thumb:
                pics.append(f"<figure>{thumb}<figcaption>{_e(title)}</figcaption></figure>")
        out.append(f'<article><h3><b>{_e(idx)}</b>{kinds.get(asset["kind"],"素材")}</h3>'
                   f'<div class="poses">{"".join(pics)}</div>' +
                   _fields(("镜号与用途", asset.get("usage")), ("比例", asset.get("scale")), ("范围", asset.get("limited")),
                           ("选用依据", asset.get("review"))) + "</article>")
    chart = data.get("scale_board", {})
    scale = image(chart.get("file"), "比例总览", art.get("files", []))
    if scale:
        out.append(f'<article><h3>比例总览</h3>{scale}<p>{_e(chart.get("review",""))}</p></article>')
    return '<div class="mosaic">' + "".join(out) + "</div>" if out else ""


def render(root: Path, folder: Path, data: dict, board: dict | None, report: dict) -> str:
    """Render the reviewed scope only. No writing files or executing scripts."""
    root, folder = root.resolve(), folder.resolve()
    if not folder.is_relative_to(root):
        raise ValueError("审阅页须在动画任务内")
    stage = report["through"]
    labels = dict(story="故事", script="剧本", board="分镜", assets="素材", keys="原画")
    title = _e((board or {}).get("title") or data.get("title") or "日式动画制作")
    story = data["story"] if "story" in report else {}
    beats = report.get("script", {}).get("beats", [])
    shots = report.get("shots", [])
    art = report.get("art", {}) if stage in ("assets", "keys") else {}
    frames = report.get("frames", data.get("frames"))
    duration = f"{frames / 24:g} 秒 · {frames} 格" if type(frames) is int else "时长待定"
    sections = []
    heading = f"{duration}　·　24 fps　·　{len(beats)} 拍　·　{len(shots)} 镜"
    note = "帧号从零起，范围显示首格与末格。全片按剪辑计时，源片保留剪掉的头尾，选段从剪入处重新起算。"
    if report.get("sources"):
        names = {"novel": "小说", "script": "剧本", "board": "分镜"}
        materials = report["sources"]
        originals = _fields(*[(label, materials[k]["file"]) for k, label in names.items() if k in materials])
        title_source = "作者来稿与 AI 分镜" if data["entry"] == "script" else "作者来稿"
        sections.append(("originals", title_source, "<article>" + originals + "</article>"))
        if stage == "assets":
            heading = f"第 1 步　·　{len(art['selected'])} 项素材　·　{len(art['files'])} 张选用图"
            note = "对照选定分镜复看三视图、场景方向、道具状态和比例。点击缩图查看原件。"
        else:
            heading = f"{duration}　·　24 fps　·　{len(shots)} 镜"

    def image(name, label, allowed):
        if name not in art.get("files", []):
            return ""
        return _image(root, folder, name, label, allowed)

    if story:
        cast = "、".join(p["name"] for p in story.get("characters", []))
        opening = _fields(("情绪", story.get("emotion")), ("人物", cast),
                          ("保留", "\n".join(story.get("keep", []))))
        opening += '<details open><summary>故事正文</summary><p style="white-space:pre-wrap">'
        opening += _e(story["text"]) + "</p></details>"
        sections.append(("story", "故事", "<article>" + opening + "</article>"))
    if beats:
        sections.append(("beats", "剧本节拍", _beats(beats)))
    if shots and board:
        body = _shots(report, {s["id"]: s for s in board["shots"]}, art, image)
        sections.append(("shots", "镜头与姿势", body))
    if art:
        gallery = _art(data, art, image)
        if gallery:
            sections.append(("art", "选用素材", gallery))
        elif data.get("assets_note"):
            sections.append(("art", "素材说明", "<article>" + _e(data["assets_note"]) + "</article>"))
    nav = "".join(f'<a href="#{key}">{label}</a>' for key, label, _ in sections)
    body = "".join(f'<section id="{key}"><h2>{label}</h2>{content}</section>'
                   for key, label, content in sections)
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'">
<title>{title} · 导演审阅</title><style>{STYLE}</style></head><body>
<header><div class="wrap"><small>导演审阅　/　核对至{labels[stage]}</small>
<h1>{title}</h1><div>{heading}</div>
</div></header><nav><div class="wrap">{nav}</div></nav><main>
<p class="notes">{note}</p>
{body}<footer>结构及文件检查不代表画面通过。点击缩图看选用原图，再按实际速度复看动作、接镜与声音。移动审阅页时请保留任务内的目录关系。</footer>
</main></body></html>"""
