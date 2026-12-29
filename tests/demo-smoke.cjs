// Run "python3 demo/build.py" first. Pass DEMO_URL to test the published build.
'use strict';
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const {pathToFileURL}=require('node:url');
const path = require('node:path');
const fs = require('node:fs');
const target=process.env.DEMO_URL || pathToFileURL(path.resolve(__dirname,'../dist/index.html')).href;
async function exercise(browser,lang,mobile) {
  const width=mobile?390:1392, height=mobile?844:864;
  const page=await browser.newPage({viewport:{width,height},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce',locale:lang==='en'?'en-US':'zh-CN'});
  page.setDefaultTimeout(7000);
  const issues=[];
  const quote=lang==='en'?'We send the same query twice.':'同一个关键词会重复请求。';
  page.on('pageerror',e=>issues.push(e.message));
  page.on('request',q=>{if(['fetch','xhr','websocket'].includes(q.resourceType()))issues.push(q.url())});
  const snap=async key=>{
    if(!process.env.PREVIEW_DIR)return;
    fs.mkdirSync(process.env.PREVIEW_DIR,{recursive:true});
    await page.screenshot({path:path.resolve(process.env.PREVIEW_DIR,lang+'-'+(mobile?'phone':'desktop')+'-'+key+'.png')});
  };
  try{
    // Test the delivered HTML before the runtime changes the document language.
    const response=await page.goto(target);
    const markup=await response.text();
    assert.match(markup,/<html lang="en"/);
    assert.doesNotMatch(markup,/[\u3400-\u9fff]/);
    await page.locator('.card.main').waitFor();
    assert.equal(await page.locator('html').getAttribute('lang'),lang==='zh'?'zh-CN':'en');
    const alt=lang==='en'?'zh':'en';
    await page.goto(target+'?lang='+alt);
    await page.locator('.card.main').waitFor();
    assert.equal(await page.locator('html').getAttribute('lang'),alt==='zh'?'zh-CN':'en');
    await page.click('#demo-lang');
    await page.waitForURL('**?lang='+lang+'&theme=*');
    await page.goto(target+'?lang='+lang+'&theme='+(lang==='zh'?'dark':'light'));
    const link=page.locator('#demo-github');
    assert.equal(await link.textContent(),'GitHub ↗');
    assert.equal(await page.locator('html').getAttribute('lang'),lang==='zh'?'zh-CN':'en');
    await page.locator('.card.main').waitFor();
    assert.equal(await page.locator('.card').count(),5);
    assert.equal(await page.locator('#rail').isHidden(),mobile);
    await snap('tree');
    const before=await page.locator('#world').getAttribute('style');
    await page.mouse.move(width-20,200);await page.mouse.down();await page.mouse.move(width-35,250,{steps:4});await page.mouse.up();
    assert.notEqual(await page.locator('#world').getAttribute('style'),before);
    await page.click('#fit');
    const press=selector=>mobile?page.tap(selector):page.click(selector);
    await press('#demo-try');
    await page.waitForFunction(()=>!document.getElementById('read-fork').disabled);
    assert.equal(await page.evaluate(()=>getSelection().toString()),quote);
    await snap('reader');
    await press('#read-fork');
    await page.waitForSelector('#fork-dialog[open]');
    assert.equal(await page.textContent('#fork-quote'),quote);
    await snap('fork');
    await press('#fork-create');
    await page.waitForSelector('#detail:not([hidden])');
    await snap('detail');
    assert.equal(await page.locator('.card').count(),6);
    assert.equal(await link.isVisible(),true);
    assert.match(await link.textContent(),lang==='en'?/Star or download/:/收藏或下载/);
    assert.equal(await link.getAttribute('href'),'https://github.com/Magician026/BranchView');
    assert(await page.locator('#demo-banner').evaluate(el=>el.scrollWidth<=el.clientWidth));
    assert.equal(await page.locator('#detail .quote').first().textContent(),quote);
    await press('#read-node');
    await page.waitForSelector('#messages .passage');
    assert.equal(await page.locator('.passage').count(),6);
    assert((await page.locator('.passage').last().textContent()).endsWith(quote));
    await press('#read-close');
    await press('#demo-reset');
    await page.waitForFunction(()=>document.querySelectorAll('.card').length===5);
    assert.equal(await link.textContent(),'GitHub ↗');
    assert.deepEqual(issues,[]);
    console.log(lang,mobile?'phone':'desktop','OK');
  }catch(e){await snap('failed'); console.error(issues);throw e;}
  finally{await page.close();}
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||chromium.executablePath()});
  try{await Promise.all(['en','zh'].flatMap(lang=>[true,false].map(m=>exercise(browser,lang,m))))}
  finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
