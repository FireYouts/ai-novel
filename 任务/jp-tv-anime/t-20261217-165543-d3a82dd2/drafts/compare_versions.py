"""Build the 32 s V3.5/V3.6 review bundle on Windows.

Run drafts/compare_versions.py with the ComfyUI Python (Pillow), ffmpeg and
ffprobe. Both inputs are finished episodes. Nothing is read from the raw TTS
or interrupted production takes. The two-up copy keeps the old AAC intact.
"""
import argparse
import hashlib
import json
import subprocess as sp
import tempfile
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OLD_ID = "t-20261217-142948-ecf08dae"
OLD_SHA = "3254e578fe4e8b5f9830686b0fbd778efad87afc62d8967992c765c12b8759f6"
COUNT, FPS = 768, 24
W, H = 2048, 1152
BG, PANEL, TEXT, DIM = "#0F222D", "#162F3D", "#F6F8F6", "#BCD0D7"
PALE, JADE = "#FFD4AC", "#78E0CF"
SIDES = [
    ("旧版", "V3.5", "H3   864 × 480   /   Turbo 6 步", PALE),
    ("新版", "V3.6", "H3   1344 × 768   /   标准 20 步", JADE),
]
# Frame 0 is the first video sample. Coordinates refer to both finished frames.
POINTS = [
    (0, "开场", .50, .49),
    (101, "举指", .493, .328),
    (122, "转头", .56, .32),
    (174, "凳子", .51, .39),
    (219, "反问", .588, .552),
    (270, "叫停", .51, .376),
    (366, "第一圈", .58, .51),
    (401, "揭布", .564, .402),
    (490, "飞吻", .621, .394),
    (558, "怀表", .489, .485),
    (634, "过弯", .49, .39),
    (686, "伸掌", .462, .37),
    (690, "切 Q 版", .59, .41),
    (712, "撞掌", .612, .395),
    (723, "甩尾", .286, .387),
    (740, "接字", .603, .404),
]
SHEET = (101, 219, 490, 712)
MOVIE, IMAGE, PAGE = "新旧同屏.mp4", "同帧对照.png", "新旧对照.html"
REPORT = "新旧核验.json"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def capture(command, *args):
    return sp.check_output([command, "-v", "error", *map(str, args)])


def probe(path, w, h):
    """Check actual presentation times even if an encoder emitted B frames."""
    stream_info = json.loads(capture("ffprobe", "-show_streams", "-show_packets",
        "-show_entries", "stream=index,codec_type,codec_name,width,height,time_base,"
        "sample_rate,channels,avg_frame_rate,start_time,duration:packet=stream_index,pts,duration",
        "-of", "json", path))
    video, = (s for s in stream_info["streams"] if s["codec_type"] == "video")
    audio, = (s for s in stream_info["streams"] if s["codec_type"] == "audio")
    if (video["codec_name"], video["width"], video["height"], Fraction(video["avg_frame_rate"])) != (
            "h264", w, h, FPS):
        raise ValueError(f"Unexpected video format in {path}")
    if (audio["codec_name"], int(audio["sample_rate"]), audio["channels"]) != ("aac", 48000, 2):
        raise ValueError(f"Unexpected audio format in {path}")
    if any(float(t["start_time"]) != 0 or float(t["duration"]) != COUNT / FPS for t in (video, audio)):
        raise ValueError(f"Unexpected timing in {path}")

    def timeline(stream):
        unit = Fraction(stream["time_base"])
        return sorted((p["pts"] * unit, p["duration"] * unit)
                      for p in stream_info["packets"] if p["stream_index"] == stream["index"])

    if timeline(video) != [(Fraction(i, FPS), Fraction(1, FPS)) for i in range(COUNT)]:
        raise ValueError(f"Video samples are not contiguous at 24 fps in {path}")
    sp.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "3", "-i", str(path),
            "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)

    def audio_digest(codec):
        out = capture("ffmpeg", "-nostdin", "-xerror", "-i", path, "-map", "0:a:0",
                      "-c:a", codec, "-f", "hash", "-hash", "sha256", "-")
        return out.decode("ascii").strip().split("=")[1]

    times = "".join(f"{a},{b}\n" for a, b in timeline(audio)).encode("ascii")
    sound = dict(aac=audio_digest("copy"), pcm_s32le=audio_digest("pcm_s32le"),
                 timecodes=hashlib.sha256(times).hexdigest())
    return dict(sha256=sha(path), bytes=path.stat().st_size, canvas=[w, h], frames=COUNT,
                fps=FPS, duration_s=COUNT / FPS, sound_sha256=sound)


@lru_cache(maxsize=16)
def font(size, bold):
    return ImageFont.truetype("C:/Windows/Fonts/" + ("msyhbd.ttc" if bold else "msyh.ttc"), size)


def write(draw, x, y, caption, size, color=TEXT, bold=False, align="lm"):
    draw.text((x, y), caption, font=font(size, bold), fill=color, anchor=align)


def headings(draw, x, y, w, size):
    for n, (name, version, mode, color) in enumerate(SIDES):
        left = x + n * w
        draw.rounded_rectangle((left + size, y - size, left + 4 * size, y + size), 9, color)
        write(draw, left + size * 2.5, y - 2, name, size, BG, True, "mm")
        write(draw, left + size * 4.5, y - 2, version, size + 8, TEXT, True)
        write(draw, left + w - size, y - 2, mode, size, color, True, "rm")


def encode(old, new, path):
    """Use FFmpeg's timestamps for all three rows. Labels never cover the image."""
    header = Image.new("RGB", (2560, 90), BG)
    headings(ImageDraw.Draw(header), 0, 45, 1280, 29)
    footer = Image.new("RGB", (2560, 70), PANEL)
    draw = ImageDraw.Draw(footer)
    write(draw, 25, 34, "《坐好，薇斯纳！》   前两幕", 29, TEXT, True)
    write(draw, 1280, 34, "生成参数只标注 H3 动画段    ·    两版成片均为 2048 × 1152", 25, DIM, False, "mm")
    write(draw, 2529, 34, "24 帧/秒    ·    沿用旧版音轨", 26, TEXT, False, "rm")
    top = path.with_name("header.png")
    bottom = path.with_name("footer.png")
    header.save(top)
    footer.save(bottom)
    scale = ("scale=1280:720:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709,"
             "setsar=1,format=yuv420p")
    band = ("scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,"
            f"setsar=1,format=yuv420p,tpad=stop={COUNT - 1}:stop_mode=clone")
    graph = (f"[0:v]{scale}[a];[1:v]{scale}[b];[a][b]hstack=inputs=2[pair];"
             f"[2:v]{band}[title];[3:v]{band}[notes];"
             "[title][pair][notes]vstack=inputs=3:shortest=1[view]")
    sp.run(["ffmpeg", "-nostdin", "-n", "-v", "error", "-xerror",
            "-threads", "2", "-i", str(old), "-threads", "2", "-i", str(new),
            "-framerate", str(FPS), "-i", str(top), "-framerate", str(FPS), "-i", str(bottom),
            "-filter_complex_threads", "3", "-filter_complex", graph, "-map", "[view]",
            "-map", "0:a:0", "-map_metadata", "-1", "-c:a", "copy", "-c:v", "libx264",
            "-threads", "5", "-preset", "fast", "-crf", "15", "-g", "48",
            "-maxrate", "19M", "-bufsize", "22M", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart",
            str(path)], check=True)
    if path.stat().st_size >= 90_000_000:
        raise ValueError("Comparison is over 90 MB")


def crop_at(source, frame, box):
    x, y, w, h = box
    # Select by frame number (no playback-time rounding). Crop after RGB conversion
    # so both versions use the same pixel indices, even on odd luma coordinates.
    pixels = capture("ffmpeg", "-nostdin", "-xerror", "-threads", "2", "-i", source,
                     "-an", "-filter_threads", "2", "-vf",
                     f"select=eq(n\\,{frame}),scale=iw:ih:in_color_matrix=bt709,"
                     f"format=rgb24,crop={w}:{h}:{x}:{y}", "-frames:v", "1", "-f", "rawvideo", "-")
    return Image.frombytes("RGB", (w, h), pixels)


def contact(old, new, path):
    w, h, margin = 984, 534, 14
    canvas = Image.new("RGB", (2 * (w + margin), 178 + (h + 65) * len(SHEET) + 73), BG)
    draw = ImageDraw.Draw(canvas)
    write(draw, 28, 47, "坐好，薇斯纳！   /   前两幕", 38, TEXT, True)
    write(draw, canvas.width - 28, 49, "同帧局部    ·    成片原始像素", 28, DIM, False, "rm")
    draw.rectangle((0, 93, canvas.width, 177), fill=PANEL)
    headings(draw, 0, 135, w + margin, 26)
    crops = []
    for frame, name, cx, cy in POINTS:
        if frame not in SHEET:
            continue
        box = [round(cx * W - w / 2), round(cy * H - h / 2), w, h]
        pos = 178 + len(crops) * (h + 65)
        write(draw, 25, pos + 31, name, 29, TEXT, True)
        write(draw, canvas.width - 25, pos + 31, f"F{frame:03}     /     {frame/FPS:.3f} 秒",
              25, DIM, True, "rm")
        for n, source in enumerate((old, new)):
            x = margin // 2 + (w + margin) * n
            canvas.paste(crop_at(source, frame, box), (x, pos + 65))
        crops.append(dict(frame=frame, region_xywh=box))
    write(draw, canvas.width // 2, canvas.height - 38,
          "各行均截自同一时刻、相同位置。两次生成的表情和动作进度会有差异。",
          25, DIM, False, "mm")
    canvas.save(path)
    return crops


def main(version, replace):
    old = ROOT.parent / OLD_ID / "exports/v001/film.mp4"
    new = ROOT / "exports" / version / "film.mp4"
    targets = {f: ROOT / ("results" if f == REPORT else "exports") / f
               for f in (MOVIE, PAGE, IMAGE, REPORT)}
    for path in targets.values():
        if path.exists() and not replace:
            raise FileExistsError(path)
        path.parent.mkdir(exist_ok=True)
    print("Checking both masters and complete audio", flush=True)
    inputs = [probe(p, W, H) for p in (old, new)]
    if inputs[0]["sha256"] != OLD_SHA:
        raise ValueError("The old master changed")
    if inputs[0]["sound_sha256"] != inputs[1]["sound_sha256"]:
        raise ValueError("Audio data or timing differs between masters")
    for record, src in zip(inputs, (old, new)):
        record["source"] = src.relative_to(ROOT.parent).as_posix()
    with tempfile.TemporaryDirectory(dir=ROOT / "exports", prefix="review-") as tmp:
        scratch = Path(tmp)
        print("Encoding two-up review at the original frame rate", flush=True)
        encode(old, new, scratch / MOVIE)
        pair = probe(scratch / MOVIE, 2560, 880)
        if pair["sound_sha256"] != inputs[0]["sound_sha256"]:
            raise ValueError("Two-up audio changed")
        print("Taking lossless 1:1 frame crops", flush=True)
        crops = contact(old, new, scratch / IMAGE)
        markup = (HTML.replace("@@OLD@@", OLD_ID).replace("@@VERSION@@", version)
                  .replace("@@POINTS@@", json.dumps(POINTS, ensure_ascii=False)))
        (scratch / PAGE).write_text(markup, encoding="utf8")
        report = dict(sources=inputs, comparison=pair, aac_copied_from=inputs[0]["source"],
                      crops=crops, image_sha256=sha(scratch / IMAGE), page_sha256=sha(scratch / PAGE))
        (scratch / REPORT).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf8")
        for filename, target in targets.items():
            (scratch / filename).replace(target)
    print(f"Checked {COUNT} frames per file and matching AAC, PCM and timestamps")
    print("\n".join(map(str, targets.values())))


HTML = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<title>坐好，薇斯纳！ · 前两幕新旧对照</title>
<style>
*{box-sizing:border-box}
:root{--bg:#0c1922;--panel:#132731;--raised:#213c49;--edge:#2a4350;--ink:#f3f6f5;--other:#b0c5ce;--jade:#78e0cf;--peach:#ffd4ac}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 "Microsoft YaHei",system-ui,sans-serif}
#review{width:min(100%,1960px);margin:auto;padding:clamp(12px,1.55vw,27px);padding-top:17px}
#review:fullscreen{max-width:none;background:var(--bg);overflow:auto}
header,.heading,nav,.controls,.bar,.row,.group,.labels,.info,footer{display:flex;align-items:center;gap:9px}
header,.bar,.row,.labels,.info,footer{justify-content:space-between}
header{margin-bottom:17px;flex-wrap:wrap}
.heading{gap:15px}
.crest{width:48px;height:48px}
h1{font-size:clamp(20px,2vw,31px);margin:0;line-height:1.3;letter-spacing:.035em}
.sub{font-size:15px;color:var(--other);border-left:1px solid #43606c;padding-left:16px}
a{color:var(--other);text-decoration:none;font-size:13px}
button,a{touch-action:manipulation}
button{font:inherit;cursor:pointer;background:none;border:0;color:var(--other);white-space:nowrap}
button,nav a{padding:7px 12px;display:inline-flex;align-items:center;justify-content:center;gap:6px;border-radius:8px}
button:hover,nav a:hover{color:#fff;background:var(--raised)}
button:disabled{cursor:default;opacity:.45}
nav a,.outlined{border:1px solid var(--edge)}
a:hover{color:white}
:focus-visible{outline:2px solid var(--peach);outline-offset:2px}
svg{display:block;flex-shrink:0}
button svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.85;stroke-linecap:round;stroke-linejoin:round}
#stage{display:grid;gap:14px;grid-template-columns:repeat(2,minmax(0,1fr))}
article{--accent:var(--peach);min-width:0;background:var(--panel);border:1px solid var(--edge);border-radius:13px;overflow:hidden}
#fresh{--accent:var(--jade)}
.labels{padding:11px 14px}
.labels .group{gap:12px}
h2{font-size:17px;color:var(--accent);margin:0}
h2 b{font-size:14px;padding:4px 8px;color:var(--bg);background:var(--accent);border-radius:6px;margin-right:8px}
.spec{color:var(--other);font-size:13px;white-space:nowrap}
.labels a{color:var(--accent)}
.viewport{position:relative;width:100%;background:#050c11;aspect-ratio:16/9;overflow:hidden;cursor:zoom-in;touch-action:manipulation}
#stage.single{grid-template-columns:1fr;max-width:min(100%,max(65vh,calc((100vh - 318px) * 1.7778)));margin:auto}
.viewport.zoom{cursor:grab;touch-action:none}
.viewport.zoom:active{cursor:grabbing}
video{position:absolute;pointer-events:none}
[hidden]{display:none!important}
.notice{position:absolute;inset:0;display:grid;place-items:center;text-align:center;color:var(--other);padding:18px}
#dock{background:var(--panel);padding:13px 17px;margin-top:14px;border:1px solid var(--edge);border-radius:13px}
#scrub{flex:1;min-width:50px;height:25px;margin:0;accent-color:var(--jade);cursor:pointer}
.time,code{font:600 15px/1.5 Consolas,monospace;font-variant-numeric:tabular-nums;white-space:nowrap}
.time{color:var(--other)}
#clock{color:var(--ink)}
code{color:var(--jade);padding:3px 9px;background:var(--bg);border-radius:6px}
.row{gap:16px}
.bar{margin-top:10px;flex-wrap:wrap}
.group{gap:4px}
.segment{padding:3px;border-radius:10px;background:var(--bg)}
.segment button{padding:5px 10px}
.segment button.active{color:white;background:#305161}
#play{background:var(--jade);color:var(--bg);font-weight:bold;padding-inline:16px}
#play:hover{background:#a1eee1}
#sound{min-width:70px}
#play .pause,#play.active .start,#sound .off,#sound.quiet .on{display:none}
#play.active .pause,#sound.quiet .off{display:block}
#marks{display:grid;grid-template-columns:repeat(16,minmax(0,1fr));gap:6px;margin-top:11px}
#marks button{border:1px solid var(--edge);padding:6px 2px;gap:6px;font-size:13px}
#marks button span{font:13px Consolas,monospace;color:#94afb9}
#marks .active{border-color:var(--jade);background:#1c3a41;color:#fff}
#marks .active span{color:var(--jade)}
#marks .issue{border-color:#88694a;color:var(--peach)}
#marks .issue.active{border-color:var(--peach)}
#marks .issue span{color:var(--peach)}
.info,footer{gap:8px;flex-wrap:wrap}
.info{margin:15px 2px 0;color:var(--other);font-size:13px}
.info b{font-size:14px;color:var(--ink)}
footer{font-size:13px;color:var(--other);margin-top:15px}
footer strong{font-weight:normal;color:var(--jade)}
#fallback{border:1px solid #95684b;background:#392e2b;color:var(--peach);padding:12px 17px;border-radius:10px;margin-bottom:14px}
#fallback a{text-decoration:underline;color:inherit}
@media(max-height:810px) and (min-width:960px){
 #review{padding-top:9px}header{margin-bottom:10px}.crest{width:38px;height:38px}h1{font-size:24px}
 .labels{padding-block:8px}#dock{margin-top:10px;padding-block:9px}.bar{margin-top:6px}
 #marks,.info,footer{margin-top:8px}#marks button{padding-block:4px}
}
@media(max-width:1480px){#marks{grid-template-columns:repeat(8,minmax(0,1fr))}}
@media(max-width:1180px){
 .bar .group{gap:2px}button{padding:7px 9px}.segment button{padding:5px 8px}
 #play{padding-inline:12px}.spec{font-size:12px}.labels .group{gap:8px}.labels{padding:10px}
 #marks{gap:6px}
}
@media(max-width:955px){
 .sub,.labels a span{display:none}.labels .group{gap:6px}#stage{gap:9px}
 #review{padding:10px}.heading{gap:9px}.crest{width:39px;height:39px}
 h2{font-size:15px}h2 b{font-size:13px;padding:3px 5px;margin-right:6px}
 .labels{padding:8px}.spec{font-size:11px}#dock{padding:9px}.bar{justify-content:flex-start}
 header{margin-bottom:11px}
}
@media(max-width:740px){#marks{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:720px){
 #stage{grid-template-columns:1fr}
 #stage.single{max-width:100%}.viewport{max-height:32vh}.single .viewport{max-height:70vh}
 nav{gap:5px}nav a,nav button{font-size:12px;padding:4px 6px}
 header{gap:5px}.crest{width:30px;height:30px}
 .labels .group{gap:10px}.spec{font-size:12px}
 #dock{margin-top:9px}.bar{gap:7px}.bar button{font-size:13px}
 #marks button{padding-block:5px}#marks button span{font-size:12px}
 .time,code{font-size:13px}.length,.wide{display:none}.row{gap:8px}
 .info,footer{display:block;font-size:12px}.info span,footer span{display:block}
}
@media(max-width:470px){#marks button{flex-direction:column;gap:1px}.heading{gap:4px}.crest{display:none}h1{font-size:18px}.controls{gap:3px}nav a,nav button{padding-inline:4px}.labels{padding-inline:6px}}
</style>
</head>
<body>
<main id="review">
 <header>
  <div class="heading">
   <svg class="crest" aria-hidden="true" viewBox="0 0 50 50">
    <rect x="1" y="1" width="48" height="48" rx="14" fill="#20464f"/>
    <g fill="none" stroke="#8ae9d9" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">
     <path d="M14 25h21v6a7 7 0 0 1-7 7h-7a7 7 0 0 1-7-7Z M35 26c8-2 8 8-1 8M10 39h29"/>
     <path d="M17 20c3-4-4-5 0-10M23 20c4-4-3-6 1-11" stroke-width="2"/>
    </g><path fill="#ffd4ac" d="M34 9c1 4 2 6 7 7q-6 1-7 7-1-6-7-7 6-1 7-7"/>
   </svg>
   <h1>坐好，薇斯纳！</h1><span class="sub">前两幕　新旧对照</span>
  </div>
  <nav aria-label="其他文件与显示">
   <a href="同帧对照.png" target="_blank" rel="noopener">同帧图 ↗</a>
   <a href="新旧同屏.mp4" target="_blank" rel="noopener">同屏片 ↗</a>
   <button id="full" class="outlined"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 4H4v4m12-4h4v4M4 16v4h4m12-4v4h-4"/></svg><span>全屏</span></button>
  </nav>
 </header>
 <div id="fallback" hidden role="alert">请确认两部成片均在原目录中。也可以<a href="新旧同屏.mp4">直接播放同屏片</a>。</div>
 <div id="stage">
  <article id="old">
   <div class="labels">
    <div class="group"><h2><b>旧版</b>V3.5</h2><span class="spec">H3　864 × 480　Turbo 6 步</span></div>
    <a href="../../@@OLD@@/exports/v001/film.mp4" target="_blank" rel="noopener"><span>成片</span> ↗</a>
   </div>
   <div class="viewport" title="单击放大，拖动查看两侧相同位置"><video playsinline preload="auto" disablepictureinpicture></video><div class="notice">载入旧版…</div></div>
  </article>
  <article id="fresh">
   <div class="labels">
    <div class="group"><h2><b>新版</b>V3.6</h2><span class="spec">H3　1344 × 768　标准 20 步</span></div>
    <a href="@@VERSION@@/film.mp4" target="_blank" rel="noopener"><span>成片</span> ↗</a>
   </div>
   <div class="viewport" title="单击放大，拖动查看两侧相同位置"><video playsinline muted preload="auto" disablepictureinpicture></video><div class="notice">载入新版…</div></div>
  </article>
 </div>
 <section id="dock" aria-label="同步播放控制">
  <div class="row">
   <code id="frame">F000</code>
   <input id="scrub" aria-label="同步定位帧" type="range" min="0" max="767" value="0" step="1">
   <div class="time"><span id="clock">00:00.000</span><span class="length"> / 00:32</span></div>
  </div>
  <div class="bar">
   <div class="controls">
    <button id="play" disabled>
     <svg class="start" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6 4v16l13-8Z"/></svg>
     <svg class="pause" viewBox="0 0 24 24" aria-hidden="true"><path stroke-width="5" d="M7 5v14m10-14v14"/></svg>
     <span>播放</span>
    </button>
    <button id="prev" class="outlined" title="上一帧（←）">上一帧</button>
    <button id="next" class="outlined" title="下一帧（→）">下一帧</button>
    <button id="sound" title="仅播放旧版音轨">
     <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9h4l5-4v14l-5-4H3Z"/><path class="on" d="M16 8q4 4 0 8m3-11q7 7 0 14"/><path class="off" d="M16 9l6 6m-6 0 6-6"/></svg>
     <span>静音</span>
    </button>
   </div>
   <div class="group segment" aria-label="播放速度">
    <button data-rate=".25">0.25×</button><button data-rate=".5">0.5×</button><button data-rate="1" class="active">1×</button>
   </div>
   <div class="group segment" aria-label="画面大小">
    <button data-zoom="fit" class="active">全景</button><button data-zoom="native" title="成片原始像素">1:1</button><button data-zoom="4" title="按全景放大四倍">4×</button>
   </div>
   <div class="group segment" aria-label="画面切换">
    <button data-pane="pair" class="active">并排</button><button data-pane="old">只看旧版</button><button data-pane="fresh">只看新版</button>
   </div>
  </div>
 </section>
 <div class="info"><b>关键帧</b><span id="hint">单击画面放大至原始像素，拖动同时查看两侧细节。</span></div>
 <div id="marks" aria-label="跳到指定帧"></div>
 <footer>
  <span>两版均为 <strong>2048 × 1152</strong>，24 帧/秒。H3 参数仅指生成段。原配音相同，同一帧的动作可能不同。</span>
  <span class="wide">空格　播放 / 暂停　　 ← →　逐帧　　 1 / 2 / 3　旧 / 新 / 并排</span>
 </footer>
</main>
<script>
"use strict";
const $=id=>document.getElementById(id), group=attr=>Array.from(document.querySelectorAll('[data-'+attr+']'));
const points=@@POINTS@@;
const panes=['old','fresh'].map(id=>{
 const block=$(id);
 return {block,id,box:block.querySelector('.viewport'),v:block.querySelector('video'),
         link:block.querySelector('a'),notice:block.querySelector('.notice')};
});
const [lead,follow]=panes.map(p=>p.v);
const fps=24, last=767, W=2048, H=1152;
const clamp=(x,a,b)=>Math.min(Math.max(a,x),b);
const label=i=>'F'+String(i).padStart(3,'0');
const time=i=>(i===0 ? 0 : (i+.10)/fps);
const index=t=>clamp(Math.floor(t*fps+.00001),0,last);
let frame=0, running=false, token=0, loop=0, rate=1, broken=false;
let zoom='fit', cx=.5, cy=.5, focus=null;
function active(button,value){
 button.classList.toggle('active',value);
 button.setAttribute('aria-pressed',String(value));
}
function options(name,selected){
 for(const b of group(name))active(b,b.dataset[name]===selected);
}
function show(n){
 frame=n;
 $('frame').textContent=label(n);
 $('clock').textContent='00:'+(n/fps).toFixed(3).padStart(6,'0');
 $('scrub').value=n;
 if(focus)active(focus,false);
 focus=$('key'+n);
 if(focus)active(focus,true);
 $('prev').disabled=n===0;
 $('next').disabled=n===last;
}
function seekBoth(){
 for(const {v} of panes)if(v.readyState>=1)v.currentTime=time(frame);
}
function transport(play){
 running=play;
 $('play').classList.toggle('active',play);
 $('play').querySelector('span').textContent=play?'暂停':frame===last?'重播':'播放';
}
function go(n){
 ++token;
 cancelAnimationFrame(loop);
 for(const {v} of panes){v.pause();v.playbackRate=rate;}
 show(clamp(n,0,last));
 transport(false);
 seekBoth();
}
function stop(){
 go(running?index(lead.currentTime):frame);
}
function tick(){
 if(!running)return;
 if(lead.ended){go(last);return;}
 const t=lead.currentTime, n=index(t);
 if(n!==frame)show(n);
 if(!lead.seeking&&!follow.seeking&&follow.readyState>=2){
  // Only the muted decoder follows the clock. Reserve seeks for actual stalls.
  const drift=t-follow.currentTime, gap=Math.abs(drift);
  if(gap>.085)follow.currentTime=t;
  const adjust=(gap>.023 ? .15 : gap>.006 ? .045 : 0)*Math.sign(drift);
  const target=rate+adjust;
  if(Math.abs(follow.playbackRate-target)>.001)follow.playbackRate=target;
 }
 loop=requestAnimationFrame(tick);
}
function toggle(){
 if(running){stop();return;}
 if($('play').disabled)return;
 if(frame===last)go(0);
 const id=++token;
 transport(true);
 Promise.all(panes.map(({v})=>{v.playbackRate=rate;return v.play();})).then(()=>{
  if(token===id&&running)tick();
 }).catch(()=>{
  if(token!==id)return;
  stop();
  $('fallback').hidden=false;
 });
}
function fit(){
 const scaleFactor=window.devicePixelRatio||1;
 for(const p of panes){
  if(p.block.hidden)continue;
  const w=p.box.clientWidth,h=p.box.clientHeight;
  const k=zoom==='native'?1/scaleFactor:Math.min(w/W,h/H)*(zoom==='fit'?1:Number(zoom));
  const width=W*k,height=H*k;
  const x=width<=w?(w-width)/2:clamp(w/2-cx*width,w-width,0);
  const y=height<=h?(h-height)/2:clamp(h/2-cy*height,h-height,0);
  p.layout={x,y,width,height};
  p.v.style.cssText='left:'+x+'px;top:'+y+'px;width:'+width+'px;height:'+height+'px';
  p.box.classList.toggle('zoom',zoom!=='fit');
 }
}
function magnify(mode,x=cx,y=cy){
 zoom=mode;
 cx=clamp(x,0,1);cy=clamp(y,0,1);
 options('zoom',mode);
 $('hint').textContent=mode==='fit'?'单击画面放大至原始像素，拖动同时查看两侧细节。':
  (mode==='native'?'成片原始像素。':'按全景放大四倍。')+'拖动查看细节，单击还原全景。';
 fit();
}
function display(mode){
 options('pane',mode);
 $('stage').classList.toggle('single',mode!=='pair');
 for(const p of panes)p.block.hidden=mode!=='pair'&&mode!==p.id;
 fit();
}
function bad(p){
 p.notice.hidden=false;
 p.notice.textContent='无法读取这版成片，请检查文件和浏览器支持。';
 stop();
 broken=true;
 $('fallback').hidden=false;
 $('play').disabled=true;
}
for(const p of panes){
 const {v,box}=p;
 v.onloadedmetadata=()=>{
  if(v.videoWidth!==W||v.videoHeight!==H||Math.abs(v.duration-32)>.001){bad(p);return;}
  if(frame>0)v.currentTime=time(frame);
  fit();
 };
 v.onloadeddata=()=>{
  if(broken)return;
  p.notice.hidden=true;
  if(panes.every(other=>other.notice.hidden))$('play').disabled=false;
 };
 v.onerror=()=>bad(p);
 v.src=p.link.href;
 let drag;
 box.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0||!p.layout)return;
  box.setPointerCapture(e.pointerId);
  const r=box.getBoundingClientRect(),l=p.layout;
  drag={x:e.clientX,y:e.clientY,moved:false,cx:(r.width/2-l.x)/l.width,cy:(r.height/2-l.y)/l.height,
        fx:(e.clientX-r.left-l.x)/l.width,fy:(e.clientY-r.top-l.y)/l.height};
 };
 box.onpointermove=e=>{
  if(!drag||!e.isPrimary||zoom==='fit')return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(Math.hypot(dx,dy)>4)drag.moved=true;
  if(drag.moved)magnify(zoom,drag.cx-dx/p.layout.width,drag.cy-dy/p.layout.height);
 };
 box.onpointerup=e=>{
  if(!drag||!e.isPrimary)return;
  if(!drag.moved)magnify(zoom==='fit'?'native':'fit',drag.fx,drag.fy);
  drag=null;
 };
 box.onpointercancel=()=>{drag=null;};
 new ResizeObserver(fit).observe(box);
}
for(const [n,title,x,y] of points){
 const b=document.createElement('button'), t=document.createElement('span');
 b.id='key'+n;
 t.textContent=label(n);
 b.append(title,t);
 b.title=(n/fps).toFixed(3)+' 秒'+(n===101?'，旧版截图位置':n===723?'，新版快速甩尾的拖线':'');
 if(n===101||n===723)b.className='issue';
 b.onclick=()=>{go(n);magnify(zoom,x,y);};
 $('marks').append(b);
}
lead.onended=()=>go(last);
$('scrub').oninput=e=>go(+e.target.value);
$('prev').onclick=()=>go(frame-1);
$('next').onclick=()=>go(frame+1);
$('play').onclick=toggle;
$('sound').onclick=()=>{
 lead.muted=!lead.muted;
 $('sound').classList.toggle('quiet',lead.muted);
 $('sound').querySelector('span').textContent=lead.muted?'开声':'静音';
};
for(const b of group('pane'))b.onclick=()=>display(b.dataset.pane);
for(const b of group('zoom'))b.onclick=()=>magnify(b.dataset.zoom);
for(const b of group('rate'))b.onclick=()=>{
 rate=+b.dataset.rate;
 for(const {v} of panes)v.playbackRate=rate;
 options('rate',b.dataset.rate);
};
$('full').hidden=!document.fullscreenEnabled;
$('full').onclick=async()=>{
 try{
  if(document.fullscreenElement)await document.exitFullscreen();
  else await $('review').requestFullscreen();
 }catch{$('full').hidden=true;}
};
document.onfullscreenchange=()=>{
 $('full').querySelector('span').textContent=document.fullscreenElement?'退出全屏':'全屏';
 fit();
};
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey)return;
 const actions={ArrowLeft:()=>go(frame-1),ArrowRight:()=>go(frame+1),Space:toggle,
  Digit1:()=>display('old'),Digit2:()=>display('fresh'),Digit3:()=>display('pair')};
 const fn=actions[e.code];
 if(fn){e.preventDefault();if(e.code!=='Space'||!e.repeat)fn();}
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&running)stop();});
window.addEventListener('resize',fit);
show(0);options('pane','pair');options('rate','1');magnify('fit');
function jump(){
 const match=location.hash.match(/^#F(\d{1,3})$/i);
 if(!match||+match[1]>last)return;
 const button=$('key'+Number(match[1]));
 if(button)button.click();
 else go(Number(match[1]));
}
window.addEventListener('hashchange',jump);
jump();
</script>
</body>
</html>
'''

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Compare both 32 s masters")
    cli.add_argument("--version", default="v001", help="New master version under exports/")
    cli.add_argument("--replace", action="store_true", help="Replace only the four comparison files")
    args = cli.parse_args()
    if not args.version.startswith("v") or not args.version[1:].isdecimal():
        cli.error("Expected version such as v001")
    main(args.version, args.replace)
