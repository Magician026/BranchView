/*
 * Browser-only smoke test for the BranchView web shell.
 *
 * Usage:
 *   NODE_PATH=work/ui-tools/node_modules \
 *   CHROME_PATH=".../Google Chrome for Testing.app/.../Chrome for Testing" \
 *   node tests/ui-smoke.cjs
 *
 * The native bridge is mocked. No Codex files or user conversations are read.
 */
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright-core');

const rootDir = path.resolve(__dirname, '..');
const chromePath = process.env.CHROME_PATH || chromium.executablePath();
const previewDir = process.env.PREVIEW_DIR ? path.resolve(process.env.PREVIEW_DIR) : null;
const now = Math.floor(Date.now() / 1000);
let activeBrowser = null;

function row(id, parent, title, first, fork, days, extra = {}) {
  return {
    id, parent, title, created: now - days * 86400, updated: now - days * 86400,
    archived: false, project: '城市与建筑', projectId:'city-guide', projectPosition:1, forkRole: parent ? 'user' : '',
    forkTurn: parent ? Math.max(1,16-days) : 0, forkConfidence: parent ? 'exact' : '',
    count: parent ? 3 : 12, active: false, first, last: first, fork,
    status: parent ? 'keep' : 'root', ...extra,
  };
}

function sampleRows() {
  const rows = [
    row('city', null, '城市漫游指南', '为第一次来访的朋友设计一条半日路线，串起河岸、书店和旧车站。', '', 16),
    row('map', 'city', '地图 · 标出步行节点', '先把河岸、书店和旧车站放到一张步行地图上。', '从河岸出发，沿林荫道走到旧车站。', 12, { count: 6, status: 'auto', summary: '把河岸、书店和旧车站整理成一条可步行路线。', original: '城市漫游指南 (2)' }),
    row('map-legend', 'map', '地图 · 统一图例', '地图上的颜色需要同时服务于打印和手机屏幕。', '用三种颜色区分水岸、街区和停留点。', 8),
    row('route', 'city', '路线 · 控制步行节奏', '午后阳光很强，路线中间需要一个有座位的停留点。', '从老城步行到书店要多久？', 10),
    row('layout-print', 'layout', '印刷版 · 适配折页', '改成一张双面印刷的口袋地图。', '折叠后也要看得见下一站。', 1, {forkTurn:12, updated:now}),
    row('layout', 'city', '排版 · 做成一页清单', '最后想把路线压缩成一张可以随手保存的清单。', '手机上第一眼要看到距离、时间和下一站。', 7, { status: 'auto', summary: '将路线压缩为一张方便保存的移动端清单。', original: '城市漫游指南 (3)' }),
  ];
  const side = [
    ['整理建筑摄影作品集', '按光线和空间关系重新编排建筑摄影作品。'],
    ['学期项目答辩', '把项目动机、实验结果和局限压缩成答辩提纲。'],
    ['对比两种推荐算法', '在相同离线数据上比较召回率与排序质量。'],
    ['博物馆导览设计', '为亲子访客设计一条有停留点的展览路线。'],
    ['实验室设备清单', '核对下周实验需要携带和预约的设备。'],
    ['英文摘要修改', '把研究问题、方法和主要结论改成清晰的英文摘要。'],
    ['周末菜谱安排', '在有限备菜时间里安排三道菜的先后顺序。'],
    ['年度阅读计划', '根据主题和可投入时间安排每月阅读目标。'],
    ['家庭收纳动线', '让玄关、书桌和储物柜之间的取用更顺手。'],
  ];
  const branchCounts = [3, 2, 6, 4, 1, 3, 2, 13, 5];
  side.forEach(([title, first], i) => {
    const rootId = `side-${i}`;
    const rootDays = 1 + i*2 + branchCounts[i];
    rows.push(row(rootId, null, title, first, '', rootDays));
    for (let j = 0; j < branchCounts[i]; j++) {
      const id = `${rootId}-branch-${j}`;
      const branch = row(id, rootId, `${title} · 分支 ${j + 1}`, `继续核对${title}的第 ${j + 1} 个问题。`, `从“${first.slice(0, 16)}”开始，先确认这一步的依据。`, rootDays - 1 - j, j === 0 && i % 3 === 0 ? { status: 'auto', summary: `围绕${title}核对这一阶段最关键的依据。`, original: `${title} (2)` } : {});
      rows.push(branch);
    }
  });
  for(const item of rows){
    const i=Number(item.id.match(/^side-(\d+)/)?.[1]);
    if([1,2,4,5].includes(i))Object.assign(item,{project:'研究笔记',projectId:'lab',projectPosition:2});
    if([6,7].includes(i))Object.assign(item,{project:'生活清单',projectId:'life',projectPosition:3});
    if(i===8)Object.assign(item,{project:'',projectId:'',projectPosition:999});
  }
  rows.push(row('solo',null,'试做手绘路牌','先画一张方向指示牌。','',4));
  return rows;
}

async function main() {
  assert(fs.existsSync(chromePath), `Chrome for Testing not found at ${chromePath}`);
  const browser = await chromium.launch({ executablePath: chromePath, headless: true });
  activeBrowser = browser;
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, colorScheme: 'light' });
  const page = await context.newPage();
  const rows = sampleRows();
  await page.addInitScript(({ rows }) => {
    const saved = localStorage.getItem('branchview-theme') || 'system';
    window.__branchViewSmoke = { rows, calls: [], theme: saved };
    window.branchTheme = saved;
    window.webkit = { messageHandlers: { bridge: { postMessage(request) {
      window.__branchViewSmoke.calls.push(request);
      const { id, method, params = {} } = request;
      if (method === 'theme') {
        window.__branchViewSmoke.theme = params.mode;
        window.branchTheme = params.mode;
        document.documentElement.dataset.theme = params.mode;
        localStorage.setItem('branchview-theme', params.mode);
        queueMicrotask(() => window.receiveNative({ id, result: params.mode }));
        return;
      }
      if (method === 'search') {
        const term = String(params.term || '').toLowerCase();
        const found = rows.filter((item) => Object.values(item).some((value) => String(value).toLowerCase().includes(term))).map((item) => item.id);
        queueMicrotask(() => window.receiveNative({ id, result: found }));
        return;
      }
      if(method==='transcript'){
        const turns=[
          ['为第一次来访的朋友安排一条老城漫步路线，有半天时间。','我会从河岸出发，先穿过老街，最后走到旧车站。沿途可以把书店作为休息点。'],
          ['从河岸走到书店，大概要留多久？','河岸到书店大约步行 25 分钟。如果中途在桥边停留拍照，建议预留 40 分钟。'],
          ['地图上怎么区分路线和停留点？','用一条深绿实线表示步行路线，浅蓝色标注水岸。停留点用带编号的圆点，放在路线的外侧。'],
          ['如果中午开始下雨，应该在哪里调整路线？','先在书店避雨，再沿有顶的骑楼走到车站。可以把河岸段挪到返程。'],
          ['能否在地图旁加个简洁的图例？','建议只保留三个符号，分别代表步行、停留和室内空间。'],
          ['怎么标出步行方向？','先核对 🗺️ C++ & #路线，然后继续。<img src=x onerror=alert(1)>'],
          ['哪里适合拍一张全景？','回复中'],
        ];
        const result=turns.flatMap((pair,k)=>pair.map((text,j)=>({
          id:'message-'+k+'-'+j,turn:k+1,turnId:'turn-'+k,owner:k<2?'city':params.id,
          inherited:k<2&&params.id!=='city',role:j?'assistant':'user',text,status:k===6?'inProgress':'completed',
        })));
        queueMicrotask(()=>window.receiveNative({id,result}));return;
      }
      if(method==='fork'||method==='forkAt'){
        const choice=params.selection;
        const parent=rows.find(n=>n.id===(choice?.owner||params.id));
        const child={...parent,id:(choice?'quoted-':'created-')+parent.id,parent:parent.id,title:parent.title+' (2)',first:'',last:'',status:'waiting',count:0,fork:parent.first,quote:choice?.quote,quoteTurn:choice?.turn};
        rows.push(child);
        const snapshot={rows,checked:Math.floor(Date.now()/1000),enabled:true,version:[2]};
        setTimeout(()=>window.receiveNative({id,result:{id:child.id,opened:true,warning:'',snapshot}}),80);
        return;
      }
      if (method === 'open' || method === 'refresh' || method === 'automatic' || method === 'restore' || method === 'retry') {
        queueMicrotask(() => window.receiveNative({ id, result: { rows, checked: Math.floor(Date.now() / 1000), enabled: true, version: [1] } }));
        return;
      }
      if (method === 'text') {
        const item = rows.find((value) => value.id === params.id);
        queueMicrotask(() => window.receiveNative({ id, result: { fork: item?.fork || '', first: item?.first || '', last: item?.last || '' } }));
        return;
      }
      queueMicrotask(() => window.receiveNative({ id, result: { rows, checked: Math.floor(Date.now() / 1000), enabled: true, version: [1] } }));
    } } } };
  }, { rows });

  await page.goto(`file://${path.join(rootDir, 'web/index.html')}`);
  await page.waitForSelector('.card');
  await page.waitForTimeout(180);
  await page.locator('.item').filter({ hasText: '城市漫游指南' }).click();
  await page.waitForTimeout(40);
  assert.equal(await page.locator('.card').count(), 6, 'city tree should render six cards');
  assert.equal(await page.locator('.item').count(), 10, 'sidebar should render ten main conversations');
  assert.deepEqual(await page.locator('[data-group] b').allTextContents(),['城市与建筑','研究笔记','生活清单','未归入项目']);
  await page.locator('[data-group="lab"]').click();
  assert.equal(await page.locator('.item').count(),6);
  await page.fill('#search','推荐算法');
  assert.equal(await page.locator('.item').count(),7,'search also looks in collapsed groups');
  await page.keyboard.press('Escape');
  await page.locator('[data-group="lab"]').click();
  await page.selectOption('#project','lab');
  assert.equal(await page.locator('.item').count(),4);
  assert.match(await page.locator('#heading').innerText(),/研究笔记/);
  await page.fill('#search','河岸');
  assert.equal(await page.locator('.item').count(),0);
  await page.fill('#search','');
  await page.selectOption('#project','');
  assert.equal(await page.locator('.item').count(),1);
  await page.selectOption('#project','*');
  await page.locator('.item[data-id="city"]').click();

  // Theme controls are intentionally checked by semantic data attributes so this
  // script stays valid when the visual control is redesigned.
  const themeControls = page.locator('[data-mode]');
  assert.equal(await themeControls.count(), 3, 'light, dark and system controls should be present');
  await page.locator('[data-mode="dark"]').click();
  await page.waitForTimeout(80);
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
  const languageControls = page.locator('[data-language-mode]');
  assert.equal(await languageControls.count(), 3, 'system, Chinese and English language controls should be present');
  await page.locator('[data-language-mode="en"]').click();
  await page.waitForTimeout(50);
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  assert.equal(await page.locator('#search').getAttribute('placeholder'), 'Search chats or projects');
  assert.match(await page.locator('#scope').innerText(), /With branches/);
  await page.locator('[data-language-mode="zh"]').click();
  await page.waitForTimeout(50);
  assert.equal(await page.locator('html').getAttribute('lang'), 'zh-CN');
  assert.equal(await page.locator('#search').getAttribute('placeholder'), '搜索标题、原话或项目');
  assert.equal(await page.evaluate(() => window.branchTheme), 'dark');
  await page.locator('[data-mode="system"]').click();
  await page.waitForTimeout(80);
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'system');
  assert.equal(await page.evaluate(() => localStorage.getItem('branchview-theme')), 'system');
  await page.locator('[data-mode="light"]').click();
  await page.waitForTimeout(80);
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
  assert((await page.evaluate(() => window.__branchViewSmoke.calls)).some((request) => request.method === 'theme'), 'theme RPC should be used');
  await page.locator('[data-mode="dark"]').click();
  await page.waitForTimeout(50);
  await page.evaluate(() => window.setAppearanceFromNative('system'));
  assert.equal(await page.locator('html').getAttribute('data-palette'), 'light');
  const bg = () => page.locator('#viewport').evaluate(el=>getComputedStyle(el).backgroundColor);
  const light = await bg();
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.waitForSelector('html[data-palette="dark"]');
  assert.notEqual(await bg(),light);
  await page.emulateMedia({ colorScheme: 'light' });
  await page.waitForSelector('html[data-palette="light"]');
  assert.equal(await bg(),light);
  await page.evaluate(() => window.setAppearanceFromNative('dark'));
  assert.notEqual(await bg(),light);
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark', 'native menu should set dark mode');
  await page.reload();
  await page.waitForSelector('.card');
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark', 'theme should survive reload');
  await page.locator('[data-mode="light"]').click();
  await page.waitForTimeout(50);
  await page.locator('.item').filter({ hasText: '城市漫游指南' }).click();
  await page.waitForTimeout(40);

  await page.fill('#search', '河岸');
  await page.waitForTimeout(140);
  assert(await page.locator('.item').count() >= 1, 'search should find a branch by its fork text');
  await page.fill('#search', '');
  await page.waitForTimeout(60);
  await page.locator('.card[data-id="route"]').click();
  await page.waitForSelector('#detail h2');
  assert.match(await page.locator('#detail h2').innerText(), /路线/);
  assert.match(await page.locator('#detail').innerText(), /分支里的第一句|分叉/);
  await page.locator('#fork-node').click();
  assert.match(await page.locator('#fork-dialog').innerText(),/控制步行节奏/);
  await page.locator('#fork-cancel').click();
  assert.equal(await page.evaluate(()=>window.__branchViewSmoke.calls.filter(c=>c.method==='fork').length),0);
  await page.locator('#detail [aria-label="关闭详情"]').click();
  assert.equal(await page.locator('#detail').isHidden(), true, 'detail should close before the overview capture');
  await page.locator('.card[data-id="map"]').hover();
  assert(await page.locator('.card[data-id="map"].trace').count() === 1, 'hover should trace the selected lineage');
  await page.mouse.move(1190, 740);
  await page.waitForTimeout(400);
  await page.locator('#history').click();
  await page.waitForSelector('#log[open]');
  assert.match(await page.locator('#log-body').innerText(), /自动命名/);
  await page.keyboard.press('Escape');
  const beforeZoom = await page.locator('#percent').innerText();
  await page.locator('#plus').click();
  assert.notEqual(await page.locator('#percent').innerText(), beforeZoom, 'zoom should change relatively');
  await page.locator('#fit').click();
  assert.equal(await page.locator('#percent').innerText(), beforeZoom, 'fit should return to the initial framing');
  await page.locator('#panel').click();
  assert.equal(await page.locator('#rail').isHidden(), true, 'sidebar should collapse');
  await page.locator('#panel').click();
  assert.equal(await page.locator('#rail').isHidden(), false, 'sidebar should reopen');

  page.setDefaultTimeout(5500);
  const out = previewDir || path.join(rootDir, '..', '..', 'work', 'ui-smoke');
  const selectText=async (position,text)=>{
    await page.locator('[data-entry="'+position+'"]').evaluate((block,text)=>{
      const node=block.firstChild,start=node.nodeValue.indexOf(text);
      const range=document.createRange();
      range.setStart(node,start);range.setEnd(node,start+text.length);
      const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
    },text);
    await page.waitForSelector('#read-fork:enabled',{timeout:3000});
  };
  await page.locator('#read-root').click();
  await page.waitForSelector('#reader[open] .passage');
  assert.equal(await page.locator('.passage').count(),14);
  assert.equal(await page.locator('.passage img').count(),0,'treat all message text as data');
  await page.fill('#find-text','C++ &');
  await page.waitForSelector('.passage mark.current-hit');
  assert.equal(await page.locator('.current-hit').innerText(),'C++ &');
  await page.fill('#find-text','');
  await page.waitForSelector('.passage mark',{state:'detached'});
  await page.locator('[data-cite="13"]').evaluate(b=>b.click());
  assert(await page.locator('#read-fork').isDisabled());
  await page.locator('#read-close').click();
  if (process.env.PREVIEW_DIR || process.env.WRITE_PREVIEWS === '1') {
    fs.mkdirSync(out, { recursive: true });
    await page.mouse.move(1190, 740);
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(out, 'light.png'), fullPage: true });
    await page.locator('[data-mode="dark"]').click();
    await page.mouse.move(1190, 740);
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(out, 'dark.png'), fullPage: true });
    await page.locator('.card[data-id="map"]').click();
    await page.waitForSelector('#detail h2');
    await page.screenshot({ path: path.join(out, 'inspector.png'), fullPage: true });
    await page.locator('#read-node').click();
    await page.locator('#turns [data-turn="0"]').click();
    await selectText(3,'如果中途在桥边停留拍照，建议预留 40 分钟。');
    await page.mouse.move(1190,740);
    await page.waitForTimeout(220);
    await page.screenshot({path:path.join(out,'conversation.png'),fullPage:true});
    await page.locator('#read-fork').click();
    assert.match(await page.locator('#fork-project').innerText(),/原话所属/);
    assert.match(await page.locator('#fork-heading').innerText(),/第 2 轮/);
    await page.locator('#fork-cancel').click();
    await page.locator('#read-close').click();
  }
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:940, height:620});
  await page.locator('.item').filter({hasText:'年度阅读计划'}).click();
  assert.equal(await page.locator('.card').count(),14);
  await page.locator('#fit').click();
  const box=await page.locator('#viewport').boundingBox();
  for(const card of await page.locator('.card').all()){
    const rect=await card.boundingBox();
    assert(rect.x>=box.x-1 && rect.y>=box.y-1 && rect.x+rect.width<=box.x+box.width+1 &&
           rect.y+rect.height<=box.y+box.height+1,'large trees must fit in a small window');
  }
  const largeTreeCards = await page.locator('.card').count();
  const themeCalls = await page.evaluate(() => window.__branchViewSmoke.calls.filter((request) => request.method === 'theme'));
  await page.locator('[data-scope="all"]').click();
  await page.selectOption('#project','city-guide');
  await page.locator('.item[data-id="solo"]').click();
  await page.locator('#fork-node').click();
  await page.locator('#fork-create').evaluate(b=>{b.click();b.click();});
  await page.waitForSelector('.card.selected[data-id="created-solo"]',{timeout:4000});
  assert.equal(await page.locator('.card').count(),2);
  assert.deepEqual(await page.evaluate(()=>window.__branchViewSmoke.calls.filter(c=>c.method==='fork').map(c=>c.params.id)),['solo']);
  await page.locator('[data-scope="trees"]').click();
  assert.equal(await page.locator('.item[data-id="solo"]').count(),1);
  await page.locator('#fork-node').click();
  await page.locator('#fork-create').click();
  await page.waitForSelector('.card.selected[data-id="created-created-solo"]',{timeout:4000});
  assert.equal(await page.locator('.card').count(),3);
  await page.evaluate(()=>{
    const {rows}=window.__branchViewSmoke;
    const moved=rows.find(r=>r.id==='created-solo');
    Object.assign(moved,{projectId:'lab',projectPosition:2,project:'研究笔记',active:true});
    update({rows,enabled:true,version:[3],checked:1},true);
  });
  await page.selectOption('#project','lab');
  await page.locator('.item[data-id="created-solo"]').click();
  assert.equal(await page.locator('.card').count(),3,'project filter must preserve ancestry');
  assert(await page.locator('#fork-node').isDisabled(),'avoid forking a running thread');
  await page.locator('#read-node').click();
  await page.locator('#read-end').click();
  await selectText(11,'C++ & #路线');
  await page.locator('#read-fork').click();
  assert.equal(await page.locator('#fork-quote').textContent(),'C++ & #路线');
  await page.locator('#fork-create').evaluate(b=>{b.click();b.click();});
  await page.waitForSelector('#reader',{state:'hidden',timeout:3000});
  assert.equal(await page.locator('#detail .quote').first().innerText(),'C++ & #路线');
  const anchors=await page.evaluate(()=>window.__branchViewSmoke.calls.filter(c=>c.method==='forkAt'));
  assert.equal(anchors.length,1);
  assert.equal(anchors[0].params.selection.turnId,'turn-5');
  assert.equal(anchors[0].params.selection.start,Array.from('先核对 🗺️ ').length);
  assert.equal(anchors[0].params.selection.quote,'C++ & #路线');
  await page.evaluate(()=>update({rows:[],enabled:true,version:[4,0,'',1],checked:1},true));
  assert.equal(await page.locator('#empty b').innerText(),'还没有本机会话');
  console.log(JSON.stringify({ok:true,largeTreeCards,sidebar:10,themeCalls:themeCalls.length,previewDir:out}));
  await browser.close();
  activeBrowser = null;
}

main().catch((error) => {
  console.error(error.stack || error);
  if (activeBrowser) activeBrowser.close().catch(() => {});
  process.exitCode = 1;
});
