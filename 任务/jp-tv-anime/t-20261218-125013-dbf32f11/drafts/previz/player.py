"""Build a self-contained shot index next to the episode review. Movie stays local."""
import json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
board=json.loads((root/'drafts/board.json').read_text(encoding='utf-8-sig'))
review=json.loads((root/'results/预演校验.json').read_text(encoding='utf-8-sig'))
cuts=[{k:s.get(k,'') for k in ('id','edit_span','layout','action','camera','sound_note','overlay')}
      for s in board['shots']]
template=r"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>钓一条就走 · EP01 动态分镜</title>
<style>
:root{color-scheme:dark;--teal:#99eddb;--dim:#9fb7c4;--edge:#29434e}
*{box-sizing:border-box}body{margin:0;background:#0a161e;color:#e7f2f4;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1560px;padding:18px 3vw;margin:auto}header,.row,.toolbar,nav{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
header,.row{justify-content:space-between}header{border-bottom:1px solid var(--edge);padding-bottom:12px}
h1{font-size:23px;margin:0;letter-spacing:.05em}small,.dim{color:var(--dim);font-size:13px}
a{color:var(--teal);text-decoration:none}a:hover{text-decoration:underline}strong{color:var(--teal)}
section{display:grid;grid-template-columns:minmax(0,3fr) minmax(290px,1fr);gap:22px;align-items:start}
nav{margin:16px 0}button,select{font:inherit;color:inherit;border:1px solid var(--edge);border-radius:6px;background:#132834;padding:5px 10px;cursor:pointer}
button:hover,select:hover,button:focus-visible{border-color:var(--teal)}button[aria-current=true],.mint{background:var(--teal);color:#0b2a35;font-weight:bold}
.screen:fullscreen{max-height:none}.screen{position:relative;background:black;border-radius:10px;overflow:hidden;aspect-ratio:1280/784;max-height:68vh;margin:auto}
video{width:100%;height:100%;display:block;object-fit:contain;cursor:pointer}
#label,#sub{position:absolute;left:0;width:100%;pointer-events:none;color:#fff;text-align:center;font-size:clamp(12px,1.43vw,24px);letter-spacing:.04em}
#label{top:3.5%;color:#ffdda3}#sub{bottom:10%}#pos{font:14px Consolas,monospace;color:var(--teal)}
input{accent-color:var(--teal)}#track{width:100%;margin:15px 0 9px;cursor:pointer}.toolbar{margin-bottom:12px}#go{min-width:72px}
aside{border:1px solid var(--edge);border-radius:12px;padding:16px;background:#102330}
aside p{margin:.6em 0 1em}#acts{font-size:17px;min-height:98px;color:#ffdfb0}
#grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(46px,1fr));gap:4px;max-height:34vh;overflow:auto;margin-top:8px}
#grid button{padding:6px 0;font:14px Consolas,monospace}#grid button.risk:not([aria-current=true]){color:#ffd293}
.tiny{font-size:13px}footer{margin:1em 0;color:var(--dim)}
@media(max-width:960px){section{display:block}#grid{max-height:none}aside{margin-top:1em}#acts{min-height:0}.screen{max-height:none}nav{gap:5px}button{font-size:14px}}
</style>
<main>
<header><h1>钓一条就走 <small>EP01　／　动态分镜 03</small></h1>
<div class="tiny"><a href="../@MOVIE">直接看视频</a>　<a href="预演复核.md">复核记录</a>　<a href="美术图册.html">定稿设定</a></div></header>
<nav id="chapters" aria-label="章节"></nav>
<section><div>
<div class="screen" id="screen"><video id="v" src="../@MOVIE" playsinline preload="auto"></video><div id="label"></div><div id="sub"></div></div>
<input type="range" id="track" min="0" max="3839" step="1" value="0" aria-label="整片帧号">
<div class="toolbar"><button id="go" class="mint">播放</button><button id="prev">上一镜</button>
<button id="before">退一格</button><button id="after">进一格</button><button id="next">下一镜</button>
<select id="rate" aria-label="速度"><option value=".25">¼ 倍</option><option value=".5">½ 倍</option><option selected value="1">原速</option><option value="1.5">1.5 倍</option></select>
<button id="sound">静音</button><button id="full">全屏</button></div>
<div class="row"><b id="pos"></b><div><label><input id="loop" type="checkbox">循环本镜</label>　
<label><input type="checkbox" id="captions" checked>台词提示</label>　<label><input type="checkbox" id="titles" checked>画面字预览</label></div></div>
<footer class="tiny">空格播放或暂停　·　左右方向键逐帧查看　·　按住 Shift 切镜<br>24 帧／秒，时长 02:40。简化造型用来核对动作和节奏。字幕与画面字只在网页中显示，排版与时长待后期确定。</footer>
</div>
<aside><div class="row"><strong id="shot"></strong><span id="length" class="dim"></span></div>
<p id="acts"></p><div class="dim" id="camera"></div><p id="audio"></p>
<div class="row"><b>镜号索引</b><small>橙色为重点动作</small></div><div id="grid"></div></aside></section>
</main>
<script>
const cuts=@SHOTS, lines=@DUB, by=id=>document.getElementById(id),v=by('v'),track=by('track');
const chapters=[[1,'水下挂鱼'],[8,'两把椅子'],[20,'红绳与流苏'],[26,'等到傍晚'],[32,'两张价签'],[38,'踏锚追鱼'],[50,'交竿救场'],[63,'两盒鱼饵'],[71,'空池'],[80,'半张签']];
const fmt=x=>String(x).padStart(2,'0'),tc=f=>fmt(Math.floor(f/1440))+':'+fmt(Math.floor(f/24)%60)+':'+fmt(f%24);
let active=-1,frame=0,pending=null;
function btn(parent,name,fn){let b=document.createElement('button');b.textContent=name;b.onclick=fn;by(parent).append(b);return b}
for(let [n,name] of chapters)btn('chapters',name,()=>jump(n-1));
const choices=cuts.map((s,i)=>{let b=btn('grid',s.id,()=>jump(i));b.title=s.action;if([2,7,13,15,23,37,45,50,51,57,58,69,70,74,81,82].includes(i+1))b.className='risk';return b});
function draw(f){
 frame=Math.max(0,Math.min(3839,f));track.value=frame;
 let k=cuts.findIndex(s=>s.edit_span[1]>frame),s=cuts[k], [a,b]=s.edit_span;
 if(k!==active){
 if(active>=0)choices[active].removeAttribute('aria-current');active=k;choices[k].setAttribute('aria-current','true');
 let box=by('grid'),top=choices[k].offsetTop-choices[0].offsetTop;
 if(top<box.scrollTop||top+34>box.scrollTop+box.clientHeight)box.scrollTop=Math.max(0,top-60);
 by('shot').textContent=s.id+' · '+tc(a);by('length').textContent=(b-a)+' 格 ／ '+((b-a)/24).toFixed(2)+' 秒';
 by('acts').textContent=s.action;by('camera').textContent=s.layout+' '+s.camera;by('audio').textContent=s.sound_note;
 }
 by('pos').textContent=tc(frame)+'   F '+String(frame).padStart(4,'0')+'   '+s.id+' +'+fmt(frame-a);
 const line=lines.find(d=>frame>=d.frames[0]&&frame<d.frames[1]);
 by('sub').textContent=line&&by('captions').checked?line.speaker+(line.tag==='OS'?'（画外）':'')+'　'+line.text:'';
 let title=frame>=131&&frame<179?cuts[3].overlay:(k===3?'':s.overlay);
 by('label').textContent=by('titles').checked?title:'';
}
function seek(f,stop=true){
 if(stop)v.pause();f=Math.max(0,Math.min(3839,f));draw(f);
 if(v.readyState===0){pending=f;return}v.currentTime=(f+.12)/24;
}
function jump(k){k=Math.max(0,Math.min(cuts.length-1,k));seek(cuts[k].edit_span[0],false)}
function toggle(){if(v.paused){if(frame>=3839)seek(by('loop').checked?cuts[active].edit_span[0]:0);v.play()}else v.pause()}
function step(d){seek(frame+d)}
by('before').onclick=()=>step(-1);by('after').onclick=()=>step(1);
by('prev').onclick=()=>jump(active-1);by('next').onclick=()=>jump(active+1);
by('go').onclick=v.onclick=toggle;by('rate').onchange=e=>v.playbackRate=Number(e.target.value);
by('sound').onclick=()=>{v.muted=!v.muted;by('sound').textContent=v.muted?'开声':'静音'};
by('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():by('screen').requestFullscreen();
by('captions').onchange=by('titles').onchange=()=>draw(frame);
track.oninput=()=>seek(+track.value);v.onplay=()=>by('go').textContent='暂停';v.onpause=()=>by('go').textContent='播放';
v.onloadedmetadata=()=>{if(pending!==null){seek(pending);pending=null}};
v.onerror=()=>by('sub').textContent='视频读取失败，请保留审片页与任务目录的相对位置。';
document.addEventListener('keydown',e=>{
 if(e.target.tagName==='SELECT')return;
 if(e.code==='Space'){e.preventDefault();toggle()}
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();let d=e.key==='ArrowLeft'?-1:1;e.shiftKey?jump(active+d):step(d)}
});
function tick(){
 if(!v.paused&&!v.seeking){
 const f=Math.floor(v.currentTime*24+.001),[a,b]=cuts[active].edit_span;
 if(by('loop').checked&&f>=b)seek(a,false);else if(frame!==f)draw(f);
 }
 requestAnimationFrame(tick);
}
draw(0);tick();let mark=location.hash.match(/^#S(\d{1,2})$/i);if(mark)jump(Number(mark[1])-1)
</script></html>"""
def plain(o):
    return json.dumps(o,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
out=template.replace('@MOVIE',review['movie']).replace('@SHOTS',plain(cuts)).replace('@DUB',plain(board['dub']))
(root/'results/动态分镜.html').write_text(out+'\n',encoding='utf-8')
