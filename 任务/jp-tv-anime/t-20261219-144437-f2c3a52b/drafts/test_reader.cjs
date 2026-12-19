const fs=require('node:fs'), path=require('node:path'),os=require('node:os'),{spawn}=require('node:child_process'),{pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
const file=pathToFileURL(path.resolve(__dirname,'../results/导演规则.html')).href, profile=fs.mkdtempSync(path.join(os.tmpdir(),'study-sage-'));
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function main(){
 const p=spawn(process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless=new','--disable-gpu','--disable-background-networking','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
 let ws;
 try {
  let f=path.join(profile,'DevToolsActivePort');
  for(let i=0;i<140&&!fs.existsSync(f);i++)await wait(100);
  let port=Number(fs.readFileSync(f,'utf8').split(/\r?\n/)[0]), pages=await fetch('http://127.0.0.1:'+port+'/json/list').then(r=>r.json());
  ws=new WebSocket(pages.find(x=>x.type==='page').webSocketDebuggerUrl);
  await new Promise((ok,err)=>{ws.onopen=ok;ws.onerror=err});
  let i=0, pending=new Map();
  ws.onmessage=e=>{let o=JSON.parse(e.data);if(pending.has(o.id)){pending.get(o.id)(o.result);pending.delete(o.id)}};
  function send(method,params={}){return new Promise(ok=>{pending.set(++i,ok);ws.send(JSON.stringify({id:i,method,params}))})}
  async function ev(expression){let o=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(o.exceptionDetails)throw Error(o.exceptionDetails.exception.description);return o.result.value}
  await send('Page.navigate',{url:file});await wait(1050);

  for(let width of [1320,390]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:870,deviceScaleFactor:1,mobile:width<500});
    assert.deepEqual(await ev("$('tabs').children[0].click();[R.length,E.episodes.length,L.length,$('list').querySelectorAll('article').length,document.body.scrollWidth<=innerWidth]"),[381,68,11,381,true]);
    assert.equal(await ev("$('q').value='BW014_B03';filter();$('list').querySelectorAll('article').length"),1);
    assert.equal(await ev("index();$('status').selectedIndex=1;filter();$('list').querySelectorAll('article').length"),30);
    assert.equal(await ev("index();var s=0;for(let n=1;n<=68;n++){$('ep').selectedIndex=n;filter();s+=$('list').querySelectorAll('article').length};s"),381);
    assert.equal(await ev("$('tabs').children[1].click();J.every(j=>{$('episode').value=j.episode;$('cycle').selectedIndex=j.cycle;compare();return document.querySelectorAll('.pair article:nth-child(2) .shot').length===j.count+5 && document.body.scrollWidth<=innerWidth})"),true);
    assert.equal(await ev("$('tabs').children[2].click();document.querySelectorAll('main>article').length===20 && document.body.scrollWidth<=innerWidth"),true);
    assert.equal(await ev("document.querySelector('video').getAttribute('src')"),"../exports/新旧对照.mp4");
    console.log('reader',width,'OK')
  }
 }finally{
  if(ws&&ws.readyState===1){ws.send(JSON.stringify({id:900,method:'Browser.close'}));ws.close()}
  for(let t=0;t<25&&p.exitCode===null;t++)await wait(150);
  if(p.exitCode===null)p.kill();
  const absolute=fs.realpathSync(profile);
  await wait(1500);
  if(path.dirname(absolute)===fs.realpathSync(os.tmpdir())&&/^study-sage-[a-z0-9]{6}$/i.test(path.basename(absolute)))await fs.promises.rm(absolute,{recursive:true,force:true,maxRetries:6,retryDelay:500});
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
