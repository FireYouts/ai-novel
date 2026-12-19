"""Offline chapter review of the post cut. Embedded cues, no server or external fonts."""
import json
from pathlib import Path
W=Path(__file__).resolve().parents[2]
R=W/"results"
def read(file):
    return json.loads((W/file).read_text(encoding="utf8"))
b=read("drafts/board.json")
m=read("exports/v002/media.json")
e=read("exports/v002/edit.json")
mix=read("inputs/audio/v003/mix.json")
assert m["frames"]==3375 and len(e["shots"])==74
labels="挂鱼 撕签 倒游 相望 黑手 双鱼 线轮 甩竿 双钩 约定 茶碟 抽椅 落座 抄网 挪扣 哎呀 晚了 起身 飞掠 流苏 馅饼 靠近 拉绳 倒悬 回答 鱼漂 肩痛 等待 半句 分头 抬鱼 第二尾 两张纸 松手 对视 睁眼 吞鱼 出水 抢竿 落锚 破浪 再来一回 回应 抽锚 鱼尾 哎呀 变脸 站稳 浪墙 交竿 入孔 网圈 红绳 回话 扯绳 铜环 布兜 回掷 落水 雨点 点名 流苏 收线 半条 借饵 转盒 摊掌 双封条 忍笑 换肩 喷泉 钓竿 木桶 反抽椅".split()
assert len(labels)==74
scenes={1:"湖底",8:"湖畔钓台",32:"湖面与栈台",63:"灯下",71:"后花园"}
rows=[]
for j,item in enumerate(e["shots"]):
    s=b["shots"][j]
    assert s["id"]==item["id"]
    a,z=s["edit_span"]
    rows.append(dict(n=s["id"],a=a,z=z,label=labels[j],v=item["version"],scene=scenes.get(j+1,"")))
data=json.dumps(dict(shots=rows,dialog=[x for x in mix["lines"] if x["text"]]),ensure_ascii=False).replace("<",r"\u003c")
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>钓一条就走 · 剪辑审阅</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0d1e25;color:#f4f4ea;font:15px/1.5 'Microsoft YaHei',sans-serif}
main{max-width:1560px;margin:0 auto;padding:20px 3vw}header,.bar,footer{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{margin-bottom:16px}h1{font-size:23px;margin:0}small,footer{color:#a6c1c2;font-size:13px}
a{color:#9fe4d4;text-decoration:none}a:hover{text-decoration:underline}.right{margin-left:auto}
section{display:grid;grid-template-columns:minmax(0,1fr) 266px;gap:18px}
article{align-self:start}video{width:100%;display:block;background:#000;aspect-ratio:64/27;border-radius:6px}
video::cue{background:#102432bd;color:white;font:19px 'Microsoft YaHei'}aside{overflow:auto;max-height:min(74vh,780px);scrollbar-color:#38545d transparent}
.bar{margin-top:16px}button,select{border:1px solid #35505a;background:#172e37;color:#e1efed;border-radius:5px;cursor:pointer;padding:7px 11px;font:inherit}
button:hover,select:hover{background:#24505b}button[aria-pressed=true],.current{background:#bdece0!important;color:#10282e}
aside button{display:flex;align-items:center;gap:12px;width:100%;border:none;border-radius:0;border-bottom:1px solid #29444d;font-size:14px}
aside b{width:32px}aside span{margin-left:auto;font:13px monospace;opacity:.77}
h2{font-size:14px;position:sticky;top:0;z-index:1;background:#0d1e25;padding:10px 8px;color:#edcd8a;margin:0;letter-spacing:2px}
#status{font-variant-numeric:tabular-nums;color:#bdece0}footer{margin-top:21px;border-top:1px solid #34515a;padding-top:15px}
#note{padding:15px 0;color:#bdcfce}#line{font-size:18px;margin:16px 0 0;min-height:30px}
@media(max-width:880px){section{grid-template-columns:1fr}aside{max-height:38vh}main{padding:15px}.bar{gap:6px}button{font-size:13px}}
</style><main><header><h1>钓一条就走</h1><small>剪辑版 v002　/　74 镜　/　24 fps</small><a class=right href="../exports/v002/film.mp4">打开影片 ↗</a></header>
<section><article>
<video id="film" controls playsinline preload="metadata" poster="剪辑首帧.jpg" src="../exports/v002/film.mp4"></video>
<div class=bar><button id=back>上一镜</button><button id=replay>重看本镜</button><button id=next>下一镜</button>
<button id=repeat aria-pressed=false>单镜循环</button><button id=cc aria-pressed=true>字幕</button>
<select aria-label="速度" id=speed><option>0.25</option><option>0.5</option><option value=1 selected>原速</option><option>1.25</option></select></div>
<div class=bar><button id=left>退一帧</button><button id=right>进一帧</button><span id=status></span></div>
<div id=line></div><div id=note></div>
<footer><a href="../drafts/cut/speech.srt" download>对白字幕</a><a href="../inputs/audio/v003/mix.wav">独立混音</a>
<a href="逐镜审阅.html">逐镜拍次</a><a href="剪辑复核.md">复核记录</a><small class=right>在第 74 镜结束</small></footer>
</article><aside id=list aria-label="镜头索引"></aside></section></main>
<script>
const data=DATASET, shots=data.shots, $=id=>document.getElementById(id), v=$('film'), nav=$('list')
let now=-1, loop=false, target=0, buttons=[]
const notes={S07:"气泡在镜内第 9 格切到线轮。",S14:"先听两次挪，中间停一下，再说后半句。",S42:"全片第 1830 帧转面略糊，1831 帧已经抬头张口。",S47:"第 7 格切到夸张反应。",S50:"看下方黑手控索、上方黑手合握，随后白手退出。",S51:"两个竿柄分孔，第 2183 帧穗尾快移时有轻微拖影。",S59:"落水重音在全片第 2536 帧。",S61:"点名后留了六帧安静。",S74:"按停拍范围在抽椅处结束。"}
function clock(f){return Math.floor(f/1440)+':'+String(Math.floor(f/24)%60).padStart(2,'0')+'.'+String(f%24).padStart(2,'0')}
function seek(f){v.currentTime=(Math.max(0,Math.min(3374,f))+.01)/24}
function jump(i,play){target=Math.max(0,Math.min(73,i));seek(shots[target].a);if(play)v.play()}
shots.forEach((s,i)=>{
 if(s.scene){let h=document.createElement('h2');h.textContent=s.scene;nav.append(h)}
 let btn=document.createElement('button');btn.innerHTML='<b>'+s.n+'</b>'+s.label+'<span>'+clock(s.a)+'</span>'
 btn.onclick=()=>jump(i,true);buttons.push(btn);nav.append(btn)
})
function frame(){return Math.max(0,Math.min(3374,Math.floor(v.currentTime*24+.0001)))}
function update(){
 let f=frame()
 if(loop&&!v.paused&&!v.seeking&&(f>=shots[target].z||f<shots[target].a)){seek(shots[target].a);f=shots[target].a}
 let i=shots.findIndex(s=>s.z>f),s=shots[i]
 if(now!==i){
   if(now>=0)buttons[now].className=''
   buttons[i].className='current';now=i
   if(!loop)target=i
   let r=buttons[i].getBoundingClientRect(),a=nav.getBoundingClientRect()
   if(r.bottom>a.bottom||r.top<a.top+45)nav.scrollTop+=r.top-a.top-90
   $('note').textContent=(notes[s.n]||'')+'　选片 '+s.v+' · '+(s.z-s.a)+' 帧'
 }
 $('status').textContent=s.n+'　'+s.label+'　镜内 '+(f-s.a)+'　全片 '+f+' / 3374'
 let l=data.dialog.find(x=>f>=x.frames[0]&&f<x.frames[1])
 $('line').textContent=ccOn&&l?l.text:''
 requestAnimationFrame(update)
}
let ccOn=true,track=v.addTextTrack('subtitles','中文对白','zh')
for(let l of data.dialog)track.addCue(new VTTCue(l.frames[0]/24,l.frames[1]/24,l.text))
function sync(){for(let t of v.textTracks)t.mode=ccOn&&t===track?'showing':'disabled'}
v.addEventListener('loadedmetadata',sync);sync()
$('cc').onclick=()=>{ccOn=!ccOn;sync();$('cc').setAttribute('aria-pressed',ccOn)}
$('repeat').onclick=()=>{target=now;loop=!loop;$('repeat').setAttribute('aria-pressed',loop)}
v.onended=()=>{if(loop)jump(target,true)}
$('back').onclick=()=>jump(now-1,!v.paused);$('next').onclick=()=>jump(now+1,!v.paused)
$('left').onclick=()=>{v.pause();seek(frame()-1)};$('right').onclick=()=>{v.pause();seek(frame()+1)}
$('replay').onclick=()=>jump(now,true);$('speed').onchange=()=>v.playbackRate=Number($('speed').value)
update()
</script></html>"""
(R/"剪辑审阅.html").write_text(page.replace("DATASET",data),encoding="utf8")
