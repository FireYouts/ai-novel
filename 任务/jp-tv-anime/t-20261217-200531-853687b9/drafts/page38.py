"""重建离线精看页，无需已生成的对照视频。帧号为两部 24 fps 成片的共同时间轴。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "exports/index.html"
MARKS = (
    (0, "回到开场"), (114, "眨眼轮廓"), (154, "坐姿比例"), (186, "手臂落点"),
    (350, "侧面参照"), (454, "回身起势"), (459, "肩胯转向"), (467, "面部过渡"),
    (480, "头身比例"), (484, "飞吻接镜"), (569, "低头闭眼"), (606, "仰角参照"),
)
PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<title>坐好，薇斯纳！ · 前两幕同屏精看</title>
<style>
:root{--bg:#0b171e;--panel:#12262f;--line:#30444c;--ink:#fff9ec;--muted:#b2c7cb;--mint:#88e2d2;--gold:#ffcf93}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Microsoft YaHei",system-ui,sans-serif}
main{width:min(94%,1540px);margin:auto;padding:clamp(17px,3vh,36px) 0}
header,.row,.actions,.controls,nav,.speed,.keys{display:flex;align-items:center;gap:12px}
header,.row{justify-content:space-between;flex-wrap:wrap}
h1,h2,p{margin:0}
h1{font-size:clamp(22px,2.1vw,34px);line-height:1.3;letter-spacing:.025em}
h1 span{font-size:16px;letter-spacing:.06em;color:var(--muted);font-weight:400;margin-left:10px;white-space:nowrap}
a,button{font:inherit;cursor:pointer;color:inherit;border:1px solid transparent;border-radius:9px;background:none;text-decoration:none}
a:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid var(--gold);outline-offset:3px}
nav a{display:flex;align-items:center;gap:9px;background:var(--panel);padding:8px 14px;border-color:var(--line);font-size:14px}
a b{color:var(--gold)}
a:last-child b{color:var(--mint)}
a:hover,button:hover{background:#203842;border-color:#52727b}
svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.85;stroke-linecap:round;stroke-linejoin:round}
nav svg{width:15px;height:15px}
.player{margin-top:18px;background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.stage{position:relative;background:#071217}
video{display:block;width:100%;aspect-ratio:2592/896;object-fit:contain;cursor:pointer}
#notice{position:absolute;inset:0;place-content:center;text-align:center;color:var(--muted);padding:12px;pointer-events:none}
#notice:not([hidden]){display:grid}
.player:fullscreen{display:flex;flex-direction:column;justify-content:center;background:#050b10;border:0;border-radius:0}
.player:fullscreen video{max-height:calc(100vh - 108px)}
.player:fullscreen .controls{background:var(--panel)}
.controls{padding:11px 18px;gap:18px}
.controls button{display:grid;place-items:center;height:38px;min-width:38px;padding:0 8px}
.actions,.speed{gap:3px}
#play{background:var(--mint);color:#0b2325;border-radius:50%}
#play svg{width:17px;height:17px;fill:currentColor}
#play:hover{background:#bcf9ed}
.readout{white-space:nowrap;color:var(--muted);font:16px Consolas,monospace}
.readout b{color:var(--mint);font-size:20px;margin-right:10px}
#seek{width:100%;flex:1 1 140px;min-width:48px;cursor:pointer;margin:0;accent-color:var(--mint)}
.speed{background:#0c1b22;border-radius:8px;padding:3px}
.speed button{font:600 14px system-ui,sans-serif;height:30px;min-width:49px;border-radius:6px}
.speed button[aria-pressed=true]{background:#29494d;color:var(--mint)}
.row{margin:20px 0 12px}
h2{font-size:18px;letter-spacing:.04em}
.keys,footer{font-size:13px;color:var(--muted)}
.keys{gap:8px}
kbd{font:13px "Microsoft YaHei",sans-serif;color:var(--ink);border:1px solid #415761;padding:1px 7px;border-radius:5px}
#marks{display:grid;grid-template-columns:repeat(6,1fr);gap:9px}
#marks button{display:flex;align-items:center;gap:clamp(8px,1.1vw,20px);padding:12px clamp(10px,1.25vw,21px);background:var(--panel);border-color:var(--line);font-size:15px;white-space:nowrap}
#marks button:hover,#marks button[aria-current=true]{background:#1d383e;border-color:var(--mint)}
#marks b{font:600 17px Consolas,monospace;color:var(--mint)}
#marks .ref b{color:var(--gold)}
footer{margin-top:15px}
@media(max-width:1060px){#marks{grid-template-columns:repeat(4,1fr)}.controls{gap:9px;padding:8px}.row{margin-top:15px}}
@media(max-width:790px){#marks{grid-template-columns:repeat(3,1fr)}.controls{flex-wrap:wrap;justify-content:space-between;gap:3px}#seek{order:-1;flex-basis:100%;margin:4px 0 8px}.keys{display:none}nav{gap:8px}.controls button{padding:0 4px;min-width:32px}.readout{font-size:14px}.readout b{font-size:17px;margin-right:5px}header{gap:12px}h1 span{font-size:13px;margin-left:5px}}
@media(max-width:540px){#marks{grid-template-columns:repeat(2,1fr);gap:7px}#marks button{gap:12px;font-size:14px;padding:10px}nav a{padding:7px 10px;font-size:13px}.readout{display:flex;flex-direction:column;font-size:12px}.speed button{min-width:35px;font-size:12px}.controls{gap:0}.player{margin-top:12px}}
@media(max-width:373px){.controls{padding:6px 2px}.controls button{min-width:28px;padding:0 2px}.speed button{min-width:30px}h1 span{display:block;margin:5px 0 0}#marks button{font-size:13px;gap:7px}}
</style>
</head>
<body>
<main>
<header>
<h1>坐好，薇斯纳！<span>前两幕 · 同屏精看</span></h1>
<nav aria-label="打开完整高清片">
<a href="../../t-20261217-182355-2b80df5b/exports/v001/film.mp4" target="_blank" rel="noopener"><b>V3.7</b>原版高清<svg viewBox="0 0 24 24"><path d="M5 19 19 5M6 5h13v13"/></svg></a>
<a href="v001/film.mp4" target="_blank" rel="noopener"><b>V3.8</b>新版高清<svg viewBox="0 0 24 24"><path d="M5 19 19 5M6 5h13v13"/></svg></a>
</nav>
</header>
<section class="player" aria-label="同步播放器">
<div class="stage">
<video id="movie" controls playsinline preload="auto" src="compare.mp4" aria-label="左侧 V3.7，右侧 V3.8，共用一条原声音轨"></video>
<p id="notice" role="status">正在读取同屏视频…</p>
</div>
<div class="controls">
<div class="actions">
<button id="prev" title="上一帧" aria-label="上一帧"><svg viewBox="0 0 24 24"><path d="M5 5v14M19 5 9 12l10 7Z"/></svg></button>
<button id="play" title="播放" aria-label="播放"><svg viewBox="0 0 24 24"><path id="playIcon" d="M6 4 19 12 6 20Z"/></svg></button>
<button id="next" title="下一帧" aria-label="下一帧"><svg viewBox="0 0 24 24"><path d="M19 5v14M5 5l10 7-10 7Z"/></svg></button>
</div>
<div class="readout"><b id="frame">F000</b><span id="tc">00:00:00</span></div>
<input type="range" id="seek" min="0" max="767" step="1" value="0" aria-label="整片素材帧号">
<div class="speed" aria-label="播放速度">
<button data-rate="0.5" aria-pressed="false">0.5×</button>
<button data-rate="1" aria-pressed="true">1×</button>
</div>
<div class="actions">
<button id="mute" title="静音" aria-label="静音"><svg viewBox="0 0 24 24"><path d="M3 9h4l5-5v16l-5-5H3Z"/><path id="wave" d="M16 9q3 3 0 6m3-9q6 6 0 12"/></svg></button>
<button id="full" title="全屏" aria-label="全屏"><svg viewBox="0 0 24 24"><path d="M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6"/></svg></button>
</div>
</div>
</section>
<div class="row"><h2>精看时刻</h2><div class="keys">点选停帧　<kbd>←</kbd><kbd>→</kbd> 逐帧　<kbd>空格</kbd> 播放或暂停</div></div>
<div id="marks">__MARKS__</div>
<footer>左侧为 V3.7，右侧为 V3.8。两版共用整片素材帧号，从 F000 到 F767，按零基计数。时码按分、秒、帧显示，每秒 24 帧。F350 和 F606 为原镜参照。</footer>
</main>
<script>
"use strict";
const $ = id => document.getElementById(id);
const v = $("movie"), player = document.querySelector(".player"), notice = $("notice");
const marks = [...document.querySelectorAll("[data-at]")], rates = [...document.querySelectorAll("[data-rate]")];
const fps = 24, last = 767;
let current = 0, target = null;
v.controls = false;
const clip = n => Math.max(0, Math.min(last,n));
const pad = n => String(n).padStart(2,"0");
function show(n) {
  current = clip(n);
  const frame = "F" + String(current).padStart(3,"0");
  const tc = [Math.floor(current / (60*fps)), Math.floor(current/fps)%60, current%fps].map(pad).join(":");
  $("frame").textContent = frame;
  $("tc").textContent = tc;
  $("seek").value = current;
  $("seek").setAttribute("aria-valuetext",frame+" · "+tc);
  for (const m of marks) m.setAttribute("aria-current",String(Number(m.dataset.at) === current));
}
function warn(msg) {notice.hidden=false;notice.textContent=msg;}
function jump(n) {
  v.pause();
  target = clip(n);
  show(target);
  // 停在帧区间内，避开相邻采样点的浮点舍入。
  if (v.readyState >= 1) v.currentTime = (target + 0.25) / fps;
}
function label(name, title) {$(name).title=title;$(name).setAttribute("aria-label",title);}
function playback() {
  label("play",v.paused?"播放":"暂停");
  $("playIcon").setAttribute("d",v.paused?"M6 4 19 12 6 20Z":"M6 4h4v16H6ZM14 4h4v16h-4Z");
}
async function toggle() {
  if (!v.paused) return v.pause();
  if (v.ended) jump(0);
  try { await v.play(); } catch (e) {
    if (e.name!=="AbortError") warn("暂时无法播放同屏视频，请检查同目录中的 compare.mp4。");
  }
}
function ready() {
  notice.hidden=true;
  if (target !== null) jump(target);
}
function unavailable(){warn("同屏视频尚未就绪，或浏览器无法读取同目录中的 compare.mp4。");}
v.addEventListener("error",unavailable);
v.addEventListener("loadedmetadata",ready);
v.addEventListener("play",()=>{notice.hidden=true;playback();});
v.addEventListener("pause",playback);
v.addEventListener("ended",()=>{show(last);playback();});
v.addEventListener("seeked",()=>{
  if (v.seeking) return;
  const n=clip(Math.floor(v.currentTime*fps+0.0001));
  target=null;
  show(n);
});
if ("requestVideoFrameCallback" in v) {
  const tick = (_,meta) => {
    if (target === null && !v.paused && !v.seeking) show(Math.round(meta.mediaTime*fps));
    v.requestVideoFrameCallback(tick);
  };
  v.requestVideoFrameCallback(tick);
} else {
  const tick = () => {
    if (!v.paused && !v.seeking && target === null) show(Math.floor(v.currentTime*fps+0.0001));
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
v.onclick = $("play").onclick = toggle;
$("prev").onclick=()=>jump(current-1);
$("next").onclick=()=>jump(current+1);
$("seek").oninput=e=>jump(Number(e.target.value));
for (const m of marks) m.onclick=()=>jump(Number(m.dataset.at));
for (const r of rates) r.onclick=()=>{
  v.playbackRate=Number(r.dataset.rate);
  for (const a of rates) a.setAttribute("aria-pressed",String(a===r));
};
$("mute").onclick=()=>{
  v.muted=!v.muted;
  label("mute",v.muted?"取消静音":"静音");
  $("wave").setAttribute("d",v.muted?"M16 9l6 6m-6 0l6-6":"M16 9q3 3 0 6m3-9q6 6 0 12");
};
$("full").onclick=async()=>{
  if (document.fullscreenElement) await document.exitFullscreen();
  else if (player.requestFullscreen) await player.requestFullscreen();
  else if (v.webkitEnterFullscreen) v.webkitEnterFullscreen();
};
document.addEventListener("fullscreenchange",()=>label("full",document.fullscreenElement?"退出全屏":"全屏"));
document.addEventListener("keydown",e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.isComposing) return;
  if(e.code==="Space"){e.preventDefault();if(!e.repeat)toggle();}
  else if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();jump(current+(e.key==="ArrowLeft"?-1:1));}
});
show(0);
if (v.error) unavailable();
else if (v.readyState>=1) ready();
</script>
</body>
</html>
"""


def render():
    buttons = []
    for n, title in MARKS:
        tag = ' class="ref"' if n in (350, 606) else ""
        buttons.append(f'<button data-at="{n}"{tag}><b>F{n:03d}</b>{title}</button>')
    return PAGE.replace("__MARKS__", "\n".join(buttons))


if __name__ == "__main__":
    OUTPUT.write_text(render(), encoding="utf-8", newline="\n")
    print(OUTPUT)
