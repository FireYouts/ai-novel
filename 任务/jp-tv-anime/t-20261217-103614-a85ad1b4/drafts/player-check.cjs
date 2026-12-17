// Offline integration test of the local single-file audition player.
const {chromium}=require('playwright');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.AUDITION_CHROMIUM,args:['--mute-audio']});
 try {
 const pg=await browser.newPage({viewport:{width:1240,height:936},offline:true});
 const errors=[];pg.on('pageerror',e=>errors.push(e.message));
 await pg.goto(pathToFileURL(path.resolve(__dirname,'../exports/listen.html')).href);
 assert.equal(await pg.locator('.clip').count(),15);
 assert.equal(await pg.locator('.title').count(),3);
 assert.equal(await pg.locator('.mood').count(),5);
 await pg.locator('#blind').click();
 const names=await pg.locator('.title').allTextContents();
 assert.ok(names.every(name=>name.startsWith('声音')));
 const order=await pg.locator('.clip').evaluateAll(nodes=>nodes.map(b=>b.dataset.key));
 await pg.locator('.mood').first().click();
 await pg.waitForFunction(()=>document.getElementById('audio').currentTime>.04);
 await pg.locator('#sea').check();
 await pg.waitForFunction(()=>surf.currentTime>.04);
 const first=await pg.locator('.clip.active').getAttribute('data-key');
 assert.equal(first,order[0]);
 await pg.locator('audio').evaluate(a=>{a.currentTime=a.duration-.05});
 await pg.waitForFunction(k=>document.querySelector('.clip.active')?.dataset.key===k,order[1]);
 await pg.locator('#stop').click();
 await pg.locator('#blind').click();
 assert.deepEqual(await pg.locator('.clip').evaluateAll(nodes=>nodes.map(b=>b.dataset.key)),order);
 await pg.locator('.title').last().click();
 const last=await pg.evaluate(()=>({key:current,queue:pending.slice()}));
 assert.equal(last.key,order[2]);
 assert.equal(last.queue.length,4);
 await pg.locator('#ref').click();
 await pg.waitForFunction(()=>document.getElementById('audio').currentTime>.04);
 assert.equal(await pg.locator('audio').evaluate(a=>a.duration),4);
 await pg.locator('#all').click(); assert.equal(await pg.evaluate(()=>pending.length),14);
 await pg.locator('#model').click(); assert.equal(await pg.evaluate(()=>pending.length),14);
 await pg.locator('#stop').click();
 await pg.reload();
 for(const [width,height] of [[1240,936],[390,844]]) {
  await pg.setViewportSize({width,height});
  assert.ok(await pg.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  if(process.argv[2])await pg.screenshot({path:path.join(process.argv[2],'player-'+width+'.png'),fullPage:true});
 }
 const decoded=await pg.evaluate(async()=>{const ctx=new AudioContext({sampleRate:48000});
   const durations=[];for(const k of Object.keys(data.clips)){
    const a=data.clips[k],response=await fetch(a.url),audio=await ctx.decodeAudioData(await response.arrayBuffer());
    if(Math.abs(audio.duration-a.duration)>.002)throw Error('duration '+k);
    durations.push(audio.duration);
   }await ctx.close();return durations.length});
 assert.equal(decoded,16);assert.deepEqual(errors,[]);
 console.log("Verified 16 embedded clips, queue order, blind/reveal, ambience, reference, wide and narrow layouts.");
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
