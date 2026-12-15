// Run with Node.js and Playwright. Render only local delivery documents, never change the artwork.
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { createHash } = require('node:crypto');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const abs = file => path.resolve(__dirname, file);
const url = file => pathToFileURL(abs(file)).href;
const digest = file => createHash('sha256').update(fs.readFileSync(abs(file))).digest('hex');
async function test() {
  const browser = await chromium.launch({headless:true,channel:'chrome'});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1024},offline:true});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url('封面对比.html'));
    const images = page.locator('.frame img');
    assert.equal(await images.count(),4);
    const entries = [];
    for (let i=0;i<4;i++){
      const item=await images.nth(i).evaluate(async img=>{
        await img.decode();
        return {file:img.getAttribute('src'),size:[img.naturalWidth,img.naturalHeight]};
      });
      assert.deepEqual(item.size,[1920,1080]);
      item.sha256=digest(item.file);
      if (i) {
        const png=item.file.replace('covers','originals').replace('.jpg','.png');
        item.original={file:png,sha256:digest(png),size:await page.evaluate(async src=>{
          const img = new Image();img.src=src;await img.decode();
          return [img.naturalWidth,img.naturalHeight];
        },url(png))};
      } else {
        assert.equal(item.sha256,digest('../../../../storyboard-video/t-20261215-125232-d97945df/exports/逆光-封面.jpg'));
      }
      entries.push(item);
    }
    const focus = page.locator('dialog');
    const full = page.locator('#full');
    await images.nth(0).click();
    for (let i=0;i<4;i++) {
      assert(await focus.isVisible());
      await full.evaluate(img=>img.decode());
      assert.equal(await full.evaluate(img=>img.src),url(entries[i].file));
      assert.equal(await page.locator('#source').evaluate(a=>a.href),url(entries[i].file));
      await page.keyboard.press('ArrowRight');
    }
    await page.keyboard.press('ArrowLeft');
    assert.equal(await full.evaluate(img=>img.src),url(entries[3].file));
    await page.keyboard.press('Escape');
    assert(!(await focus.isVisible()));
    await page.locator('[data-size="small"]').click();
    const widths=await images.evaluateAll(a=>a.map(img=>img.getBoundingClientRect().width));
    assert(widths.every(w=>w===220));
    await page.setViewportSize({width:390,height:844});
    for (const mode of ['small','grid']) {
      await page.locator('[data-size='+mode+']').click();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    await page.setViewportSize({width:1440,height:1024});
    await page.mouse.move(1,1);
    // Static print layout uses the same images and labels as the live comparison.
    await page.addStyleTag({content:`
      main{width:100%;padding:26px 32px 12px}
      .options,.note,figcaption a{display:none}
      h1{font-size:27px}.heading{width:100%;justify-content:space-between}
      .title{font-size:20px}.code{font-size:18px}p{font-size:17px}
      .frame{outline:none;border-radius:0}
      figcaption{padding:10px 0 6px;min-height:44px}.grid{column-gap:24px;row-gap:14px}
      .grid.small{grid-template-columns:repeat(4,220px)}
      body.compact main{padding:16px 22px 8px}
      body.compact .title,body.compact .code,body.compact p{font-size:14px}
      body.compact h1{font-size:19px}body.compact figcaption{min-height:32px;padding:6px 0 3px}
    `});
    await page.locator('main').screenshot({path:abs('assets/scale/四图对比.png')});
    await page.setViewportSize({width:996,height:768});
    await page.evaluate(()=>{document.querySelector('.grid').classList.add('small');
      document.body.classList.add('compact');
      document.querySelector('.heading p').textContent='缩略图对比　每张宽 220 px';
    });
    await page.locator('main').screenshot({path:abs('assets/scale/缩略图对比.png')});
    assert.deepEqual(errors,[]);
    const report={files:entries,desktopThumbnailWidths:widths,originalMatched:true,
      mobileNoOverflow:true,keysAndDialog:true,offline:true,errors};
    fs.writeFileSync(abs('checks.json'),JSON.stringify(report,null,2)+'\n');
    console.log('Passed offline layout checks', widths);
  } finally { await browser.close(); }
}
test().catch(err=>{ console.error(err);process.exitCode=1; });
