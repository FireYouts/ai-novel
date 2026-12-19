const fs=require('node:fs'), path=require('node:path'),os=require('node:os'),{spawn}=require('node:child_process'),{pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
const file=pathToFileURL(path.resolve(__dirname,'../results/导演研究台.html')).href, profile=fs.mkdtempSync(path.join(os.tmpdir(),'study-sage-'));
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
  console.log('start',await ev('[document.title,current.label,v.readyState,v.currentTime,v.error?.message,document.querySelectorAll(".rule").length]'));
  for(let w of [1320,390]){
   await send('Emulation.setDeviceMetricsOverride',{width:w,height:870,deviceScaleFactor:1,mobile:w<500});
   assert.equal(await ev("document.body.scrollWidth<=innerWidth"),true);
   for(let j of [5,1,0,2,3,4,6,7]){
    await ev("$('nav').children["+j+"].click()");await wait(190);
    for(let t=0;t<24&&!(await ev("v.readyState>0&&!v.seeking"));t++)await wait(100);
    assert.equal(await ev("Math.abs(v.currentTime-current.span[0]/current.fps)<0.15&&v.readyState>0&&$('rules').children.length===3&&document.body.scrollWidth<=innerWidth"),true,'clip '+j);
   }
   await ev("$('showData').click();$('series').value='';$('query').value='';table()");
   assert.deepEqual(await ev("[$('list').children.length,document.body.scrollWidth<=innerWidth]"),[68,true]);
   assert.equal(await ev("$('series').value='his-toyboy';table();$('list').children.length"),23);
   assert.equal(await ev("$('query').value='016';table();$('list').children.length"),1);
   assert.equal(await ev("$('flag').click();$('list').children.length"),0);await ev("$('flag').click();$('showCases').click()");
   console.log('view',w,'OK');
  }
  await send('Runtime.evaluate',{expression:"$('play').click()",userGesture:true});await wait(750);
  assert.equal(await ev('v.currentTime>current.span[0]/current.fps+.15'),true);console.log('play OK');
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
