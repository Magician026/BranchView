// Exercise only the app's UI, with an in-memory native bridge and fake models.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || chromium.executablePath()});
  try {
    const page=await browser.newPage({locale:'en-US', viewport:{width:960,height:640}});
    page.setDefaultTimeout(5000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.addInitScript(()=>{
      window.branchLanguage='en';
      const rows=[{id:'a',title:'已暂停 · BranchView',project:'全部项目',projectId:'p',first:'主线',status:'root',created:1,updated:2,count:1},
                  {id:'b',parent:'a',title:'最近分支',project:'全部项目',projectId:'p',fork:'跟随系统',forkTurn:1,status:'keep',created:3,updated:4,count:1}];
      let naming={provider:'ollama',endpoint:'http://127.0.0.1:11434',model:'',language:'auto'},enabled=false;
      window.calls=[];
      window.webkit={messageHandlers:{bridge:{postMessage({id,method,params}){
        calls.push({method,params});
        const reply=result=>queueMicrotask(()=>window.receiveNative({id,result}));
        if(method==='models'){
          if(params.provider==='ollama')return setTimeout(()=>reply(['late-model']),270);
          return reply(['mlx-small','mlx-medium']);
        }
        if(method==='language')return reply(params.mode);
        if(method==='automatic'){
          if(params.model)naming={...params};
          enabled=params.enabled;
        }
        reply({rows,enabled,naming,checked:5,version:[1]});
      }}}};
    });
    await page.goto(pathToFileURL(path.resolve(__dirname,'../web/index.html')).href);
    await page.waitForSelector('.card.main');
    assert.equal(await page.innerText('#heading h1'),'已暂停 · BranchView');
    await page.click('[data-language-mode="zh"]');
    await page.click('[data-language-mode="en"]');
    assert.equal(await page.innerText('.card.main b'),'已暂停 · BranchView');
    assert.equal(await page.innerText('.card:not(.main) b'),'最近分支');
    assert.match(await page.innerText('.card:not(.main) .kicker'),/From turn 1/);
    await page.click('#history');
    assert.equal(await page.getAttribute('.switch','aria-checked'),'false');
    await page.selectOption('#naming-provider','openai');
    await page.fill('#naming-endpoint','http://localhost:8080/v1');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(340);
    await page.selectOption('#naming-model','mlx-small');
    await page.selectOption('#naming-language','en');
    await page.click('#save-naming');
    await page.waitForFunction(()=>document.querySelector('#naming-model').value==='mlx-small');
    const changes=()=>page.evaluate(()=>calls.filter(x=>x.method==='automatic').map(x=>x.params));
    assert.deepEqual((await changes())[0],{enabled:false,provider:'openai',model:'mlx-small',language:'en',endpoint:'http://localhost:8080/v1'});
    await page.click('.switch');
    await page.waitForSelector('.switch[aria-checked=true]');
    await page.selectOption('#naming-model','mlx-medium');
    await page.click('#save-naming');
    assert.equal((await changes()).at(-1).model,'mlx-medium');
    assert.equal((await changes()).at(-1).enabled,true);
    await page.fill('#naming-endpoint','');
    await page.click('.switch');
    assert.deepEqual((await changes()).at(-1),{enabled:false});
    assert.deepEqual(errors,[]);
    console.log('PASS: UI language, literal user content, model races, opt-in, update and disable');
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
