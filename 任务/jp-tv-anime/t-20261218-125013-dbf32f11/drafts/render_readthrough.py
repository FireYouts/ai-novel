"""把已复核的分镜计划做成可离线打开的文字试读页。仅依赖 Python 标准库。"""
from pathlib import Path
import argparse
import json
import re


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return path.read_text(encoding="utf-8-sig")


def load_plan(path):
    plan = json.loads(read(path))
    script = read(ROOT / "inputs/钓一条就走_漫剧剧本.md")
    names = dict(re.findall(r"^##\s+(SHOT-[\w-]+)\s*·\s*(.+)$", read(path.with_name("分镜.md")), re.M))
    table = re.findall(r"^\|\s*(\d\d:\d\d)\s*–\s*(\d\d:\d\d)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", script, re.M)
    cast = re.findall(r"^## 场1-\d+ (.+?)/外 .+? 主要人物：(.+)$", script, re.M)
    if len(table) != 5 or len(cast) != 5:
        raise ValueError("剧本的五场时间表或主要人物有变，请核对试读页。")
    shots, fps, total = plan["shots"], plan["fps"], plan["frames"]
    scenes = []
    at = 0
    for n, ((start, end, place, event), (light, actors)) in enumerate(zip(table, cast), 1):
        first = at
        while at < len(shots):
            shot = shots[at]
            if not shot["source"].startswith(f"EP001-SC{n:03d}"):
                break
            if shot["start"] != (shots[at-1]["end"] if at else 0) or shot["end"] <= shot["start"]:
                raise ValueError(f"{shot['id']} 镜头时码不连续")
            shot.update(scene=n-1, title=names[shot["storyboard_id"]], lines=[])
            at += 1
        if first == at:
            raise ValueError(f"未找到第 {n} 场分镜")
        a, b = shots[first]["start"], shots[at-1]["end"]
        if [a, b] != [(60*int(t[:2])+int(t[3:]))*fps for t in (start, end)]:
            raise ValueError(f"第 {n} 场的分镜时码与原剧本不符")
        scenes.append(dict(place=place, light=light, cast=actors, event=event, first=first, limit=at,
                           start=start, end=end, frame=a))
    if at != len(shots) or shots[-1]["end"] != total:
        raise ValueError("分镜与剧本全长不符")
    by_id = {shot["id"]: shot for shot in shots}
    for line in plan["speech"]:
        by_id[line["shot"]]["lines"].append(line)
    return dict(scenes=scenes, shots=shots, fps=fps, total=total, version=path.parent.name)


PAGE = r'''<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>钓一条就走 · 分镜试读</title>
<style>
:root{--ink:#173f3d;--sub:#506f6a;--lake:#176b64;--orange:#bc4a25;--line:#d7e1d7;--paper:#fffef9;--mint:#d6ece0}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#f6f5ec;font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
main{max-width:1260px;margin:auto;padding:24px clamp(16px,3.5vw,50px)}
h1,h2,h3,p{margin:0}h1,h2,#act{font-family:"Songti SC","STSong","SimSun",serif}
button,select,input{margin:0;font:inherit;color:inherit;cursor:pointer}
button{border:0;background:none;border-radius:10px;text-align:left;padding:0}
:focus-visible{outline:3px solid #e57a41;outline-offset:2px}
button:hover:not(:disabled){background:#e7efe4}
button:disabled{opacity:.4;cursor:default}
header{display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid var(--ink);padding:0 0 16px}
header svg{width:clamp(112px,28vw,318px)}
h1{font-size:clamp(30px,3.6vw,46px);letter-spacing:.04em;line-height:1.25;margin:6px 0}
.small,small,time{font-size:13px;color:var(--sub)}
time,.num{font-family:Consolas,monospace;font-variant-numeric:tabular-nums}
.label{font-size:12px;letter-spacing:.15em;font-weight:700;color:var(--lake)}
#edition{color:var(--orange)}
.grid{display:grid;grid-template-columns:230px minmax(0,1fr);gap:clamp(20px,3vw,40px);margin-top:22px}
nav{padding-top:5px}
#scenes button{display:grid;width:100%;grid-template-columns:35px 1fr;gap:0 8px;align-items:center;border-bottom:1px solid var(--line);padding:15px 10px;margin:4px 0}
#scenes .num{grid-row:span 2;font-size:22px;color:var(--lake);text-align:center}
#scenes strong{font-size:16px}
#scenes button[aria-current=true]{background:var(--ink);color:#fffdf0;box-shadow:0 4px 9px #12433d16}
#scenes button[aria-current=true] small{color:#c2e3d6}
#scenes button[aria-current=true] .num{color:#ffad74}
.hint{border-left:2px solid #dc815b;padding-left:12px;margin-top:26px}
#links{margin-top:21px}
#links p{display:flex;align-items:center;gap:4px;margin:7px 0}
#links strong{font-size:13px;min-width:60px}
#links button{color:var(--lake);font:bold 13px Consolas,monospace;background:#e1eee6;padding:5px 7px;border-radius:6px}
#links button:hover,#links [aria-current=true]{color:white;background:var(--orange)}
.transport,.tools,.top,.meta,.row{display:flex;align-items:center;gap:12px}
.transport{justify-content:space-between;margin-bottom:12px}
.tools{gap:5px}
.tools button,.tools select{display:flex;align-items:center;justify-content:center;width:39px;height:39px;background:var(--paper);border:1px solid var(--line);border-radius:50%}
.tools svg{width:19px;fill:currentColor}
.tools #play{background:var(--lake);color:white;border-color:transparent}
.tools #play:hover{background:var(--ink)}
.tools select{border-radius:8px;width:66px;font-size:13px;padding:0 4px;margin-left:6px}
#clock{font-size:20px;color:var(--ink);font-weight:bold}
#track{display:block;width:100%;accent-color:var(--orange);height:19px}
#timeline{display:flex;gap:8px;overflow-x:auto;padding:8px 2px 10px;scrollbar-color:#bfd3c8 transparent;scrollbar-width:thin}
#timeline button{border:1px solid var(--line);flex:0 0 142px;padding:8px 10px;background:var(--paper)}
#timeline button:hover{background:var(--mint)}
#timeline button[aria-current=true]{background:#fff0df;border-color:#dd885c;box-shadow:inset 0 3px #e5834a}
#timeline b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:14px}
#timeline .num{font-size:12px;color:var(--sub);display:flex;justify-content:space-between}
article{margin-top:10px;background:var(--paper);border-radius:16px;box-shadow:0 6px 18px #1c524109;border:1px solid var(--line);padding:clamp(17px,2.4vw,32px)}
.top,.meta{flex-wrap:wrap;gap:6px 12px}
.top{justify-content:space-between}
#code{font:bold 15px Consolas,monospace;background:var(--mint);color:var(--ink);padding:5px 9px;border-radius:6px}
#duration{color:var(--orange);font-weight:bold}
h2{font-size:clamp(24px,2.1vw,32px);line-height:1.4;margin:12px 0 5px}
#act{font-weight:600;line-height:1.8;font-size:clamp(17px,1.55vw,21px);margin:13px 0}
#lines p,#overlay{background:#ebf5ee;padding:10px 14px;border-radius:7px;margin-bottom:8px}
#lines strong,#overlay b{font-size:13px;margin-right:14px;color:var(--lake)}
#lines p{font-size:18px}
#overlay{background:#fff1de}
#overlay b{color:var(--orange)}
#notes{margin-top:17px;border-top:1px solid var(--line);padding-top:9px}
.row{align-items:baseline;margin:7px 0}
.row b{flex:none;min-width:60px;color:var(--lake);font-size:13px}
details{border-top:1px solid var(--line);margin-top:14px;padding-top:11px}
summary{cursor:pointer;font-weight:600;color:var(--lake);font-size:14px}
details>p{margin:10px 0;white-space:pre-wrap}
footer{margin-top:20px;font-size:12px;color:var(--sub);text-align:right}
@media(max-width:870px){
.grid{display:block;margin-top:9px}nav{padding:0}#links,.hint,nav>.label{display:none}
#scenes{display:flex;overflow-x:auto;gap:5px;margin-bottom:10px;scrollbar-width:thin}
#scenes button{width:auto;flex:none;grid-template-columns:auto auto;gap:0 5px;padding:7px 9px}
#scenes .num{font-size:15px}#scenes strong{font-size:14px}#scenes small{font-size:11px}
main{padding-top:12px}header{padding-bottom:9px}
}
@media(max-width:530px){
main{padding-inline:11px}header svg{width:100px}.small{font-size:12px}
.tools button{width:34px;height:34px}.tools select{margin:0;width:59px;height:34px}
#clock{font-size:15px}.transport{gap:4px;margin-bottom:3px}
#timeline button{flex-basis:119px;padding:6px 8px}.top{gap:3px}.meta{gap:5px}
#timeline b{font-size:13px}article{margin-top:5px;padding:14px}.row{gap:5px}
}
</style>
<main>
<header>
<div><div class="label">EP 01　 /　 文字分镜试读　 <span id="edition"></span></div>
<h1>钓一条就走</h1><div class="small" id="stats"></div></div>
<svg viewBox="0 0 308 98" aria-hidden="true">
<circle fill="#ffc88b" cx="217" cy="49" r="29"/>
<path d="M4 70Q48 39 83 59T155 60T239 62T304 62V78H4" fill="#b9dbcd"/>
<path d="M1 74H303M32 80H87M205 81H269M123 88H191M84 94H141" stroke="#44857d" fill="none" stroke-width="1.7" stroke-linecap="round"/>
<g fill="none" stroke="#184c47" stroke-width="2" stroke-linecap="round"><path d="M47 39q7 -4 13 1q2 -8 10 -8M86 22q4 -1 9 2q2 -5 8 -5M147 1l-8 39"/><ellipse cx="132" cy="74" rx="34" ry="5" fill="#f6f5ec"/></g>
<g transform="rotate(12 133 67)" stroke="#184c47" stroke-width="2.4"><path d="M133 28V75"/><path fill="#fefbf1" d="M133 38q-15 3 -8 28l4 8h8l4 -8q7 -25 -8 -28Z"/><path fill="#ea7140" d="M133 38q-11 2 -10 17h20q1 -15 -10 -17Z"/></g>
</svg>
</header>
<div class="grid">
<nav aria-label="选择场次"><p class="label">场次　/　全片</p><div id="scenes"></div>
<p class="small hint" id="beat"></p><div id="links"><div class="label">前后呼应　/　点镜号对照</div></div><p class="small hint">空格播放或暂停<br>← → 切换镜头<br>时码末两位为帧数</p></nav>
<section>
<div class="transport">
<div class="tools">
<button id="prev" aria-label="上一镜" title="上一镜（←）"><svg viewBox="0 0 24 24"><path d="M4 4h3v16H4zM20 4v16L8 12z"/></svg></button>
<button id="play" aria-label="播放" title="播放（空格）"><svg viewBox="0 0 24 24"><path id="icon" d="M6 3v18l15-9z"/></svg></button>
<button id="next" aria-label="下一镜" title="下一镜（→）"><svg viewBox="0 0 24 24"><path d="M17 4h3v16h-3zM4 4v16l12-8z"/></svg></button>
<select id="rate" aria-label="播放速度"><option value=".25">¼ ×</option><option value=".5">½ ×</option><option value="1" selected>1 ×</option></select></div>
<div><time id="clock"></time> <time id="length"></time></div></div>
<input type="range" id="track" min="0" value="0" aria-label="全片进度">
<div id="timeline" aria-label="本场镜头"></div>
<article>
<div class="top"><div class="meta"><span id="code"></span><span id="place" class="small"></span></div><time id="duration"></time></div>
<h2 id="title"></h2><time id="range"></time>
<p id="act"></p>
<div id="lines"></div>
<div id="overlay"><b>画面字</b><span id="subtitle"></span></div>
<div id="notes"></div>
<details><summary>起止姿势、素材与出处</summary><div id="poses"></div></details>
<details><summary>首帧提示词</summary><p id="first"></p></details>
<details id="tail"><summary>尾帧提示词</summary><p id="last"></p></details>
</article>
<footer>按分镜时长切换文字　 ·　 无音轨　 ·　 对白随起音镜显示</footer>
</section>
</div>
</main>
<script type="application/json" id="content">__DATA__</script>
<script>
'use strict';
const $=id=>document.getElementById(id);
const {scenes,shots,fps,total,version}=JSON.parse($('content').textContent);
const pad=n=>String(n).padStart(2,'0');
const tc=f=>[Math.floor(f/fps/60),Math.floor(f/fps)%60,f%fps].map(pad).join(':');
function put(id,value){$(id).textContent=value}
function node(parent,tag,value='',cls=''){
  const item=document.createElement(tag);
  item.textContent=value;
  item.className=cls;
  parent.append(item);
  return item;
}
function rows(id,pairs){
  $(id).replaceChildren();
  for(const [title,text] of pairs){
    const row=node($(id),'div','','row');
    node(row,'b',title);node(row,'span',text);
  }
}
function select(id,index){
  const rail=$(id), btn=rail.children[index];
  for(const el of rail.children) el.setAttribute('aria-current',String(el===btn));
  const box=rail.getBoundingClientRect(), target=btn.getBoundingClientRect();
  if(target.right>box.right || target.left<box.left)
    rail.scrollLeft+=target.left-box.left-(box.width-target.width)/2;
}
put('edition',version);
put('stats',scenes[0].cast+'　 /　'+shots.length+' 镜　·　'+scenes.at(-1).end+'　·　'+fps+' fps');
$('track').max=total;
put('length','/ '+scenes.at(-1).end);
scenes.forEach((sc,i)=>{
  const btn=node($('scenes'),'button');
  node(btn,'span',pad(i+1),'num');node(btn,'strong',sc.place);
  node(btn,'small',sc.start+' – '+sc.end+' · '+(sc.limit-sc.first)+' 镜');
  btn.title=sc.event;
  btn.onclick=()=>seek(sc.frame);
});
function rail(sc){
  $('timeline').replaceChildren();
  shots.slice(sc.first,sc.limit).forEach(s=>{
    const btn=node($('timeline'),'button');
    const info=node(btn,'span','','num');
    node(info,'span',s.id);node(info,'span',((s.end-s.start)/fps).toFixed(2)+'s');
    node(btn,'b',s.title);
    btn.title=tc(s.start)+' · '+s.title;
    btn.onclick=()=>seek(s.start);
  });
}
const links=[['撕价签',2,81,82],['抽椅与锚',12,44,74],['哎呀',16,46,75],['红绳',23,53,55],['换肩',27,69,70],['约定',10,79]];
for(const [title,...ids] of links){
  const row=node($('links'),'p');
  node(row,'strong',title);
  for(const n of ids){
    const s=shots[n-1];
    if(!s) continue;
    const b=node(row,'button',s.id);
    b.title=s.title+' · '+tc(s.start);
    b.onclick=()=>{playing(false);seek(s.start)};
  }
}
let shotIndex=-1, sceneIndex=-1, frame=0, startTime=null, base=0, speed=1;
function draw(f){
  frame=Math.max(0,Math.min(f,total));
  $('track').value=frame;
  $('track').setAttribute('aria-valuetext',tc(frame));
  put('clock',tc(frame));
  if(shotIndex>=0 && shots[shotIndex].start<=frame && frame<shots[shotIndex].end) return;
  shotIndex=frame===total ? shots.length-1 : shots.findIndex(s=>s.end>frame);
  const s=shots[shotIndex],sc=scenes[s.scene];
  if(sceneIndex!==s.scene){
    sceneIndex=s.scene;
    rail(sc); select('scenes',sceneIndex);
    put('beat',sc.event);
  }
  select('timeline',shotIndex-sc.first);
  for(const b of $('links').querySelectorAll('button')) b.setAttribute('aria-current',String(b.textContent===s.id));
  $('prev').disabled=!shotIndex;
  $('next').disabled=shotIndex===shots.length-1;
  put('code',s.id);put('place',pad(sceneIndex+1)+'　'+sc.place+' · '+sc.light);
  put('duration',((s.end-s.start)/fps).toFixed(2)+' 秒 · '+(s.end-s.start)+' 帧');
  put('title',s.title);put('range',tc(s.start)+'  –  '+tc(s.end));
  put('act',s.action);
  $('lines').replaceChildren();
  for(const cue of s.lines){
    const p=node($('lines'),'p');
    node(p,'strong',cue.speaker+(cue.tag?' · '+cue.tag:''));
    node(p,'span',cue.text);
  }
  const caption=s.overlay||(s.id==='S05'?shots[shotIndex-1].overlay:'');
  $('overlay').hidden=!caption;
  put('subtitle',caption);
  rows('notes',[['景别机位',s.layout],['运镜',s.camera],['声音',s.sound],['镜头目的',s.purpose]]);
  rows('poses',[['起点',s.entry],['终点',s.exit],['素材',s.assets.join('、')],['参考图',s.references],['来源',s.source]]);
  put('first',s.first_prompt);
  $('tail').hidden=!s.last_prompt;put('last',s.last_prompt||'');
}
function seek(f){
  draw(f); base=frame;
  if(startTime!==null) startTime=performance.now();
}
function skip(delta){
  const target=shots[shotIndex+delta];
  if(target) seek(target.start);
}
function playing(on){
  startTime=on ? performance.now() : null;
  base=frame;
  $('icon').setAttribute('d',on?'M5 4h5v16H5zM14 4h5v16h-5z':'M6 3v18l15-9z');
  $('play').setAttribute('aria-label',on?'暂停':'播放');
  $('play').title=(on?'暂停':'播放')+'（空格）';
}
function tick(){
  if(startTime===null) return;
  draw(base+Math.floor((performance.now()-startTime)*fps*speed/1000));
  if(frame===total) playing(false);
}
$('play').onclick=()=>{
  if(frame===total) seek(0);
  playing(startTime===null);
};
$('prev').onclick=()=>skip(-1);
$('next').onclick=()=>skip(1);
$('track').oninput=e=>seek(Number(e.target.value));
$('rate').onchange=e=>{tick();speed=Number(e.target.value);seek(frame)};
document.addEventListener('keydown',e=>{
  if(e.ctrlKey || e.altKey || e.metaKey || e.target.matches('select,summary'))return;
  if(e.code==='Space' && !e.target.matches('button:focus-visible')){
    e.preventDefault(); if(!e.repeat) $('play').click();
  }
  if(e.key.startsWith('Arrow') && !e.target.matches('input') && ['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault(); skip(e.key==='ArrowLeft'?-1:1);
  }
});
function jumpToHash(){
  const wanted=shots.find(s=>s.id===location.hash.slice(1).toUpperCase());
  playing(false);
  seek(wanted ? wanted.start : 0);
}
window.addEventListener('hashchange',jumpToHash);
jumpToHash();
setInterval(tick,1000/fps/2);
</script>
</html>'''


def render(data):
    # The embedded JSON must not terminate its script element, even inside a quoted line.
    safe = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return PAGE.replace("__DATA__", safe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="本次导出的 revisions/plan/vNNN/plan.json")
    path = parser.parse_args().plan
    if not path.is_absolute() and not path.is_file():
        path = ROOT / path
    result = ROOT / "results/分镜试读.html"
    page = render(load_plan(path))
    result.parent.mkdir(exist_ok=True)
    result.write_text(page, encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
