"""从实际工作板生成《钓一条就走》的离线原画审阅页。只读原图与审片数据。"""
from pathlib import Path
import json
import re
from urllib.parse import quote

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


def inspect_key(root, name, canvas, tolerance):
    if not name:
        return {}
    file = (root / name).resolve()
    rel = file.relative_to(root).as_posix()
    if not file.is_file():
        return {}
    # 美术母图、动作预演和旧审片页都不补位。
    if set(rel.lower().split("/")) & {"previz", "animatic", "art"}:
        return {"problem": "设定或预演素材不能作原画"}
    try:
        with Image.open(file) as im:
            if im.format != "PNG" or im.n_frames != 1:
                return {"problem": "需要单张 PNG 原画"}
            im.load()
            w, h = im.size
            result = {"url": "../" + quote(rel), "size": [w, h]}
            if im.mode != "RGB":
                result["problem"] = "原图须为不透明 RGB"
            elif w < canvas[0] or h < canvas[1] or abs(w * canvas[1] / canvas[0] - h) > tolerance:
                result["problem"] = "原图尺寸或比例与原生画布不符"
            return result
    except (OSError, ValueError):
        return {"problem": "原图无法解码"}


def collect(root=ROOT):
    root = Path(root).resolve()
    board = json.loads((root / "drafts/board.json").read_text("utf-8-sig"))
    names = {}
    if board.get("storyboard"):
        book = (root / board["storyboard"]).with_name("分镜.md")
        if book.is_file():
            names = dict(re.findall(r"^##\s+(SHOT-[\w-]+)\s*·\s*(.+)$", book.read_text("utf-8-sig"), re.M))
    shots = []
    for shot in board["shots"]:
        a, b = shot["use"]
        first, end = shot["edit_span"]
        if end - first != b - a:
            raise ValueError(f"{shot['id']} 入剪区间与工作板不一致")
        slots = [(0, "首帧", shot.get("first"))]
        slots.extend((g["frame"], "引导帧", g["file"]) for g in shot.get("guides", []))
        if shot.get("last"):
            slots.append((shot["frames"] - 1, "尾帧", shot["last"]))
        keys = []
        for frame, role, name in sorted(slots):
            item = inspect_key(root, name, board["canvas"], 3 if role == "引导帧" else 2)
            keys.append(dict(role=role, source=frame, at=first + frame - a if a <= frame < b else None, **item))
        found = sum("url" in key for key in keys)
        review = (shot.get("key_review") or "").strip()
        if any(key.get("problem") for key in keys):
            state = "待纠正"
        elif not found:
            state = "待制"
        elif found < len(keys):
            state = "待补图"
        elif shot.get("keys_ok") is True and review:
            state = "已核准"
        else:
            state = "待复核"
        info = {field: shot.get(field, "") for field in
                ("id", "edit_span", "layout", "camera", "action", "purpose", "sound_note", "start", "end", "overlay")}
        shots.append(dict(**info, label=names.get(shot.get("storyboard_id"), ""),
                          review=review, keys=keys, found=found, state=state))
    return dict(shots=shots, fps=board["fps"], canvas=board["canvas"], crop=board["delivery"]["crop_xywh"],
                output=board["delivery"]["canvas"], pilot=board.get("pilot", "S50"),
                priority=board.get("pilot_reason", ""))


PAGE = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' file:">
<title>钓一条就走 · 原画审阅</title>
<style>
:root{color-scheme:dark;--bg:#0a161e;--paper:#10232e;--ink:#eef6f5;--sub:#a5bfcb;--line:#2b444f;--mint:#99eddb;--warm:#ffd49a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif}
main{margin:auto;max-width:1630px;padding:20px clamp(14px,3.4vw,58px) 30px}
header,nav,.row,.tools,.switch,.count,.title,.links,.filters{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
header,nav,.row{justify-content:space-between}header{border-bottom:1px solid var(--line);padding-bottom:16px}
.title{gap:15px}header svg{width:54px;height:54px}h1,h2,h3,p,figure{margin:0}
h1{font-size:clamp(22px,2vw,30px);line-height:1.35;letter-spacing:.04em}
small,.dim,footer{color:var(--sub);font-size:13px}b,strong,a{color:var(--mint)}a{text-underline-offset:4px}
a:hover{color:white}button,input{font:inherit;color:inherit;margin:0;accent-color:var(--mint)}
button{background:#142d39;cursor:pointer;padding:7px 13px;border:1px solid var(--line);border-radius:8px;font-size:14px}
button:hover:not(:disabled){border-color:var(--mint)}button:disabled{opacity:.4;cursor:default}
button:focus-visible,a:focus-visible,input:focus-visible{outline:3px solid var(--warm);outline-offset:2px}
[hidden]{display:none!important}.label{color:var(--mint);font-size:12px;letter-spacing:.13em;font-weight:bold}
.num,time{font-family:Consolas,monospace;font-variant-numeric:tabular-nums}
.count{gap:9px 21px}.count b{font-size:22px;margin-right:5px}.count small{margin-right:4px}
.progress{height:5px;background:#28414d;border-radius:5px;overflow:hidden;margin-top:9px}
#progress{height:100%;background:var(--mint)}
nav{margin:15px 0}.links{gap:18px;font-size:14px}.tools{gap:6px}
#pilot{color:var(--warm);border-color:#806342;background:#292a28}
section{display:grid;grid-template-columns:minmax(0,3.1fr) minmax(308px,1.05fr);gap:clamp(14px,1.7vw,28px);align-items:start}
section>div{min-width:0}.monitor{background:#030a0e;border:1px solid var(--line);border-radius:13px;overflow:hidden}
.toolbar{padding:10px 13px;background:var(--paper)}.switch{gap:0;padding:3px;background:#061720;border-radius:9px}
.switch button{background:transparent;border:0;padding:6px 11px}
button[aria-pressed=true]{background:var(--mint);color:#092c32;font-weight:bold}
#original{font-size:14px}#current{font-size:14px}.viewport{display:grid;place-items:center}
#view{display:block;position:relative;overflow:hidden;width:100%;aspect-ratio:var(--ar);max-width:calc(var(--ar) * 60vh)}
#view img{position:absolute;display:block;width:100%;height:100%;left:0;top:0;cursor:zoom-in}
#view.zoom img{cursor:zoom-out}
#view.cut{aspect-ratio:var(--cut);max-width:calc(var(--cut) * 60vh)}
#view.cut img{width:var(--w);height:var(--h);left:var(--x);top:var(--y)}
#bounds{position:absolute;pointer-events:none;width:var(--rw);height:var(--rh);left:var(--rx);top:var(--ry);
border-block:1px dashed #ffdfac;box-shadow:0 0 0 60vh #03141c55}
.cut #bounds{display:none}
.hold{text-align:center;position:absolute;inset:0;display:grid;align-content:center;gap:8px;
background:repeating-linear-gradient(-45deg,#0c1b25 0 1px,transparent 1px 19px)}
#emptyId{font:bold clamp(32px,5vw,72px) Consolas,monospace;color:#41616e}
.hold p{font-size:18px;color:var(--warm)}
figcaption{padding:9px 13px;background:#0e212b;font-size:13px;color:var(--sub)}
#keys{margin:12px 0 5px;display:flex;gap:10px;overflow-x:auto;padding:4px 2px 9px}
#keys button{flex:0 0 clamp(128px,18%,195px);padding:6px;text-align:left;background:var(--paper)}
#keys button[aria-current=true]{border-color:var(--mint);background:#183842;box-shadow:inset 0 -3px var(--mint)}
.thumb{display:flex;justify-content:center;align-items:center;overflow:hidden;aspect-ratio:var(--ar);background:#07131c;border-radius:4px;color:var(--sub)}
.thumb img{display:block;width:100%;height:auto}
#keys .row{padding:6px 3px 2px;gap:3px;font-size:13px}
aside{border:1px solid var(--line);background:var(--paper);border-radius:13px;padding:clamp(14px,1.4vw,22px)}
h2{font-size:21px;line-height:1.35}#status{border:1px solid #8b6c43;color:var(--warm);font-size:13px;padding:2px 9px;border-radius:20px}
#status.ready{color:var(--mint);border-color:#397971}
#timing{display:block;margin:8px 0 16px;font-size:14px;color:var(--sub)}
#action{font-size:17px;margin-top:6px;line-height:1.8}
#reviewBox{margin-top:16px;border-left:3px solid var(--mint);background:#19343d;padding:10px 13px;border-radius:0 7px 7px 0}
#review{white-space:pre-line;margin-top:4px;overflow-wrap:anywhere;font-size:14px}
#reason{color:var(--warm);margin-top:9px}
dl{display:grid;grid-template-columns:48px 1fr;gap:10px;margin:16px 0 5px;font-size:14px}
dt{color:var(--sub)}dd{margin:0}summary{cursor:pointer;color:var(--mint);font-size:14px}
details{margin-top:12px;padding-top:12px;border-top:1px solid var(--line)}details p{margin-top:8px;font-size:14px}
#links a{font-size:13px}.index{margin-top:19px;border-top:1px solid var(--line);padding-top:15px}
h3{font-size:17px}.filters{gap:6px}.filters button{font-size:13px;padding:5px 10px}
#grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(59px,1fr));gap:5px;margin-top:12px}
#grid button{padding:7px 2px;font:14px Consolas,monospace;color:#abc0ca;background:#10212a}
#grid .ready{color:var(--mint);background:#1b4143}
#grid .partial{color:var(--warm);background:#3f3429}
#grid button[aria-current=true]{border-color:var(--ink);box-shadow:inset 0 -2px var(--ink)}
footer{margin-top:18px}.warning{color:var(--warm)}
@media(max-width:960px){section{grid-template-columns:1fr}.count b{font-size:18px}.title svg{width:39px;height:39px}#keys button{flex-basis:148px}}
@media(max-width:540px){main{padding:12px}header{gap:14px}.count{gap:4px 12px}.title{gap:8px}.links{font-size:13px;gap:12px}.tools button{font-size:13px;padding:6px 9px}
.toolbar{gap:8px;padding:8px}.switch button{font-size:13px;padding:6px 9px}#keys button{flex-basis:126px}#action{font-size:16px}#grid{grid-template-columns:repeat(auto-fit,minmax(47px,1fr))}}
</style>
</head>
<body><main>
<header>
<div class="title">
<svg viewBox="0 0 60 60" aria-hidden="true">
<circle cx="30" cy="30" r="29" fill="#173640"/>
<g fill="none" stroke="#95ebd8" stroke-linecap="round" stroke-width="1.7"><path d="M9 39H50M17 44H29M38 44H44M25 49H35M35 6L32 15"/><ellipse cx="29" cy="39" rx="13" ry="3" fill="#173640"/></g>
<g transform="rotate(11 30 28)"><path d="M30 12V39" stroke="#fff3db" stroke-width="2"/><path d="M30 17Q19 20 28 38H32Q41 20 30 17" fill="#ffefdc"/><path d="M30 17Q24 18 24 26H36Q36 18 30 17" fill="#fc956d"/></g>
</svg>
<div><div class="label">EP 01　／　原画审阅</div><h1>钓一条就走</h1></div>
</div>
<div><div class="count" id="counts"></div><div class="progress"><div id="progress"></div></div></div>
</header>
<nav aria-label="浏览镜头">
<div class="tools"><button id="pilot">样镜</button><button id="prev">← 上一镜</button><button id="next">下一镜 →</button><button id="art">跳至下一组原画</button></div>
<div class="links"><a href="美术图册.html">角色与道具 ↗</a><a id="animatic">另看动态预演 ↗</a></div>
</nav>
<section><div>
<figure class="monitor" id="monitor">
<div class="row toolbar">
<div class="switch" aria-label="查看范围"><button id="all">全图</button><button id="crop">交付区域</button><button id="hand" hidden>达妮卡右手 ×3</button></div>
<label class="dim" id="lineControl"><input type="checkbox" id="lines" checked> 画幅线</label>
<a id="original" target="_blank" rel="noopener">打开原图 ↗</a>
</div>
<div class="viewport"><div id="view">
<a id="imageLink" title="点画面任意位置放大，再点还原" target="_blank" rel="noopener"><img id="image" alt=""></a><div id="bounds"></div>
<div class="hold" id="hold"><div class="num" id="emptyId"></div><p id="message"></p><small>这里只展示工作板选用的原画</small></div>
</div></div>
<figcaption class="row"><span id="current"></span><span id="dimensions"></span></figcaption>
</figure>
<div id="keys" aria-label="本镜原画"></div>
<small id="legend"></small>
</div>
<aside>
<div class="row"><h2 id="title"></h2><span id="status"></span></div>
<time id="timing"></time>
<div class="label">镜内动作</div><p id="action"></p>
<p id="reason"></p>
<div id="reviewBox"><strong>原画复核</strong><p id="review"></p></div>
<dl id="notes"></dl>
<details><summary>起止姿势与相邻镜头</summary>
<p><b>入镜</b>　<span id="in"></span></p><p><b>出镜</b>　<span id="out"></span></p>
<div class="row" id="links"></div></details>
</aside>
</section>
<div class="index">
<div class="row"><h3>镜号索引</h3><div class="filters">
<button id="every">全部</button><button id="wrists">达妮卡右手</button><button id="have">有原画</button><button id="wait">待制及待补</button><button id="passed">已核准</button>
</div></div>
<div id="grid"></div><small id="none" hidden>暂无符合条件的镜头。</small>
</div>
<footer>点画面任意位置放大三倍，再点还原。← → 切换原画，Shift 加方向键切换镜头。<br>
本页只读静态原画。动态预演用于核对节奏和走位，另页查看。时码末两位为帧数，出点不含该帧。</footer>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
'use strict';
const $=id=>document.getElementById(id);
const put=(id,s)=>$(id).textContent=s;
const {shots,canvas,crop,output,pilot,priority,fps}=JSON.parse($('data').textContent);
const [w,h]=canvas,[x,y,cw,ch]=crop;
const sizes={ar:w/h,cut:cw/ch,w:w/cw*100+'%',h:h/ch*100+'%',x:-x/cw*100+'%',y:-y/ch*100+'%',
             rx:x/w*100+'%',ry:y/h*100+'%',rw:cw/w*100+'%',rh:ch/h*100+'%'};
for(const [key,v] of Object.entries(sizes))document.documentElement.style.setProperty('--'+key,v);
const fmt=n=>String(n).padStart(2,'0');
const tc=n=>[Math.floor(n/fps/60), Math.floor(n/fps)%60,n%fps].map(fmt).join(':');
const px=arr=>arr.join(' × ');
const ref=(s,k=0)=>'#'+s.id+(k?'/'+k:'');
const approved=s=>s.state==='已核准';
const withArt=shots.filter(s=>s.found);
const count=shots.filter(approved).length;
const pilotIndex=Math.max(0,shots.findIndex(s=>s.id===pilot));
let focus=pilotIndex,key=0,cut=false,filter='every',detail=false;
// 按本版原画逐张标记达妮卡的右腕，坐标相对完整画布。换图后不沿用旧定位。
const wrists=__WRISTS__;
function el(tag,text){
  const item=document.createElement(tag);
  item.textContent=text;
  return item;
}
for(const [value,name] of [[count+' / '+shots.length,'镜已核准'],[withArt.length,'镜有图'],
    [new Set(withArt.flatMap(s=>s.keys.map(k=>k.url).filter(Boolean))).size,'张原画'],[shots.length-withArt.length,'镜无图']]){
  const item=el('span','');
  item.append(el('b',value),el('small',name));
  $('counts').append(item);
}
$('progress').style.width=(100*count/shots.length)+'%';
put('pilot','样镜 '+shots[pilotIndex].id);
put('all','全图 '+px(canvas));
put('crop','交付区域 '+px([cw,ch]));
put('legend','全图裁去顶部 '+y+' 像素、底部 '+(h-y-ch)+' 像素，交付区等比放大至 '+px(output)+'。原画文件保持原尺寸。');
const marked=k=>wrists[decodeURIComponent((k.url||'').split('/').pop())];
const filters={every:s=>true,wrists:s=>s.keys.some(marked),have:s=>s.found>0,wait:s=>!s.found||s.found<s.keys.length,passed:approved};
const grid=shots.map((s,i)=>{
  const b=el('button',s.id);
  b.className=approved(s)?'ready':s.state==='待制'?'':'partial';
  b.title=[s.id,s.label,s.state].join(' · ');
  b.setAttribute('aria-label',b.title);
  b.onclick=()=>jump(i,filter==='wrists'?Math.max(0,s.keys.findIndex(marked)):0);
  $('grid').append(b);
  return b;
});
function choose(id){
  filter=id;
  for(const f in filters)$(f).setAttribute('aria-pressed',f===id);
  grid.forEach((b,i)=>b.hidden=!filters[id](shots[i]));
  $('none').hidden=grid.some(b=>!b.hidden);
}
for(const f in filters)$(f).onclick=()=>choose(f);
let manual=false;
function setView(value,zoom=detail&&!manual,point=null){
  cut=value;
  const wrist=marked(shots[focus].keys[key]);
  const pos=point||wrist;
  $('hand').hidden=!wrist||!$('hold').hidden;
  manual=!!point;
  detail=!!(zoom&&pos&&$('hold').hidden);
  $('all').setAttribute('aria-pressed',!detail&&!cut);
  $('crop').setAttribute('aria-pressed',!detail&&cut);
  $('hand').setAttribute('aria-pressed',detail&&!manual);
  $('view').classList.toggle('zoom',detail);
  $('view').classList.toggle('cut',!detail&&cut);
  $('lineControl').hidden=detail||cut||!$('hold').hidden;
  $('bounds').hidden=detail||!$('lines').checked||!$('hold').hidden;
  const shift=t=>Math.min(100,Math.max(0,(3*t-50)/2))+'%';
  $('image').style.transformOrigin=detail?shift(pos[0])+' '+shift(pos[1]):'center';
  $('image').style.transform=detail?'scale(3)':'';
  if(detail)put('dimensions',manual?'局部 · 3 倍':'达妮卡右手 · 3 倍');
  else if($('hold').hidden)put('dimensions','原图 '+px(shots[focus].keys[key].size));
}
function showKey(){
  const s=shots[focus],k=s.keys[key];
  [...$('keys').children].forEach((b,i)=>b.setAttribute('aria-current',i===key));
  const label=k.role+' · 源帧 '+fmt(k.source);
  put('current',label+(k.at==null?'　未入剪 · 仅作引导':'　F'+String(k.at).padStart(4,'0')+'　'+tc(k.at)));
  put('dimensions',k.problem||(k.size?'原图 '+px(k.size):'待制'));
  $('dimensions').className=k.problem?'warning':'';
  function showError(note){
    $('hold').hidden=false;
    $('imageLink').hidden=$('original').hidden=true;
    $('imageLink').removeAttribute('href');
    $('original').removeAttribute('href');
    $('image').removeAttribute('src');
    put('emptyId',s.id);
    put('message',note);
    setView(cut);
  }
  if(!k.url){
    showError(k.problem||k.role+'待制');
    return;
  }
  $('hold').hidden=true;
  $('imageLink').hidden=$('original').hidden=false;
  $('imageLink').href=$('original').href=k.url;
  $('image').alt=s.id+' '+s.label+' · '+label;
  $('image').onerror=()=>{
    $('image').onerror=null;
    showError('图片读取失败，请检查任务文件的相对位置。');
  };
  $('image').src=k.url;
  setView(cut);
}
function showShot(){
  const s=shots[focus],[a,b]=s.edit_span;
  grid.forEach((btn,i)=>btn.setAttribute('aria-current',i===focus));
  $('prev').disabled=focus===0;
  $('next').disabled=focus===shots.length-1;
  $('art').disabled=!withArt.some(item=>item!==s);
  $('animatic').href='动态分镜.html#'+s.id;
  put('title',s.id+(s.label?'　'+s.label:''));
  put('status',s.state);
  $('status').className=approved(s)?'ready':'';
  put('timing',tc(a)+' – '+tc(b)+'　'+(b-a)+' 格 · '+((b-a)/fps).toFixed(3).replace(/0+$/,'').replace(/\.$/,'')+' 秒');
  put('action',s.action);
  put('reason',s.id===pilot?priority:'');
  $('reviewBox').hidden=!s.review||!s.found;
  put('review',s.review);
  put('in',s.start);
  put('out',s.end);
  $('links').replaceChildren();
  for(const i of [focus-1,focus+1]){
    const other=shots[i];
    if(!other)continue;
    const link=el('a',(i<focus?'← ':'')+other.id+' '+other.label+(i>focus?' →':''));
    link.href=ref(other);
    $('links').append(link);
  }
  $('notes').replaceChildren();
  for(const [label,value] of [['景别',s.layout],['运镜',s.camera],['声音',s.sound_note],['画面字',s.overlay]]){
    if(value)$('notes').append(el('dt',label),el('dd',value));
  }
  $('keys').replaceChildren();
  s.keys.forEach((item,i)=>{
    const btn=el('button',''),thumb=el('div',''),row=el('div','');
    thumb.className='thumb';row.className='row';
    if(item.url){
      const image=document.createElement('img');
      image.alt='';image.src=item.url;
      image.onerror=()=>thumb.textContent='读取失败';
      thumb.append(image);
    }else thumb.textContent=item.problem?'待纠正':'待制';
    row.append(el('span',item.role),el('small','源帧 '+fmt(item.source)));
    btn.title=item.at==null?'不入剪，保留作引导':tc(item.at);
    btn.append(thumb,row);
    btn.onclick=()=>jump(focus,i);
    $('keys').append(btn);
  });
  showKey();
}
function jump(i,k=0){
  if(!shots[i]||!shots[i].keys[k])return;
  location.hash=ref(shots[i],k);
}
function readHash(){
  const [id,slot]=location.hash.slice(1).split('/');
  const found=shots.findIndex(s=>s.id===id);
  focus=found>=0?found:pilotIndex;
  key=Number.isInteger(+slot)&&shots[focus].keys[+slot]?+slot:0;
  if(!filters[filter](shots[focus]))choose('every');
  showShot();
  if(location.hash)$('monitor').scrollIntoView({block:'nearest'});
}
$('pilot').onclick=()=>jump(pilotIndex);
$('prev').onclick=()=>jump(focus-1);
$('next').onclick=()=>jump(focus+1);
$('art').onclick=()=>{
  const i=shots.findIndex((s,j)=>s.found&&j>focus);
  jump(i<0?shots.findIndex(s=>s.found):i);
};
$('lines').onchange=()=>setView(cut);
$('all').onclick=()=>setView(false,false);
$('crop').onclick=()=>setView(true,false);
$('hand').onclick=()=>setView(cut,manual||!detail);
$('imageLink').onclick=e=>{
  if(e.ctrlKey||e.metaKey||e.shiftKey||!e.detail)return;
  e.preventDefault();
  if(detail){setView(cut,false);return}
  const r=$('image').getBoundingClientRect();
  setView(cut,true,[100*(e.clientX-r.left)/r.width,100*(e.clientY-r.top)/r.height]);
};
window.addEventListener('hashchange',readHash);
document.addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||!['ArrowLeft','ArrowRight'].includes(e.key))return;
  e.preventDefault();
  const delta=e.key==='ArrowLeft'?-1:1;
  if(e.shiftKey)jump(focus+delta);
  else jump(focus,key+delta);
});
choose('every');
readHash();
</script>
</body></html>
'''


def render(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    points = json.loads(Path(__file__).with_name("右手位置.json").read_text("utf-8-sig"))
    return PAGE.replace("__WRISTS__", json.dumps(points)).replace("__DATA__", payload)


def build(root=ROOT):
    page = render(collect(root))
    result = Path(root) / "results/原画审阅.html"
    result.parent.mkdir(exist_ok=True)
    result.write_text(page, encoding="utf-8")
    return result


if __name__ == "__main__":
    print(build())
