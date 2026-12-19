"""《钓一条就走》单文件离线审片索引。只读取工作板和正式拍次，不选片或更改审片结论。"""
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def digest(file):
    with file.open("rb") as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def signature(record):
    # 对应 tools/tv_anime.py 的选片签名。
    return sha256(json.dumps(record, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def preview(folder, sid, media, use):
    directory = folder.parent / "preview" / folder.name
    file = directory / f"{sid}.mp4"
    info = directory / "preview.json"
    if not file.is_file() or not info.is_file():
        return False
    try:
        record = read(info)
        hashes = record["sha256"]
        if isinstance(hashes, dict):  # S50 的试拍清单按相对路径存放哈希。
            raw_hash = hashes[f"results/{sid}/{folder.name}/take.mp4"]
            file_hash = hashes[f"results/{sid}/preview/{folder.name}/{sid}.mp4"]
        else:
            raw_hash, file_hash = record["raw_sha256"], hashes
        return (record["id"] == sid and record["version"] == folder.name and record["use"] == use
                and record["fps"] == media["fps"] and record["frames"] == use[1] - use[0]
                and raw_hash == media["sha256"] and file_hash == digest(file))
    except (OSError, KeyError, TypeError, ValueError):
        return False


def version(folder, shot, fps, selected):
    sid = shot["id"]
    media = read(folder / "media.json")
    record = read(folder / "input.json")
    review = read(folder / "review.json")
    use = review.get("use") or record["shot"]["use"]
    a, b = use
    if not (record["shot"]["id"] == sid and media["fps"] == fps and
            media["frames"] == record["shot"]["frames"] and 0 <= a < b <= media["frames"] and
            media["sha256"] == digest(folder / "take.mp4") == review["sha256"]):
        raise ValueError("拍次、审片记录或选段不匹配")
    reviewed = review.get("watched") is True and review.get("listened") is True
    state = "返修" if reviewed and review["verdict"] == "repair" else "待审"
    if reviewed and review["verdict"] == "pass":
        record["shot"]["use"] = use
        if (record["shot"] == shot and selected.get("id") == sid and
                selected.get("version") == folder.name and selected.get("use") == use and
                selected.get("sha256") == media["sha256"] and
                selected.get("input_hash") == signature(record) and
                selected.get("review_hash") == signature(review)):
            state = "已选"
    return dict(name=folder.name, use=use, state=state, wide=preview(folder, sid, media, use),
                evidence=review.get("evidence", []), repair=review.get("repair", ""),
                checks=review.get("checks", {}), passed=reviewed and review["verdict"] == "pass")


def collect(root=ROOT):
    root = Path(root).resolve()
    board = read(root / "drafts/board.json")
    labels = {}
    book = (root / board["storyboard"]).with_name("分镜.md")
    if book.is_file():
        labels = dict(re.findall(r"^##\s+(SHOT-[\w-]+)\s*·\s*(.+)$", book.read_text("utf-8-sig"), re.M))
    rows = []
    for shot in board["shots"]:
        sid = shot["id"]
        out = root / "results" / sid
        selection = out / "selected.json"
        chosen = read(selection) if selection.exists() else {}
        takes, notes = [], []
        for folder in sorted(out.glob("v[0-9]*"), reverse=True):
            if not re.fullmatch(r"v\d{3,}", folder.name) or not folder.is_dir():
                continue
            if (folder / "failure.json").exists():
                notes.append(f"{folder.name} 拍摄失败")
            elif not (folder / "review.json").exists():
                notes.append(f"{folder.name} 尚无完整拍次")
            else:
                try:
                    takes.append(version(folder, shot, board["fps"], chosen))
                except (KeyError, OSError, ValueError, TypeError) as exc:
                    notes.append(f"{folder.name} 无法核对，{exc}")
        preferred = next((x for x in takes if x["state"] == "已选"), None)
        if chosen and preferred is None:
            notes.append("选片依据有变，需复核")
        if takes:
            preferred = preferred or takes[0]
        first = (root / shot["first"]).resolve().relative_to(root)
        item = {k: shot.get(k, "") for k in ("id", "action", "camera", "sound_note", "edit_span", "use")}
        lines = [f'{x["speaker"]}　{x["text"]}' for x in board.get("dub", []) if x["shot"] == sid]
        rows.append(dict(**item, takes=takes, note=" · ".join(notes), lines=lines,
                         key="../" + quote(first.as_posix()), title=labels.get(shot["storyboard_id"], sid),
                         state=preferred["state"] if preferred else "未拍",
                         preferred=preferred["name"] if preferred else ""))
    return dict(shots=rows, fps=board["fps"], total=board["edit_frames"])


PAGE = r'''<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src file: 'self'; img-src file: 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>钓一条就走 · 逐镜审阅</title>
<style>
:root{color-scheme:dark;--ink:#f2f5ef;--muted:#a3b8be;--base:#0b171e;--panel:#12242d;--line:#2c424c;--blue:#8ec4ff;--mint:#8ee3cf;--sand:#f4cb92;--red:#fe9a8a}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--base);font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header,main,footer{max-width:1700px;margin:auto;padding:0 clamp(14px,3vw,55px)}
h1,h2,p,dl,dd{margin:0}h1,h2{font-size:clamp(19px,1.7vw,25px);letter-spacing:.05em}
small,footer,.muted,dt{color:var(--muted);font-size:13px}.row{display:flex;align-items:center;flex-wrap:wrap;gap:10px}.between{justify-content:space-between}
header{padding-block:18px 20px;gap:16px}.brand{gap:15px}.brand svg{width:53px;height:53px;color:var(--mint)}
.brand small{letter-spacing:.19em;color:var(--mint);font-weight:600}#totals{display:grid;grid-template-columns:1fr 1fr;gap:6px 20px;font-size:14px}
#totals b{font-size:18px;color:var(--mint);margin:0 3px}#meter{grid-column:1/-1;height:3px;background:var(--line);display:flex}
#meter i{flex:1;margin-right:1px;background:var(--tone)}
[data-state="已选"]{--tone:var(--mint)}[data-state="待审"]{--tone:var(--sand)}[data-state="返修"]{--tone:var(--red)}[data-state="未拍"]{--tone:#69818c}
main{display:grid;grid-template-columns:minmax(0,1fr) clamp(290px,24vw,370px);gap:22px;align-items:start}
article{min-width:0}a{color:var(--mint);text-underline-offset:4px}button,select,input{font:inherit;color:inherit;accent-color:var(--mint);margin:0}
button,select,input[type=text]{border:1px solid var(--line);font-size:14px;border-radius:7px;background:var(--panel);padding:6px 11px}
input[type=text]{min-width:0;flex:1;padding:6px 9px}button,select,input[type=range]{cursor:pointer}button[disabled],select[disabled],input[disabled]{opacity:.45;cursor:default}
button:not(:disabled):hover,select:not(:disabled):hover{border-color:var(--mint);color:var(--mint)}
button[aria-pressed=true],button.primary{background:var(--mint);border-color:var(--mint);color:#10232a;font-weight:650}
button.primary:not(:disabled):hover,button[aria-pressed=true]:not(:disabled):hover{background:#b7f3e4;color:#10232a}
:focus-visible{outline:2px solid var(--sand);outline-offset:3px}
#bar{min-height:51px;padding-bottom:12px}.mono,output{font:600 14px/1.4 Consolas,monospace}#id{font-size:21px;color:var(--mint)}
#state{font-size:13px;color:var(--tone);font-weight:600}#state::before,.shot::before{content:'';display:inline-block;background:var(--tone);border-radius:50%;width:7px;height:7px;flex:none}#state::before{margin-right:6px}
#player,aside{background:var(--panel);border:1px solid var(--line);border-radius:13px;overflow:hidden}
#player:fullscreen{display:flex;flex-direction:column;justify-content:center;background:#05090d;border:0}
#image{position:relative;width:100%;display:grid;place-items:center;overflow:hidden;aspect-ratio:7/4;max-height:62vh;background:#04090d}
#player:fullscreen #image{aspect-ratio:auto;max-height:none;flex:1}
video,#still{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
#msg{position:absolute;bottom:12px;left:15px;color:var(--sand);background:#071117eb;padding:5px 10px;font-size:14px;border-radius:6px}
#msg:empty,#note:empty,#lines:empty,#reason:empty,[hidden]{display:none!important}
#transport{padding:11px 14px 13px;display:grid;gap:11px}#transport .row{gap:7px}#range{min-width:64px;flex:1}#frame{width:10ch;color:var(--mint)}
#speed,#mode,#transport button{padding:5px 9px}#clock{color:var(--muted)}#source{padding:0 5px}
#controls{display:flex;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:3px;gap:2px}
#controls button{border:0;padding:3px 10px;border-radius:5px}#notes{padding:16px 2px}
#lines{color:var(--sand);white-space:pre-line;margin-top:12px;font-weight:600}
#action{font-size:16px;margin:10px 0}#note,#reason{color:var(--red);margin:8px 0}
summary{cursor:pointer;padding:10px 0;font-weight:600}details{border-top:1px solid var(--line);margin-top:15px}
dl{display:grid;grid-template-columns:auto 1fr;gap:7px 17px;font-size:14px;color:#d8e6ea}
#evidence{display:grid;gap:7px;margin-top:12px}#evidence button{text-align:left;display:grid;grid-template-columns:46px 1fr;align-items:center;gap:10px}
#evidence small{display:block}#evidence b{color:var(--mint);font-family:Consolas,monospace}
aside{position:sticky;top:15px;display:flex;flex-direction:column;max-height:calc(100vh - 117px)}
#nav{padding:14px;display:grid;gap:12px;border-bottom:1px solid var(--line)}
#filters{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}#filters button{padding:4px 0;font-size:13px}
#list{overflow:auto;scrollbar-color:#3e5966 transparent;padding-block:6px}
.shot{width:100%;border:0;border-radius:0;display:flex;align-items:center;gap:12px;text-align:left;padding:9px 14px}
.shot .mono{color:var(--muted)}.shot span:nth-child(2){overflow:hidden;white-space:nowrap;text-overflow:ellipsis;flex:1}
.shot small{font-size:12px;color:var(--tone)}.shot[aria-current=true]{background:#223e48;box-shadow:inset 3px 0 var(--mint)}
.shot[aria-current=true] .mono{color:var(--mint)}.shot:hover{background:#193440}#empty{text-align:center;padding:24px;font-size:14px}
footer{padding-block:15px 28px}
@media(max-width:1080px){main{gap:14px;grid-template-columns:minmax(0,1fr) 260px}.shot{gap:8px;padding:8px 10px}}
@media(max-width:850px){main{grid-template-columns:1fr}aside{position:static;max-height:490px}header{padding-block:12px}#totals{gap:4px 12px}#image{max-height:60vh}#filters{grid-template-columns:repeat(6,1fr)}}
@media(max-width:600px){#filters{grid-template-columns:repeat(3,1fr)}#totals{width:100%}#totals>span+span{text-align:right}#transport{padding:9px}#transport button,#speed,#mode{padding:4px 7px}.brand svg{width:44px;height:44px}#clock{font-size:12px}.row{gap:7px}}
</style>
<header class="row between">
  <div class="row brand">
    <svg viewBox="0 0 56 56" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" aria-hidden="true">
      <circle cx="28" cy="28" r="26" stroke-opacity=".32"/>
      <path d="M7 31 Q14 21 24 23 T44 30 L48 22 Q43 23 39 26 M7 31 Q15 41 28 36 L44 28 L48 35 L40 32 M16 25 Q22 29 16 36"/>
      <path d="M30 5 V19 Q30 23 26 22 L24 20" stroke="#f4cb92"/><circle cx="13" cy="30" r="1" fill="currentColor"/>
      <path d="M12 42 Q16 45 20 42 T28 42 T36 42 T44 42" opacity=".6"/>
    </svg>
    <div><small>EP 01　/　逐镜审阅</small><h1>钓一条就走</h1></div>
  </div>
  <div id="totals"><span>已拍 <b id="done"></b></span><span>已选 <b id="picked"></b></span><div id="meter"></div></div>
</header>
<main>
  <article>
    <div id="bar" class="row between">
      <div class="row"><b id="id" class="mono"></b><h2 id="title"></h2><span id="state"></span></div>
      <div class="row">
        <select id="version" aria-label="切换拍次"></select>
        <div id="controls"><button id="wide">宽幅试映</button><button id="raw">原片</button></div>
      </div>
    </div>
    <section id="player" aria-label="拍次播放器">
      <div id="image"><video id="video" playsinline preload="metadata"></video><img id="still" alt="本镜首帧原画" hidden><div id="msg" role="status"></div></div>
      <div id="transport">
        <div class="row"><output id="frame"></output><input id="range" type="range" min="0" max="1" value="0" aria-label="逐格定位"><output id="clock"></output></div>
        <div class="row between">
          <div class="row">
            <button id="prev" title="上一镜（↑）">上镜</button><button id="back" title="退一格（←）">−1</button>
            <button id="play" class="primary" title="播放或暂停（空格）">播放</button>
            <button id="forward" title="进一格（→）">+1</button><button id="next" title="下一镜（↓）">下镜</button>
          </div>
          <div class="row">
            <select id="mode" aria-label="播放方式">
              <option value="one">单镜停</option><option value="loop">单镜循环</option><option value="chain">顺序连播</option>
            </select>
            <select id="speed" aria-label="播放速度"><option>0.25×</option><option>0.5×</option><option selected>1×</option><option>1.5×</option></select>
            <button id="mute">静音</button><button id="full">全屏</button>
          </div>
        </div>
      </div>
    </section>
    <section id="notes">
      <div class="row between">
        <small id="meta"></small>
        <div class="row"><a target="_blank" rel="noopener" id="art">对照原画</a><a target="_blank" rel="noopener" id="source">打开视频 ↗</a></div>
      </div>
      <p id="note"></p><p id="action"></p><dl id="plan"></dl><p id="lines"></p><p id="reason"></p>
      <details id="review"><summary>审片记录与证据格</summary><dl id="checks"></dl><div id="evidence"></div></details>
    </section>
  </article>
  <aside>
    <div id="nav">
      <form id="jump" class="row"><input id="query" type="text" autocomplete="off" placeholder="输入镜号，如 50" aria-label="跳转镜号"><button>跳转</button></form>
      <div id="filters" aria-label="按镜头状态筛选"></div>
    </div>
    <div id="list"></div>
  </aside>
</main>
<footer>空格 播放或暂停　·　← → 逐格　·　↑ ↓ 切镜　·　顺序连播仅播放筛选范围内的有效拍次。每镜默认打开选用版，未选镜头打开最新有效拍次。</footer>
<script>
'use strict';
const {shots, fps, total} = __DATA__;
const $ = id => document.getElementById(id);
const v = $('video'), slider = $('range'), list = $('list');
let shot, take, from, until, offset, cursor, sequence=0, clock=0;
let filter='全部', wantWide=true;
const pad = n => String(n).padStart(2,'0');
function tc(n){return [Math.floor(n/fps/60),Math.floor(n/fps)%60,n%fps].map(pad).join(':')}
function items(mode=filter){
  return shots.filter(s=>mode==='全部' || (mode==='可播' ? s.takes.length : s.state===mode));
}
function node(tag,text,parent){
  const el=document.createElement(tag); el.textContent=text; parent.append(el); return el;
}
function describe(id,entries){
  const dl=$(id);dl.replaceChildren();
  for(const [label,text] of entries) if(text){node('dt',label,dl);node('dd',text,dl)}
}
function index(){
  $('done').textContent=items('可播').length+' / '+shots.length;
  $('picked').textContent=items('已选').length+' / '+shots.length;
  for(const s of shots)node('i','',$('meter')).dataset.state=s.state;
  for(const kind of ['全部','可播','已选','待审','返修','未拍']){
    const b=node('button',kind+' '+items(kind).length,$('filters'));
    b.dataset.filter=kind;
    b.onclick=()=>{filter=kind;drawList()};
  }
}
function drawList(){
  for(const b of $('filters').children)b.setAttribute('aria-pressed',b.dataset.filter===filter);
  const y=list.scrollTop;
  list.replaceChildren();
  for(const s of items()){
    const b=node('button','',list);
    b.dataset.state=s.state;b.className='shot';b.title=s.title;
    b.setAttribute('aria-current',s===shot);
    node('span',s.id,b).className='mono';node('span',s.title,b);node('small',s.state,b);
    b.onclick=()=>show(s);
  }
  if(!list.children.length)node('p','此状态下暂无镜头',list).id='empty';
  list.scrollTop=y;
  const active=list.querySelector('[aria-current=true]');
  if(active){
    const a=active.getBoundingClientRect(),p=list.getBoundingClientRect();
    if(a.top<p.top || a.bottom>p.bottom)list.scrollTop+=a.top-p.top-(p.height-a.height)/2;
  }
  $('prev').disabled=!neighbor(-1);$('next').disabled=!neighbor(1);
}
function neighbor(direction,playable=false){
  const rows=items().filter(s=>!playable || s.takes.length);
  return direction>0 ? rows.find(s=>s.id>shot.id) : rows.reverse().find(s=>s.id<shot.id);
}
function change(direction){
  const s=neighbor(direction);
  if(s)show(s);
}
function inspect(){
  $('reason').textContent=take?.repair||'';
  const labels={identity:'角色',line_shadow:'线影',acting:'表演',contact:'接触',space:'空间',speech:'对白',sound:'声音'};
  const notes=Object.entries(take?.checks||{}).map(([k,t])=>[labels[k]||k,t]);
  describe('checks',notes);
  const area=$('evidence');area.replaceChildren();
  for(const e of take?.evidence||[]){
    const b=node('button','',area);
    node('b','F'+e.frame,b);
    const copy=node('span',e.seen,b);
    node('small',e.heard,copy);
    b.disabled=e.frame<from || e.frame>=until;
    b.onclick=()=>seek(e.frame);
  }
  $('review').hidden=!area.children.length && !$('checks').children.length;
}
function show(s,version=s.preferred,frame=null,start=false){
  shot=s;
  take=s.takes.find(t=>t.name===version)||s.takes.find(t=>t.name===s.preferred);
  [from,until]=take?.use||s.use;
  const wide=wantWide && take?.wide;
  offset=wide?from:0;
  const token=++sequence;
  cancelAnimationFrame(clock);v.pause();
  $('title').textContent=s.title;$('id').textContent=s.id;
  $('state').dataset.state=$('state').textContent=take?.state||s.state;
  $('note').textContent=s.note;$('action').textContent=s.action;$('lines').textContent=s.lines.join('\n');
  describe('plan',[['机位',s.camera],['声音',s.sound_note]]);
  $('art').href='原画审阅.html#'+s.id;
  const ver=$('version');ver.replaceChildren();
  for(const t of s.takes)ver.add(new Option(t.name+' · '+(t.state==='待审'&&t.passed?'已审待选':t.state),t.name));
  ver.hidden=!take;
  if(take)ver.value=take.name;
  $('wide').disabled=!take?.wide;
  $('wide').title=take?.wide?'宽幅画面与独立试演混音':'暂无匹配的试映文件';
  $('wide').setAttribute('aria-pressed',!!wide);$('raw').setAttribute('aria-pressed',!!take&&!wide);
  for(const id of ['range','play','back','forward','mute','speed','raw'])$(id).disabled=!take;
  $('meta').textContent='全片 '+tc(s.edit_span[0])+'　/　'+(until-from)+' 格　/　'+fps+' fps　/　'+
    (take?(wide?'宽幅 · 试演混音':'原片 · 参考声'):'首帧原画');
  $('source').hidden=!take;v.hidden=!take;$('still').hidden=!!take;
  slider.min=from;slider.max=until-1;
  display(frame??from);
  $('play').textContent='播放';
  drawList();inspect();
  const ref='#'+s.id+(take?'/'+take.name:'');
  // 部分浏览器的本地文件页禁用 history 写入，播放不依赖地址栏。
  if(location.hash!==ref){
    try{history.replaceState(null,'',ref)}catch(e){if(e.name!=='SecurityError')throw e}
  }
  if(!take){
    v.onloadedmetadata=null;v.onerror=null;v.removeAttribute('src');v.load();
    $('still').src=s.key;$('msg').textContent='未拍 · 仅显示原画';
    return;
  }
  $('msg').textContent='';
  const file=wide?s.id+'/preview/'+take.name+'/'+s.id+'.mp4':s.id+'/'+take.name+'/take.mp4';
  $('source').href=file;
  v.onloadedmetadata=()=>{
    if(token!==sequence)return;
    v.playbackRate=parseFloat($('speed').value);
    v.currentTime=(cursor-offset)/fps;
    if(start)play();
  };
  v.onerror=()=>{$('msg').textContent='视频读取失败，请核对本地文件或切换拍次'};
  v.src=file;
}
function display(frame){
  cursor=Math.min(until-1,Math.max(from,frame));
  slider.value=cursor;
  $('frame').value='F'+pad(cursor)+' / '+pad(until-1);
  $('clock').value=tc(shot.edit_span[0]+cursor-from);
}
function seek(frame){
  if(!take)return;
  v.pause();cancelAnimationFrame(clock);
  display(frame);
  if(v.readyState)v.currentTime=(cursor-offset+.08)/fps;
}
function play(){
  if(!take)return;
  const token=sequence;
  v.play().catch(()=>{if(token===sequence)$('msg').textContent='未能开始播放，请点击播放或打开视频'});
}
function toggle(){
  if(!take)return;
  if(!v.paused){v.pause();return}
  if(cursor===until-1)seek(from);
  play();
}
function end(){
  if(!take)return;
  const mode=$('mode').value, next=neighbor(1,true);
  if(mode==='chain' && next){show(next,next.preferred,null,true);return}
  if(mode==='loop'){seek(from);play();return}
  seek(until-1);
}
function tick(){
  if(v.paused||!take)return;
  const f=v.currentTime*fps+offset;
  if(f>=until){end();return}
  if(!v.seeking)display(Math.floor(f+.0001));
  clock=requestAnimationFrame(tick);
}
v.onplay=()=>{cancelAnimationFrame(clock);$('msg').textContent='';$('play').textContent='暂停';tick()};
v.onpause=()=>{if(v.paused){$('play').textContent='播放';cancelAnimationFrame(clock)}};
v.onended=()=>{if(v.ended)end()};
v.onclick=toggle;
$('play').onclick=toggle;
$('back').onclick=()=>seek(cursor-1);$('forward').onclick=()=>seek(cursor+1);
$('prev').onclick=()=>change(-1);$('next').onclick=()=>change(1);
slider.oninput=()=>seek(+slider.value);
$('speed').onchange=()=>{v.playbackRate=parseFloat($('speed').value)};
$('version').onchange=e=>show(shot,e.target.value,cursor,!v.paused);
for(const key of ['wide','raw'])$(key).onclick=()=>{
  wantWide=key==='wide';show(shot,take.name,cursor,!v.paused);
};
$('mute').onclick=()=>{v.muted=!v.muted;$('mute').textContent=v.muted?'开声':'静音'};
$('full').hidden=!document.fullscreenEnabled;
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('player').requestFullscreen();
document.onfullscreenchange=()=>{$('full').textContent=document.fullscreenElement?'退出全屏':'全屏'};
function jump(s,version){
  if(!items().includes(s))filter='全部';
  show(s,version);
}
$('query').oninput=e=>e.target.setCustomValidity('');
$('jump').onsubmit=e=>{
  e.preventDefault();
  const q=$('query'),id=q.value.trim().replace(/^s/i,'');
  const s=shots.find(row=>/^\d+$/.test(id)&&+row.id.slice(1)===+id);
  if(!s){q.setCustomValidity('请输入 1 至 '+shots.length+' 之间的镜号');q.reportValidity();return}
  q.value='';q.blur();jump(s);
};
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||['SELECT','TEXTAREA'].includes(e.target.tagName) || e.target.type==='text')return;
  const actions={ArrowLeft:()=>seek(cursor-1),ArrowRight:()=>seek(cursor+1),
                 ArrowUp:()=>change(-1),ArrowDown:()=>change(1),Space:toggle};
  if(!Object.hasOwn(actions,e.code))return;
  e.preventDefault();actions[e.code]();
});
function openHash(){
  const [id,version]=location.hash.slice(1).split('/');
  jump(shots.find(s=>s.id===id)||items('可播')[0]||shots[0],version);
}
index();openHash();window.addEventListener('hashchange',openHash);
</script>
</html>
'''


def build(root=ROOT):
    data = collect(root)
    template = PAGE
    manifest = Path(root) / "exports/S01-S74/selection.json"
    if (Path(root) / "drafts/takes/PAUSE").exists() and manifest.exists():
        edition = read(manifest)
        subset = data["shots"][:len(edition["shots"])]
        if [(s["id"],s["preferred"]) for s in subset] == [(s["id"],s["version"]) for s in edition["shots"]]:
            data.update(shots=subset, total=edition["frames"])
            template = template.replace("EP 01　/　逐镜审阅", "EP 01　/　第 1–74 镜")
            template = template.replace('</header>', '<a href="../exports/S01-S74/钓一条就走.mp4">播放合辑 · 02:20.625</a></header>')
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = Path(root) / "results/逐镜审阅.html"
    page.write_text(template.replace("__DATA__", payload), encoding="utf-8")
    return page


if __name__ == "__main__":
    print(build())
