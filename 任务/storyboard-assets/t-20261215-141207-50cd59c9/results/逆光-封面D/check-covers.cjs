// node check-covers.cjs — Playwright and Chrome. The only outputs are the comparison sheets and checks.json.
'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { createHash } = require('node:crypto');
const assert = require('node:assert/strict');
const runtime = path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node');
const { chromium } = require(require.resolve('playwright', { paths: [__dirname, runtime] }));
const abs = file => path.resolve(__dirname, file);
const url = file => pathToFileURL(abs(file)).href;
const digest = file => createHash('sha256').update(fs.readFileSync(abs(file))).digest('hex');
const names = ['A-神性觉醒','B-昼与夜','C-余晖','D-似笑非笑','D-似笑非笑-4x3','D-似笑非笑-3x4'];
const files = names.map((name, i) => ({
  file:'assets/covers/' + name + '.jpg',
  size:i === 4 ? [1440,1080] : i === 5 ? [1080,1440] : [1920,1080]
}));
const modes = [
  {view:'grid', name:'四图对比', width:1432, columns:2, ids:[0,1,2,3]},
  {view:'mini', name:'缩略图对比', width:996, columns:4, ids:[0,1,2,3]},
  {view:'crops', name:'裁切对比', width:1496, columns:3, ids:[3,4,5]}
];
async function test() {
  for (const entry of files) entry.sha256 = digest(entry.file);
  const browser = await chromium.launch({headless:true, channel:'chrome'});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1024},offline:true});
    const errors = [];
    const sheets = [];
    const phoneWidths = [320,390,640];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', req => { if (!req.url().startsWith('file:')) errors.push(req.url()); });
    await page.goto(url('封面对比.html'));
    await page.locator('.frame img').evaluateAll(images => Promise.all(images.map(img => img.decode())));
    const active = page.locator('.frame:visible');
    const dialog = page.locator('dialog');
    async function mode(view) {
      await page.locator('[data-mode="' + view + '"]').click();
      assert.equal(await page.locator('main').getAttribute('data-view'),view);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    async function measure() {
      return active.evaluateAll(nodes => nodes.map(node => {
        const img = node.querySelector('img');
        const {x,y,width,height} = img.getBoundingClientRect();
        return {
          src:img.src, size:[img.naturalWidth,img.naturalHeight], frame:node.href,
          link:node.closest('figure').querySelector('figcaption a').href, x,y,width,height
        };
      }));
    }
    async function zoomed(id) {
      assert(await dialog.isVisible());
      const src = await page.locator('#full').evaluate(async img => { await img.decode(); return img.src; });
      assert.equal(src, url(files[id].file));
      assert.equal(await page.locator('#source').evaluate(a => a.href),src);
    }
    for (const {view,ids} of modes) {
      await mode(view);
      const items = await measure();
      assert.equal(items.length,ids.length);
      items.forEach(({src,frame,link,size,width,height},i) => {
        const file = files[ids[i]];
        assert.equal(src,url(file.file));
        assert.equal(frame,src);
        assert.equal(link,src);
        assert.deepEqual(size,file.size);
        assert(Math.abs(width/height-size[0]/size[1])<.001);
      });
      if (view==='mini') assert(items.every(item => item.width === 220));
      if (view==='crops') assert(Math.max(...items.map(i=>i.height))-Math.min(...items.map(i=>i.height))<.1);
      await active.first().click();
      for (const id of ids) {
        await zoomed(id);
        await page.keyboard.press('ArrowRight');
      }
      await zoomed(ids[0]);
      await page.keyboard.press('ArrowLeft');
      await zoomed(ids.at(-1));
      await page.keyboard.press('Escape');
      await dialog.waitFor({state:'hidden'});
    }
    for (const width of phoneWidths) {
      await page.setViewportSize({width,height:844});
      for (const {view,ids} of modes) {
        await mode(view);
        const items = await measure();
        assert(items.every(item => item.x >= 0 && item.x + item.width <= width));
        await active.last().click();
        await zoomed(ids.at(-1));
        await page.locator('#next').click();
        await zoomed(ids[0]);
        await page.locator('#previous').click();
        await zoomed(ids.at(-1));
        assert(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth));
        await page.locator('#close').click();
      }
    }
    // Capture the same DOM in a print layout, without the interactive controls.
    await page.setViewportSize({width:1432,height:1120});
    await page.mouse.move(0,0);
    await page.addStyleTag({content:`
      main[data-view]{width:100%;max-width:none;padding:24px 32px 12px}
      .choices,.note,figcaption a{display:none}
      .heading{width:100%;justify-content:space-between}
      h1{font-size:26px}p{font-size:17px}
      .frame{outline:none}
      figcaption{font-size:19px;min-height:46px;padding:6px 0}
      .code{font-size:18px}
      #covers{column-gap:24px}
      #crops{column-gap:21px}
      main[data-view="mini"]{padding:16px 22px 8px}
      [data-view="mini"] h1{font-size:19px}
      [data-view="mini"] figcaption{min-height:34px;padding:5px 0 3px}
      [data-view="mini"] :is(figcaption,p,.code){font-size:14px}
    `});
    for (const {view,name,width,columns,ids} of modes) {
      await page.setViewportSize({width,height:1120});
      await page.locator('[data-mode="'+view+'"]').evaluate(button=>button.click());
      const file = 'assets/scale/' + name + '.png';
      const items = await measure();
      assert.equal(items.filter(i=>i.y===items[0].y).length,columns);
      if (view==='mini') assert(items.every(item=>item.width===220));
      if (view==='crops') assert(items.every(item=>item.height===360));
      const data = await page.locator('main').screenshot({path:abs(file)});
      const size = [data.readUInt32BE(16),data.readUInt32BE(20)];
      assert.equal(size[0],width);
      sheets.push({file,size,sha256:digest(file),images:items.map(({x,y,width,height},i)=>({
        file:files[ids[i]].file, x,y,width,height
      }))});
    }
    assert.deepEqual(errors,[]);
    const report = {files,sheets,phoneWidths,keysAndDialog:true,offline:true,errors};
    fs.writeFileSync(abs('checks.json'),JSON.stringify(report,null,2)+'\n');
    console.log('Offline checks passed',sheets.map(sheet=>[sheet.file,sheet.size]));
  } finally { await browser.close(); }
}
test().catch(error => {console.error(error);process.exitCode=1;});
