"""Build a standalone reader of the 68 source pairs. No model calls."""
import csv
import io
import json
from pathlib import Path

base=Path(__file__).resolve().parents[1]
catalog=json.loads((base/"inputs/corpus.json").read_text(encoding="utf8"))
stories=[("BW","Beyond the Wall","科幻悬疑","莉娜在高墙外长大。她遇到逃出来的瑞恩，发现让人不再感到痛苦的芯片，也在消除人的反抗。"),
         ("HT","His Toyboy","都市情感","背负学贷的医学生与富豪签下秘密契约。几年后两人重逢，医学生决心拿回自己的人生。"),
         ("MC","My Cure","奇幻爱情","狼王凯乌斯身负诅咒。他与艾瑞丝相爱、被谎言拆散，又在女儿遇险时重逢。")]
episodes={}
for record in catalog:
    key=record["id"]
    p=base/"inputs/prose"/key
    text=(p/"script.md").read_text(encoding="utf8")
    shots=list(csv.reader(io.StringIO((p/"reference.csv").read_text(encoding="utf8"))))[1:]
    assert len(shots)==record["records"]
    episodes[key]=dict(text=text,shots=shots,source=record["source"])
doc="""<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PROSE　68 集剧本与导演分镜</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f3ed;color:#202f34;font:15px/1.65 "Microsoft YaHei UI","PingFang SC",sans-serif}
main{max-width:1530px;margin:auto;padding:23px 32px 15px}h1{font-size:clamp(22px,2vw,33px);margin:0 0 14px;letter-spacing:.01em}
header,nav,aside{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{justify-content:space-between}small,summary,footer{font-size:13px;color:#50686d}
button,select,input{padding:9px 13px;font:inherit;border:1px solid #ccd5d2;background:#fff;color:inherit;border-radius:7px;max-width:100%}
button,select{cursor:pointer}button:hover{border-color:#007463}button[aria-pressed=true]{color:white;background:#065e5b;border-color:#065e5b}
input{flex:1;min-width:130px}strong,a{color:#106b64}aside{margin:13px 0}
#story{font-size:15px;margin-top:9px}section{display:grid;grid-template-columns:minmax(260px,36fr) minmax(390px,64fr);gap:14px;margin:12px 0}
article{border-radius:10px;border:1px solid #dde0da;background:#fff;overflow:hidden}
h2{font-size:16px;line-height:42px;margin:0;padding:0 18px;background:#e3ece7;display:flex;justify-content:space-between}
h2 a{font-size:13px;font-weight:400}.scroll{height:max(380px,calc(100vh - 357px));overflow:auto;scrollbar-color:#b7c7c1 transparent}
#src{font:16px/1.88 "Microsoft YaHei",sans-serif;padding:8px 22px 20px}#src p{margin:9px 0}#src h3{font-size:19px}
.shot{display:grid;grid-template-columns:45px 1fr;gap:9px;padding:13px 15px 15px;border-bottom:1px solid #e8e9e4;white-space:pre-line}
.num{font:700 14px/1.7 Consolas,monospace;color:#966538}.meta{font-size:13px;color:#13726a;margin-bottom:4px}.speech{color:#855228;font-size:14px;margin-top:5px}
footer{border-top:1px solid #d4d9d0;padding-top:7px}mark{background:#ffe79d}label{font-size:14px}
@media(max-width:790px){main{padding:14px}section{display:block}article{margin-top:12px}.scroll{height:45vh}nav button{font-size:13px;padding:6px 8px}}
</style>
<main><header><h1>剧本与导演分镜</h1><small>PROSE　/　3 部短剧　·　68 集　·　2,241 条非空记录</small></header>
<nav id="tabs"></nav><div id="story"></div>
<aside><button id="prev">上一集</button><select id="ep" aria-label="选择集数"></select><button id="next">下一集</button>
<input id="query" type="search" placeholder="搜索当前集剧本和分镜" aria-label="搜索当前集"><button id="demo">看「解锁」示例</button></aside>
<small id="hint"></small><section><article><h2>剧本正文<a id="original" target="_blank" rel="noopener">查看原件 ↗</a></h2><div class="scroll" id="src"></div></article>
<article><h2><span id="boardtitle"></span><a id="originalcsv" target="_blank" rel="noopener">查看原件 ↗</a></h2><div class="scroll" id="board"></div></article></section>
<footer>© 2026 The PROSE Authors　<a href="https://github.com/creDreams/PROSE">PROSE</a>　·　<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>　·　供对照的文字资料，未附成片或分镜图。省去重复人物简介及故事梗概，整理转义、空行及列名，按每集非空数据行编号。两栏可分别滚动，左右位置不表示逐行对应。内容含暴力及成人情节。</footer></main>
<script id="data" type="application/json">DATAHERE</script>"""
doc+=r"""<script>
const [stories,episodes]=JSON.parse(document.getElementById('data').textContent), $=s=>document.getElementById(s);
const keys=Object.keys(episodes),make=(tag,parent,text='',cls='')=>{let n=document.createElement(tag);n.textContent=text;n.className=cls;parent.append(n);return n};
let current='BW011';
function clean(s){return s.replace(/\\([\\.#&'"?!()_*,-])/g,'$1').replace(/&#39;/g,"'").replace(/&#34;/g,'"')}
function mark(el,raw){let s=clean(raw),q=$('query').value.trim();if(!q){el.textContent=s;return}let start=0,i;
while((i=s.indexOf(q,start))>=0){el.append(s.slice(start,i));make('mark',el,q);start=i+q.length}el.append(s.slice(start))}
function panel(){
let {text,shots}=episodes[current];$('src').replaceChildren();$('board').replaceChildren();
for(let l of text.split('\n').filter(t=>t.trim()&&t.trim()!=='---')){
let tag=l.startsWith('#')?'h3':l.startsWith('**')&&l.trim().endsWith('**')?'strong':'p';
mark(make(tag,$('src')),l.replace(/^#+\s*/,'').replaceAll('**',''))}
for(let row of shots){let [id,place,v,size,angle,move,persons,words,zh]=row;
let item=make('div',$('board'),'','shot');make('div',item,id.padStart(3,'0'),'num');let body=make('div',item);
mark(make('div',body,'','meta'),[place,size,angle,move,persons].filter(Boolean).join('　·　'));
mark(make('div',body),v||'原表未填画面描述');
if(words||zh)mark(make('div',body,'','speech'),[...new Set([words,zh].filter(Boolean))].join('\n'))}
$('boardtitle').textContent='导演分镜　·　'+shots.length+' 条';
for(let id of ['src','board']){let pane=$(id);pane.scrollTop=0;let m=pane.querySelector('mark');if(m)pane.scrollTop=m.getBoundingClientRect().top-pane.getBoundingClientRect().top-18}
$('hint').textContent=$('query').value?'本集匹配 '+document.querySelectorAll('mark').length+' 处':current==='BW011'?'对照第 4–6 镜。命令之后先给对方的反应，再让另一人强行按手。':'左侧为本集剧情，右侧为导演写的镜头。每条依次列场景、景别、机位、运镜与有记录的角色。'}
function show(id){if(!episodes[id])return; current=id;let prefix=id.slice(0,2),source=episodes[id].source;
$('query').value='';$('tabs').replaceChildren();$('ep').replaceChildren();
for(let [key,name,type,summary] of stories){
let names=keys.filter(k=>k.startsWith(key));let btn=make('button',$('tabs'),name+'　'+names.length+' 集');btn.setAttribute('aria-pressed',key===prefix);btn.onclick=()=>show(names[0]);
if(prefix===key){$('story').textContent=type+'　·　'+summary;
for(let k of names)make('option',$('ep'),episodes[k].text.split('\n')[0].replace(/^#+\s*/,'')).value=k;}}
$('ep').value=id;$('prev').disabled=keys.indexOf(id)===0;$('next').disabled=keys.indexOf(id)===keys.length-1;
let url='https://github.com/creDreams/PROSE/blob/0b33135d4731876c2619b898ac51557bb2f69225/data/'+source+'/';
$('original').href=url+'episodes/EP'+id.slice(2)+'_script.md';$('originalcsv').href=url+'storyboards-director/EP'+id.slice(2)+'_storyboard.csv';panel()}
$('ep').onchange=e=>show(e.target.value);$('prev').onclick=()=>show(keys[keys.indexOf(current)-1]);$('next').onclick=()=>show(keys[keys.indexOf(current)+1]);$('demo').onclick=()=>show('BW011');$('query').oninput=panel;
show(episodes[location.hash.slice(1)]?location.hash.slice(1):current)
</script></html>"""
(base/"results/68集剧本与导演分镜.html").write_text(doc.replace("DATAHERE",json.dumps([stories,episodes],ensure_ascii=False).replace("<",r"\u003c")),encoding="utf8")
