"""用《钓一条就走》v004 分镜和 drafts/acting.json 制作本地试听页。"""
import json
from pathlib import Path
from urllib.parse import quote
import wave

ROOT = Path(__file__).resolve().parents[1]
SCENES = [
    (0, 240, "湖底"), (240, 1416, "湖畔钓台"), (1416, 2736, "湖面与餐馆栈台"),
    (2736, 3168, "湖畔钓台"), (3168, 3840, "王宫后花园"),
]


def track_url(root, name):
    path = (root / name).resolve()
    relative = path.relative_to(root.resolve())
    with wave.open(str(path), "rb") as audio:
        if audio.getnframes() != 160 * audio.getframerate():
            raise ValueError(f"{name} 须从零帧对齐全片 160 秒")
    return "../" + quote(relative.as_posix())


def load_data(root=ROOT):
    plan = json.loads((root / "revisions/plan/v004/plan.json").read_text("utf-8-sig"))
    acting = json.loads((root / "drafts/acting.json").read_text("utf-8-sig"))
    speech = acting["speech"]
    if plan["fps"] != 24 or plan["frames"] != 3840 or len(speech) != len(plan["speech"]) or len(speech) != 27:
        raise ValueError("请核对 v004 分镜的时长和对白数")
    shots = [{"id": s["id"], "start": s["start"], "end": s["end"]} for s in plan["shots"]]
    previous = 0
    for line, ref in zip(speech, plan["speech"]):
        if any(line[k] != ref[k] for k in ("shot", "speaker", "text")):
            raise ValueError(f'{line["id"]} 的镜号、角色或台词与 v004 不一致')
        start, end = line["range"]
        if not previous <= start < end <= plan["frames"]:
            raise ValueError(f'{line["id"]} 的起止格错误或与前句重叠')
        previous = end
    data = {k: track_url(root, acting[k]) for k in ("dialogue", "preview")}
    fields = ("range", "id", "shot", "speaker", "text", "intent", "note", "mouth", "beats")
    data.update(reactions=acting["reactions"], scenes=SCENES, shots=shots, speech=[{k: x.get(k) for k in fields} for x in speech],
                fps=plan["fps"], frames=plan["frames"])
    for key in ("gaze", "turn"):
        data[key] = [{"range": a["range"], "intent": a["intent"]} for a in acting.get(key, [])]
    return data


PAGE = r'''<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src 'self' file:; img-src 'self' file:">
<title>钓一条就走 · 配音试演</title>
<style>
:root{--ink:#173f3d;--sub:#506f6a;--lake:#176b64;--orange:#bc4a25;--line:#d7e1d7;--paper:#fffef9;--mint:#d6ece0}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#f6f5ec;font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
main{max-width:1260px;margin:auto;padding:24px clamp(16px,3.5vw,50px)}
h1,h2,p{margin:0}h1,h2{font-family:"Songti SC","STSong","SimSun",serif}
h1{font-size:clamp(30px,3.6vw,46px);letter-spacing:.04em;line-height:1.25;margin:6px 0}
header,.spread,.row,.group{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.spread{justify-content:space-between}
header{border-bottom:2px solid var(--ink);padding-bottom:16px;flex-wrap:nowrap}
header svg{width:clamp(92px,26vw,308px)}
small,time,footer{font-size:13px;color:var(--sub)}
time,.num{font:14px Consolas,monospace;font-variant-numeric:tabular-nums}
.label{color:var(--lake);font-size:12px;letter-spacing:.13em;font-weight:bold}
em{color:var(--orange);font-style:normal}
a{color:var(--lake);text-underline-offset:4px}
button,select,input{font:inherit;cursor:pointer;color:inherit;margin:0}
button,select,.group{background:var(--paper);border:1px solid var(--line);border-radius:10px;padding:7px 13px}
button:hover:not(:disabled){background:var(--mint)}
button:disabled{opacity:.42;cursor:default}
:focus-visible{outline:3px solid #e57a41;outline-offset:2px}
.grid{display:grid;grid-template-columns:clamp(325px,33%,380px) minmax(0,1fr);gap:clamp(18px,3vw,40px);margin-top:22px}
nav,section{min-width:0}
select{font-size:14px;min-width:0}
#scene{flex:1}
#count{display:block;margin:12px 0 6px}
#list{max-height:clamp(360px,100vh - 285px,780px);overflow:auto;scrollbar-width:thin;scrollbar-color:#98bcb3 transparent;padding:3px 6px 3px 3px}
#list button{display:grid;grid-template-columns:38px minmax(0,1fr);align-items:center;gap:0 10px;text-align:left;width:100%;background:transparent;border:0;border-bottom:1px solid var(--line);padding:9px;margin:1px 0}
#list button:hover{background:#e6f0e6}
#list button[aria-current=true]{background:var(--ink);color:var(--paper)}
#list button[aria-current=true] small{color:var(--mint)}
#list button[aria-current=true] .num{color:#ffad74}
#list .num{color:var(--lake);font-size:17px;grid-row:span 2;text-align:center}
#list b{font-size:15px;font-weight:550}
.group{padding:3px;gap:2px;flex-wrap:nowrap}
.group button{padding:6px 13px;border:0;background:transparent;border-radius:7px;font-size:14px}
.group button[aria-pressed=true]{background:var(--lake);color:white}
#mode button[aria-pressed=true]{background:var(--ink)}
#play{background:var(--lake);color:white;min-width:86px;font-weight:bold}
#play:hover{background:var(--ink)}
#clock{font-size:18px;font-weight:bold;color:var(--ink)}
#bar{width:100%;accent-color:var(--orange);margin:14px 0 6px}
#help{display:block;margin-top:9px;min-height:2em}
#failure{color:var(--orange)}
article{background:var(--paper);border:1px solid var(--line);box-shadow:0 6px 18px #1c524109;border-radius:16px;padding:clamp(16px,2.4vw,32px);margin:12px 0 16px}
#face{height:80px;width:80px;border-radius:50%;border:1px solid var(--line);background:white url("../inputs/art/v002/lead-warm3.png") 82% 1% / 315% auto no-repeat}
#face.gold{background-position:18% 1%}
#name{font-size:21px}
#code{color:var(--lake);font-weight:bold}
h2{font-size:clamp(24px,2.5vw,34px);margin:18px 0 20px;line-height:1.55}
.info{display:grid;grid-template-columns:56px 1fr;gap:8px;align-items:baseline;padding-top:10px}
.info b{font-size:13px;color:var(--lake)}
#listen{border-top:1px solid var(--line)}
#listen b{color:var(--orange)}
details{border-top:1px solid var(--line);padding-top:12px;margin-top:16px;font-size:14px}
summary{cursor:pointer;color:var(--lake)}
#cues p,#lips,#beats{margin-top:8px} #beats{font-size:13px;color:var(--sub)}
#compare button{font:14px Consolas,monospace;background:#e1eee6;padding:6px 10px;border-radius:7px;color:var(--lake)}
#compare button:hover{background:var(--mint)}
footer{margin-top:16px}
@media(max-width:880px){
main{padding-top:12px}.grid{grid-template-columns:1fr;gap:15px;margin-top:14px}section{grid-row:1}header{padding-bottom:10px}
#list{max-height:360px}#face{height:64px;width:64px}footer{display:none}
}
@media(max-width:540px){
main{padding-inline:12px}small{font-size:12px}.row,.spread{gap:6px}
button,select{padding:7px 9px;font-size:14px}.group button{padding:6px 9px;font-size:13px}
#clock{font-size:15px}time{font-size:12px}#play{min-width:70px}#bar{margin-top:8px}
h2{margin:10px 0}#face{height:56px;width:56px}#name{font-size:18px}
}
</style>
<main>
<header>
<div><div class="label">EP 01　 /　 配音试演　 <em>v004 分镜</em></div>
<h1>钓一条就走</h1><small>5 场　·　27 句　·　02:40　·　24 fps　　<a href="分镜试读.html">分镜试读 ↗</a>　<a href="对白连听.wav">对白连听 ↗</a></small></div>
<svg viewBox="0 0 308 98" aria-hidden="true">
<circle fill="#ffc88b" cx="217" cy="49" r="29"/>
<path d="M4 70Q48 39 83 59T155 60T239 62T304 62V78H4" fill="#b9dbcd"/>
<path d="M1 74H303M32 80H87M205 81H269M123 88H191M84 94H141" stroke="#44857d" fill="none" stroke-width="1.7" stroke-linecap="round"/>
<g fill="none" stroke="#184c47" stroke-width="2" stroke-linecap="round"><path d="M47 39q7 -4 13 1q2 -8 10 -8M86 22q4 -1 9 2q2 -5 8 -5M147 1l-8 39"/><ellipse cx="132" cy="74" rx="34" ry="5" fill="#f6f5ec"/></g>
<g transform="rotate(12 133 67)" stroke="#184c47" stroke-width="2.4"><path d="M133 28V75"/><path fill="#fefbf1" d="M133 38q-15 3 -8 28l4 8h8l4 -8q7 -25 -8 -28Z"/><path fill="#ea7140" d="M133 38q-11 2 -10 17h20q1 -15 -10 -17Z"/></g>
</svg>
</header>
<div class="grid">
<nav aria-label="对白">
<div class="row">
<select id="who" aria-label="筛选角色"><option value="">两位角色</option><option>达妮卡</option><option>薇斯纳</option></select>
<select id="scene" aria-label="筛选场次"><option value="">全部场次</option></select>
</div>
<small id="count"></small><div id="list"></div>
</nav>
<section aria-label="试听">
<div class="spread">
<div class="group" id="mode" aria-label="播放方式">
<button id="one">单句</button><button id="queue">顺听</button><button id="full">整段</button>
</div>
<div class="group" id="track" aria-label="试听版本">
<button id="dialogue">干声</button><button id="preview">带环境声</button>
</div>
</div>
<small id="help"></small>
<div class="spread">
<div class="row"><button id="prev">上句</button><button id="play">▶ 播放</button><button id="next">下句</button></div>
<div><time id="clock"></time> <time id="end"></time></div>
</div>
<input type="range" id="bar" step="1" aria-label="全片时码，单位为帧">
<p role="alert" id="failure"></p>
<article>
<div class="spread"><div class="row"><div aria-hidden="true" id="face"></div><div><b id="name"></b><div class="num" id="code"></div></div></div>
<div><div class="label" id="place"></div><time id="range"></time></div></div>
<h2 id="text"></h2>
<div id="notes">
<div class="info" id="listen"><b>实听</b><p id="note"></p></div>
<div class="info"><b>表演</b><p id="intent"></p></div>
</div>
<details id="mouth"><summary>气口与口型提示</summary><p id="lips"></p><p id="beats"></p></details>
<details id="motion"><summary>本镜视线与转面安排</summary><div id="cues"></div></details>
</article>
<div class="row" id="compare"><b>两声“哎呀”</b></div>
<footer>空格播放或暂停　·　← → 切换对白　·　时码末两位为帧数<br>环境声仅供试听。人物小图取自角色设定，视线与转面为表演安排。</footer>
</section>
</div>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
'use strict';
const $=id=>document.getElementById(id), put=(id,text)=>$(id).textContent=text;
const data=JSON.parse($('data').textContent), {speech,shots,scenes,fps,frames}=data;
const pad=n=>String(n).padStart(2,'0');
const tc=f=>[Math.floor(f/fps/60),Math.floor(f/fps)%60,f%fps].map(pad).join(':');
const span=([a,b])=>tc(a)+' – '+tc(b);
const sceneOf=f=>scenes.findIndex(([a,b])=>a<=f&&f<b);
const sceneName=i=>'场 1-'+(i+1)+'　'+scenes[i][2];
const chosenScene=()=> $('scene').value==='' ? [0,frames] : scenes[+$('scene').value].slice(0,2);
const inRange=(f,[a,b])=>a<=f&&f<b;
const audios={dialogue:new Audio(data.dialogue),preview:new Audio(data.preview)};
let track='dialogue',mode='one',lines=[],line=null,pos=0,playing=false,serial=0,card='',ticker;
const audio=()=>audios[track];
const queued=()=>mode==='queue'&&lines[lines.indexOf(line)+1];
function bounds(){
  if(mode==='full')return chosenScene();
  const [a,b]=line.range;
  // 留下原停顿的前八格，按角色顺听时不混进被筛掉的对白。
  return queued()?[a,Math.min(b+8,speech[speech.indexOf(line)+1].range[0])]:line.range;
}
const buttons=new Map();
function pressed(group,id){
  for(const b of $(group).children)b.setAttribute('aria-pressed',b.id===id);
}
function drawCard(){
  // 时码可以停在出帧，卡片须保留最后一个实际播放的镜头。
  const f=Math.min(bounds()[1]-1,Math.floor(pos));
  const x=mode==='full'?speech.find(item=>inRange(f,item.range)):line;
  const shot=shots.find(s=>x?s.id===x.shot:s.start<=f&&f<s.end);
  const r=!x&&data.reactions.find(t=>inRange(f,t.range));
  const key=x?x.id:r?r.id:shot.id;
  if(card===key)return;
  card=key;
  for(const [item,b] of buttons){
    b.setAttribute('aria-current',x===item);
    if(x===item){
      const list=$('list'),rect=b.getBoundingClientRect(),box=list.getBoundingClientRect();
      if(rect.bottom>box.bottom||rect.top<box.top)
        list.scrollTop+=rect.top-box.top-(box.height-rect.height)/2;
    }
  }
  const range=x?x.range:[shot.start,shot.end];
  put('name',x?x.speaker:r?'薇斯纳 · 笑声':'无对白');
  put('code',x?x.id+' / '+x.shot:shot.id);
  put('place',sceneName(sceneOf(range[0])));
  put('range',span(range));
  put('text',x?x.text:r?r.intent:'听一听这段留白。');
  $('face').hidden=$('notes').hidden=!x;
  $('face').className=x&&x.speaker==='薇斯纳'?'gold':'';
  put('note',x&&x.note||'待实听');
  put('intent',x&&x.intent||'');
  $('mouth').hidden=!x;
  if(x){
    put('lips',x.mouth);
    put('beats',x.beats.map(b=>tc(b.frame)+' '+b.cue).join('　/　'));
  }
  const cues=$('cues');
  cues.replaceChildren();
  for(const [key,label] of [['gaze','视线'],['turn','转面']]){
    for(const cue of data[key]){
      if(cue.range[0]>=shot.end||cue.range[1]<=shot.start)continue;
      const p=document.createElement('p');
      p.textContent=label+'　'+span(cue.range)+'　'+cue.intent;
      cues.append(p);
    }
  }
  $('motion').hidden=!cues.children.length;
}
function display(){
  const f=Math.floor(Math.min(pos,bounds()[1]));
  $('bar').value=f;
  if(mode==='full'){
    $('prev').disabled=!lines.some(x=>x.range[0]<pos);
    $('next').disabled=!lines.some(x=>x.range[0]>pos);
  }
  put('clock',tc(f));
  drawCard();
}
function controls(){
  const [a,b]=bounds();
  $('bar').min=a;
  $('bar').max=b;
  put('end','/ '+tc(b));
  put('play',playing?'Ⅱ 暂停':pos>=b?'▶ 重听':'▶ 播放');
  pressed('mode',mode);
  pressed('track',track);
  $('one').disabled=$('queue').disabled=!lines.length;
  $('prev').disabled=!lines.length||mode!=='full'&&line===lines[0];
  $('next').disabled=!lines.length||mode!=='full'&&line===lines.at(-1);
  const tips={
    one:'点选对白即可单听。切换干声和环境声可在同一位置对照。',
    queue:'从选中句起顺听筛选结果。相邻对白间的长停顿缩至约三分之一秒。',
    full:($('scene').value===''?'全片':'本场')+'原速试听，保留所有角色和停顿。'+
      (track==='dialogue'?'干声包含两人对白和换肩时的笑声。':'环境声为简易试混。')
  };
  put('help',tips[mode]);
  display();
}
function stop(){
  playing=false;
  clearInterval(ticker);
  serial++;
  audio().pause();
}
function play(){
  const player=audio(),token=++serial;
  put('failure','');
  const [a,b]=bounds();
  if(pos>=b)pos=a;
  player.currentTime=pos/fps;
  playing=true;
  ticker=setInterval(tick,15);
  controls();
  player.play().then(()=>{
    if(token===serial)tick();
  }).catch(()=>{
    if(token!==serial)return;
    stop();
    put('failure','无法播放。请确认本页和两条 WAV 仍在原任务目录中。');
    controls();
  });
}
function tick(){
  if(!playing)return;
  const player=audio();
  if(player.seeking)return;
  const [a,b]=bounds();
  pos=Math.max(a,player.currentTime*fps);
  if(pos>=b||player.ended){
    const next=queued();
    if(next){
      line=next;
      pos=next.range[0];
      if(b<pos)player.currentTime=pos/fps;
      controls();
    }else{
      stop();
      pos=b;
      controls();
    }
  }else display();
}
for(const player of Object.values(audios)){
  player.ontimeupdate=player.onended=()=>{if(player===audio())tick()};
}
function start(kind,x){
  stop();
  mode=kind;
  line=x||lines[0]||null;
  pos=bounds()[0];
  play();
}
function toggle(){
  if(playing){stop();controls()}
  else play();
}
function step(direction){
  const i=mode==='full'?
    (direction>0?lines.find(x=>x.range[0]>pos):lines.findLast(x=>x.range[0]<pos)):
    lines[lines.indexOf(line)+direction];
  if(i)start('one',i);
}
function filter(){
  stop();
  lines=speech.filter(x=>(!$('who').value||x.speaker===$('who').value)&&inRange(x.range[0],chosenScene()));
  line=lines[0]||null;
  mode=line?'one':'full';
  card='';
  pos=bounds()[0];
  put('count',lines.length?lines.length+' 句　 /　 点选单听':'本场没有所选对白。可切到环境声听整段。');
  $('list').replaceChildren();
  buttons.clear();
  for(const item of lines){
    const b=document.createElement('button');
    b.innerHTML='<span class="num"></span><small></small><b></b>';
    b.children[0].textContent=item.id;
    b.children[1].textContent=item.speaker+'　'+item.shot+'　'+tc(item.range[0]);
    b.children[2].textContent=item.text;
    b.onclick=()=>start('one',item);
    $('list').append(b);
    buttons.set(item,b);
  }
  controls();
}
scenes.forEach((s,i)=>$('scene').add(new Option(sceneName(i),i)));
$('scene').onchange=$('who').onchange=filter;
for(const key of Object.keys(audios)){
  $(key).onclick=()=>{
    if(track===key)return;
    const resume=playing;
    stop();
    track=key;
    if(resume)play();else controls();
  };
}
$('play').onclick=toggle;
$('one').onclick=()=>start('one',mode==='full'?lines.find(x=>inRange(pos,x.range)):line);
$('queue').onclick=()=>start('queue',mode==='full'?lines.find(x=>x.range[1]>pos):line);
$('full').onclick=()=>start('full');
$('prev').onclick=()=>step(-1);
$('next').onclick=()=>step(1);
$('bar').oninput=()=>{
  const resume=playing;
  stop();
  pos=+$('bar').value;
  if(resume&&pos<bounds()[1])play();else controls();
};
for(const item of speech.filter(x=>x.text==='哎呀。')){
  const button=document.createElement('button');
  button.textContent=item.id+' · '+item.shot;
  button.onclick=()=>{
    $('scene').value=$('who').value='';
    filter();
    start('one',item);
  };
  $('compare').append(button);
}
document.addEventListener('keydown',event=>{
  if(event.altKey||event.ctrlKey||event.metaKey||event.target.matches('input,select'))return;
  if(event.code==='Space'){event.preventDefault();if(!event.repeat)toggle()}
  if(event.key==='ArrowLeft')step(-1);
  if(event.key==='ArrowRight')step(1);
});
filter();
</script>
</html>
'''


def render(data):
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return PAGE.replace("__DATA__", encoded)


if __name__ == "__main__":
    result = ROOT / "results/配音试演.html"
    result.write_text(render(load_data()), encoding="utf-8")
    print(result)
