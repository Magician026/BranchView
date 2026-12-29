'use strict';
const $ = id => document.getElementById(id);
const paths = {
  screen:'M4 4h16q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V6q0-2 2-2M12 17v4M8 21h8',
  sun:'M7.5 12a4.5 4.5 0 1 0 9 0 4.5 4.5 0 1 0-9 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
  moon:'M21 14.5A9 9 0 0 1 9.5 3a9.2 9.2 0 1 0 11.5 11.5Z',
  graph:'M3 9h6v6H3zM15 3h6v6h-6zM15 15h6v6h-6zM9 12h3M12 6v12M12 6h3m-3 12h3',
  folder:'M2 7V5a2 2 0 0 1 2-2h5l3 3h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2ZM2 9h20',
  move:'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3M19 9l3 3-3 3',
  layers:'m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5',
  bubble:'M4 4h16q2 0 2 2v9q0 2-2 2h-9l-6 4v-4H4q-2 0-2-2V6q0-2 2-2Z',
  arrow:'M4 12h16m-6-6 6 6-6 6',
  check:'m5 12 4 4L19 6',
  refresh:'M20 5v5h-5 M20 10a8 8 0 1 0-1.4 6.5',
  branch:'M6 8v9 M6 14c0-5 11 1 11-6 M3.5 5.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M14.5 5.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M3.5 19a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
  chevron:'m9 6 6 6-6 6', search:'M3 10.5a7.5 7.5 0 1 0 15 0a7.5 7.5 0 1 0-15 0M16 16l5 5',
  panel:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16',
  spark:'M10 3c1.1 6.8 1.5 7.3 8 9-6.5 1.6-6.9 2.3-8 9-1.2-6.7-1.6-7.4-8-9 6.4-1.7 6.8-2.2 8-9ZM19 2v6m-3-3h6',
  target:'M4 12a8 8 0 1 0 16 0a8 8 0 1 0-16 0M12 2v4m0 12v4M2 12h4m12 0h4M10 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
  open:'M14 4h6v6m0-6L10 14M10 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-4',
  minus:'M5 12h14',plus:'M5 12h14M12 5v14',fit:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  layout:'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
  close:'m6 6 12 12M6 18 18 6',sort:'M6 4v16l-3-3m3 3 3-3m4-11h8m-8 5h6m-6 5h3',
  turn:'M5 4v7q0 4 4 4h10m-5-5 5 5-5 5', clock:'M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 7v5l3 2',
  undo:'M4 5v6h6M4 11c3-7 16-7 16 2a7 7 0 0 1-7 7',
};
function icon(k,n=17) {
  return '<svg width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
}
document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));
const ui = key => window.i18n?.text(key) ?? key;
let serviceErrors={};
const serviceText=(value,code)=>serviceErrors[code]?.[i18n.language]||
  (i18n.language==='en'?(Object.values(serviceErrors).find(pair=>pair.zh===value)?.en||
    String(value||'').split(' ').map(part=>serviceCopy[part]||part).join(' ')):value);
const updatedLabel=ts=>i18n.language==='zh'?relativeDate(ts)+' 更新':'Updated '+relativeDate(ts).replace(/^(Today|Yesterday)$/,s=>s.toLowerCase());
const esc = s=> String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const norm = s=> String(s??'').replace(/\s+/g,' ').trim();
const $btn=(name,label,cls='icon')=>'<button class="'+cls+'" aria-label="'+label+'" title="'+label+'">'+icon(name)+'</button>';
function date(ts,year=false) {
  return window.i18n?.formatDate(ts,year) || ui('unknownDate');
}
const requests = new Map();
let counter=0, toastTimer;
function message(t){
  $('toast').textContent=t; $('toast').hidden=false; clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>$('toast').hidden=true,3100);
}
function warning(t){$('warning').textContent=t||'';$('warning').hidden=!t;}
window.receiveNative=({id,result,error})=>{
  if (id==null){warning(serviceText(error));return;}
  const waiter=requests.get(id); if(!waiter) return;
  requests.delete(id);clearTimeout(waiter.timer);
  if(error)waiter.reject(new Error(serviceText(error)));else waiter.resolve(result);
};
function rpc(method,params={}){
  return new Promise((resolve,reject)=>{
    const id=++counter;
    const bridge=window.branchDemoBridge||window.webkit?.messageHandlers?.bridge;
    if(!bridge)return reject(new Error(ui('appOnly')));
    const timer=setTimeout(()=>{
      requests.delete(id);
      reject(new Error((method==='fork'||method==='forkAt')?(i18n.language==='zh'?'创建结果尚未确认，请先刷新检查，避免重复创建。':'Creation was not confirmed. Refresh before trying again to avoid duplicates.'):(i18n.language==='zh'?'等待本机服务超时，请刷新检查。':'The local service timed out. Refresh and try again.')));
    },method==='fork'||method==='forkAt'?36000:20000);
    requests.set(id,{resolve,reject,timer});
    bridge.postMessage({id,method,params});
  });
}
// The native menu and the segmented control share a single saved preference.
const systemAppearance = window.matchMedia('(prefers-color-scheme: dark)');
const modes = ['system', 'light', 'dark'];
function setAppearance(mode){
  const setting = modes.includes(mode) ? mode : 'system';
  window.branchTheme = setting;
  const doc = document.documentElement;
  doc.dataset.theme = setting;
  doc.dataset.palette = setting === 'system' ? (systemAppearance.matches ? 'dark' : 'light') : setting;
  document.querySelectorAll('[data-mode]').forEach(button=>{
    button.setAttribute('aria-pressed', String(button.dataset.mode === setting));
  });
}
window.setAppearanceFromNative = setAppearance;
setAppearance(window.branchTheme);
systemAppearance.addEventListener('change',()=>setAppearance(window.branchTheme));
$('appearance').addEventListener('click',async event=>{
  const mode=event.target.closest('[data-mode]')?.dataset.mode;
  if(!mode||mode===window.branchTheme)return;
  const previous=window.branchTheme;
  setAppearance(mode);
  try{await rpc('theme',{mode});}
  catch(error){if(window.branchTheme===mode)setAppearance(previous);message(error.message);}
});
$('language').addEventListener('click',async event=>{
  const mode=event.target.closest('[data-language-mode]')?.dataset.languageMode;
  if(!mode||mode===window.branchLanguage)return;
  window.setLanguageFromNative(mode);
  try{await rpc('language',{mode});}catch(error){message(error.message);}
});

window.setLanguageFromNative=mode=>{
  if(mode===window.branchLanguage)return;
  window.branchLanguage=mode;
  i18n.resolve(mode);
  if(!window.branchDemo)try{localStorage.setItem('branchview-language',mode);}catch{}
  i18n.apply();
  rows.forEach(n=>n.title=resolvePlaceholder(n));
  renderActivity();renderList();renderTop();renderDetail();paint(false);
  if($('log').open)history();
  if($('fork-dialog').open&&forkRequest)confirmFork(nodes.get(forkRequest.id),forkRequest.selection);
  else if(window.reading?.node)openConversation(window.reading.node,true);
};

let version=null, enabled=false, namingConfig={provider:'ollama',endpoint:'http://127.0.0.1:11434',model:'',language:'auto'}, rows=[], nodes=new Map(), roots=[], root=null, selected=null;
let sortBySize=false, vertical=null, loading=false, undoId=null, lastRefresh=0, signature='';
const vp=$('viewport');
let W=252, H=140, compactMode=false;
let bounds={w:1,h:1}, pan={x:0,y:0,z:1}, drag=null;
const family = node=>node?.root?.all??[];
const recent = arr=>[...arr].sort((a,b)=>b.updated-a.updated||b.created-a.created);
const stamp = n=>i18n.language==='en'&&(n.quoteTurn||n.forkTurn)?(n.quoteTurn?'Quote · Turn ':'From turn ')+(n.quoteTurn||n.forkTurn):n.quoteTurn?ui('turn')+' '+n.quoteTurn+ui('quoted'):n.forkTurn?ui('turn')+' '+n.forkTurn+ui('forked'):n.fork?ui('shared'):ui('forkPoint');
function relativeDate(ts){
  const d=new Date(ts*1000), today=new Date();
  const days=Math.round((Date.UTC(today.getFullYear(),today.getMonth(),today.getDate())-
    Date.UTC(d.getFullYear(),d.getMonth(),d.getDate()))/86400000);
  if(days===0)return ui('today');
  if(days===1)return ui('yesterday');
  return date(ts);
}
function resolvePlaceholder(n){
  if(n.missing)return i18n.language==='zh'?'原主线不可用':'Source thread unavailable';
  if(n.untitled)return i18n.language==='zh'?'未命名对话':'Untitled conversation';
  return n.title;
}
function tree(data){
  nodes=new Map(data.map(n=>[n.id,{...n,title:resolvePlaceholder(n),kids:[]}]));
  rows=[...nodes.values()];roots=[];
  for(const n of rows) {
    const p=nodes.get(n.parent);
    if(p&&p!==n)p.kids.push(n);else roots.push(n);
  }
  function attach(n,r,depth=0,lane=-1){
    if(n.root)return;
    n.root=r; n.depth=depth; n.lane=lane; r.all.push(n);
    r.time=Math.max(r.time,n.updated);
    r.levels=Math.max(r.levels,depth+1);
    n.kids.sort((a,b)=>a.created-b.created);
    // Keep descendants on the same color as their first branch.
    n.kids.forEach((child,i)=>attach(child,r,depth+1,depth===0?i%5:lane));
  }
  for(const r of roots){r.all=[];r.time=0;r.levels=1;attach(r,r);}
  roots.sort((a,b)=>b.time-a.time);
}
let matches=new Set(),searchSeq=0,scope='trees',project='*',pendingChild=null;
const collapsed=new Set(), expanded=new Set();
const projectKey=n=>n.projectId||'';
const projectLabel=n=>n.project||ui('unassigned');
const inScope=n=>scope==='all'||n.root?.all.length>1;
const isVisible=n=>n && inScope(n) && (project==='*'||n.root.all.some(m=>projectKey(m)===project));
const firstVisible=()=>roots.find(isVisible)||null;
const groupClosed=key=>collapsed.has(key)||(scope==='all'&&!expanded.has(key));
function expandGroup(key){collapsed.delete(key);expanded.add(key);}
function reveal(n){
  if(!n)return;
  if(!inScope(n))scope='all';
  if(!isVisible(n))project='*';
  expandGroup(projectKey(n));
  expandGroup(projectKey(n.root));
}
function revealCurrent(){
  $('families').querySelector('.chosen')?.scrollIntoView({block:'nearest'});
}
async function searchAll(){
  const seq=++searchSeq;
  const term=$('search').value.trim().toLowerCase();
  matches=new Set();
  if(!term)reveal(selected||root);
  $('families').scrollTop=0;renderList();
  if(!term){revealCurrent();return;}
  try{
    const found=await rpc('search',{term});
    if(seq===searchSeq&&Array.isArray(found)){
      matches=new Set(found);renderList();
    }
  }catch(e){message(e.message);}
}
function renderItem(n,term,key){
  const r=n.root;
  const link=n!==r;
  const active=term?n===selected:r===root && (project!=='*'||key===projectKey(selected||root));
  const info=link?ui('from')+' '+r.title:updatedLabel(r.time);
  const total=term||link||r.all.length<2?'':String(r.all.length-1);
  const glyph=link?'turn':r.all.length>1?'branch':'bubble';
  return '<button class="item '+(active?'chosen':'')+'" data-id="'+esc(n.id)+'" title="'+esc(n.title+' · '+info)+'" '+(active?'aria-current="true"':'')+'><span class="glyph">'+icon(glyph,15)+'</span><span class="copy"><b>'+esc(n.title)+'</b>'+(term||link?'<small>'+esc(info)+'</small>':'')+'</span><span class="count" title="'+ui('branchCount')+'">'+total+'</span></button>';
}
function renderList(){
  const term=$('search').value.trim().toLowerCase();
  const groups=new Map();
  for(const n of rows){
    if(!n.root||!inScope(n))continue;
    const key=projectKey(n);
    if(!groups.has(key))groups.set(key,{key,name:projectLabel(n),position:n.projectPosition??0,trees:new Map(),hits:[]});
    const g=groups.get(key);
    // Keep the diagram intact across projects. A moved branch is also a
    // shortcut back to its complete tree from the destination project.
    const old=g.trees.get(n.root);
    if(!old||n===n.root||(old!==n.root&&n.updated>old.updated))g.trees.set(n.root,n);
    if(term&&(matches.has(n.id)||[n.title,n.original,n.summary,g.name,n.first,n.last,n.fork,n.quote].some(v=>v?.toLowerCase().includes(term))))g.hits.push(n);
  }
  const ordered=[...groups.values()].sort((a,b)=>(!a.key)-(!b.key)||a.position-b.position||a.name.localeCompare(b.name,i18n.language));
  if(!groups.has(project))project='*';
  $('scope').querySelectorAll('button').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.scope===scope)));
  const options='<option value="*">'+esc(ui('allProjects'))+'</option>'+ordered.map(g=>'<option value="'+esc(g.key)+'">'+esc(g.name)+' ('+g.trees.size+')</option>').join('');
  if($('project').innerHTML!==options)$('project').innerHTML=options;
  $('project').value=project;
  $('list-title').textContent=groups.get(project)?.name||ui('allProjects');
  $('sort').hidden=!!term;$('match-count').hidden=!term;
  $('sort').innerHTML=(sortBySize?ui('mostBranches'):ui('recent'))+icon('sort',13);
  let count=0;
  $('families').innerHTML=ordered.map(g=>{
    if(project!=='*'&&project!==g.key)return '';
    const list=term?recent(g.hits):[...g.trees.values()].sort((a,b)=>
      (sortBySize?b.root.all.length-a.root.all.length:0)||b.root.time-a.root.time);
    if(!list.length)return '';
    count+=list.length;
    const foldable=!term&&project==='*';
    const closed=foldable&&groupClosed(g.key);
    const label=icon('chevron',13)+icon(g.key?'folder':'layers',16)+'<b>'+esc(g.name)+'</b><small>'+list.length+'</small>';
    const header=foldable?'<button class="project-head" data-group="'+esc(g.key)+'" aria-expanded="'+!closed+'" title="'+esc(g.name)+'">'+label+'</button>':
      project==='*'?'<div class="project-head">'+label+'</div>':'';
    return '<section class="project-group'+(closed?' folded':'')+'">'+header+(closed?'':'<div class="group-items">'+list.map(n=>renderItem(n,term,g.key)).join('')+'</div>')+'</section>';
  }).join('')||'<div class="no-result">'+(term?(i18n.language==='zh'?'没有相关对话。试试更短的关键词或切换会话范围。':'No matching conversations. Try a shorter search or another scope.'):(i18n.language==='zh'?'暂无会话':'No conversations yet.'))+'</div>';
  $('match-count').textContent=count+(i18n.language==='zh'?' 条结果':' results');
}
function switchList(){
  if(!isVisible(root))choose(firstVisible());
  else renderList();
  $('families').scrollTop=0;
}
$('scope').onclick=e=>{
  const target=e.target.closest('[data-scope]')?.dataset.scope;
  if(!target||target===scope)return;
  scope=target;
  if(!roots.some(isVisible))project='*';
  reveal(isVisible(root)?root:firstVisible());
  switchList();
};
$('project').onchange=()=>{
  project=$('project').value;
  switchList();
};
function renderTop(){
  $('read-root').hidden=!!selected;
  $('read-root').disabled=!root||!!root.missing;
  $('open-root').disabled=!root||!!root.missing;
  $('recent').disabled=!root||root.all.length<2;
  $('empty').hidden=!!root;
  $('tools').hidden=!root;document.querySelector('.hint').hidden=!root;document.querySelector('.canvas-label').hidden=!root;
  if(!root){
    $('nodes').replaceChildren();$('edges').replaceChildren();
    $('heading').innerHTML='';
    if(rows.length||version?.[3]){
      $('empty').querySelector('b').textContent=rows.length?ui('noBranches'):ui('noThreads');
      $('empty').lastElementChild.textContent=rows.length?(i18n.language==='zh'?'切换到「全部会话」，选一张卡片创建第一条分支。':'Switch to “All conversations” and choose a card to create the first branch.'):(i18n.language==='zh'?'先在 Codex 开始一次对话，回到这里刷新。':'Start a conversation in Codex, then refresh here.');
    }
    return;
  }
  const location=projectLabel(selected||root);
  $('heading').innerHTML='<h1 title="'+esc(root.title)+'">'+esc(root.title)+'</h1><div>'+
    '<span class="location">'+icon('folder',14)+'<b title="'+esc(location)+'">'+esc(location)+'</b></span><i></i>'+
    '<span>'+icon('branch',13)+(root.all.length-1)+(i18n.language==='zh'?' 个分支':root.all.length===2?' branch':' branches')+'</span><i></i><span>'+updatedLabel(root.time)+'</span></div>';
  $('stats').textContent=root.levels+(i18n.language==='zh'?' 层':root.levels===1?' level':' levels');
}
// A quiet contour pattern is clipped to the root; the text is always HTML.
function contours(){
  const lines=Array.from({length:13},(_,i)=>{
    const y=5+i*6;
    return '<path d="M 28 '+(y+80)+' C 93 '+(y+85)+' 68 '+(y+26)+' 122 '+(y+26)+' S 158 '+(y-12)+' 207 '+(y-19)+'"/>';
  });
  return '<svg class="contours" viewBox="0 0 180 115" aria-hidden="true" fill="none">'+lines.join('')+'</svg>';
}
function preview(n){
  if(n.quote)return '“'+norm(n.quote)+'”';
  if(!n.parent) return n.agentSource?ui('agentSource'):norm(n.first)||(n.missing?ui('missingRoot'):ui('noQuestion'));
  if(!n.fork) return norm(n.first)||ui('noSharedQuote');
  const s=norm(n.fork).replace(/\[([^\]]+)\]\([^)]+\)/g,'$1').replace(/\*\*|__|`/g,'');
  const tail=s.split(/(?<=[。！？])\s*/u).filter(x=>x.length>3).at(-1)||s;
  let excerpt=tail.length<10 && s.length>tail.length?s:tail;
  if(!/[\u3400-\u9fff]/u.test(excerpt)){
    const cap=compactMode?38:71;
    return '“'+(excerpt.length>cap?excerpt.slice(0,cap).replace(/\s+\S*$/,'')+'…':excerpt)+'”';
  }
  const cap=compactMode?17:33;
  if(excerpt.length>cap){
    const short=excerpt.slice(-cap);
    const pos=short.search(/[，。；！？：、,]/u);
    excerpt='…'+(pos>0 && pos<cap-10?short.slice(pos+1):short);
  }
  return '“'+excerpt+'”';
}
function layoutTree(isVertical){
  const gap=compactMode?15:25, depthGap=compactMode?40:62;
  const width=isVertical?W+gap:H+gap, height=isVertical?H+depthGap:W+depthGap;
  let next=0, maxDepth=0;const positions=new Map();
  function place(n,d){
    maxDepth=Math.max(maxDepth,d);
    const px=n.kids.map(c=>place(c,d+1));
    const value=px.length?(px[0]+px.at(-1))/2:next++*width;
    positions.set(n.id,isVertical?{x:value,y:d*height}:{x:d*height,y:value});return value;
  }
  place(root,0);
  const w=W+(isVertical?(next-1)*width:maxDepth*height);
  const h=H+(isVertical?maxDepth*height:(next-1)*width);
  return {w,h,positions,isVertical,fit:Math.min((vp.clientWidth-72)/w,(vp.clientHeight-111)/h)};
}
function paint(fitNow=true){
  $('world').classList.remove('tracing');
  $('nodes').replaceChildren();$('edges').replaceChildren();
  if(!root)return;
  if(window.branchDemoLayout?.(root,selected,vp)){fit();return;}
  function bestLayout(){
    const lr=layoutTree(false), tb=layoutTree(true);
    return vertical==null?(Math.min(1.08,tb.fit)>Math.min(1.08,lr.fit)+0.06?tb:lr):(vertical?tb:lr);
  }
  compactMode=false; W=252; H=140;
  let l=bestLayout();
  if (l.fit<.72) {
    compactMode=true; W=214; H=92; l=bestLayout();
  }
  $('nodes').classList.toggle('compact',compactMode);
  bounds=l;
  const line=new Set();
  for(let p=selected;p&&!line.has(p);p=nodes.get(p.parent))line.add(p);
  $('nodes').classList.toggle('vertical',l.isVertical);
  const list=[],edges=[];
  for(const n of root.all){
    const {x,y}=l.positions.get(n.id);
    const p=nodes.get(n.parent);
    if(p){
      const prev=l.positions.get(p.id);
      const x1=prev.x+(l.isVertical?W/2:W), y1=prev.y+(l.isVertical?H:H/2);
      const x2=x+(l.isVertical?W/2:0), y2=y+(l.isVertical?0:H/2);
      const mx=(x1+x2)/2,my=(y1+y2)/2;
      const bend=l.isVertical?[x1,my,x2,my]:[mx,y1,mx,y2];
      edges.push('<path data-lane="'+n.lane+'" data-edge="'+esc(n.id)+'" class="'+(line.has(n)?'lit':'')+'" d="M '+x1+' '+y1+' C '+bend.join(' ')+' '+x2+' '+y2+'"/>');
    }
    const detail=n.parent?stamp(n):(n.agentSource?ui('sourceLabel'):ui('mainLabel'));
    const status=n.status==='auto'?'<span class="generated" title="'+ui('autoNaming')+'">'+icon('spark',14)+'</span>':n.status==='busy'?icon('clock',13):'';
    const t=n.archived?ui('archivedStatus'):relativeDate(n.created);
    list.push('<button class="card '+(!p?'main ':'')+(selected===n?'selected ':'')+(line.has(n)?'on-path':'')+'" data-lane="'+n.lane+'" data-id="'+esc(n.id)+'" style="left:'+x+'px;top:'+y+'px;width:'+W+'px;height:'+H+'px" title="'+esc(n.title)+'">'+
      (!p?contours():'')+
      '<span class="meta"><span class="kicker"><span class="emblem">'+icon(p?'turn':'branch',14)+'</span>'+detail+'</span><span class="date">'+status+esc(t)+'</span></span>'+
      '<b>'+esc(n.title)+'</b><span class="snippet">'+esc(preview(n))+'</span>'+
      (p?'<i class="port"></i>':'')+(n.kids.length?'<i class="port end"></i>':'')+'</button>');
  }
  $('edges').innerHTML=edges.join('');$('nodes').innerHTML=list.join('');
  $('world').classList.toggle('inspecting',!!selected);
  if(fitNow) fit();else transform();
}
function trace(id){
  const lineage=new Set();
  for(let n=nodes.get(id);n && !lineage.has(n.id);n=nodes.get(n.parent))lineage.add(n.id);
  $('world').classList.toggle('tracing',lineage.size>1);
  $('edges').querySelectorAll('path').forEach(edge=>edge.classList.toggle('trace',lineage.has(edge.dataset.edge)));
  $('nodes').querySelectorAll('.card').forEach(card=>card.classList.toggle('trace',lineage.has(card.dataset.id)));
}
$('nodes').addEventListener('pointerover',e=>{
  const card=e.target.closest('.card');
  if(card&&!card.contains(e.relatedTarget))trace(card.dataset.id);
});
$('nodes').addEventListener('pointerout',e=>{
  const card=e.target.closest('.card');
  if(card&&!card.contains(e.relatedTarget))trace();
});
$('nodes').addEventListener('focusin',e=>trace(e.target.dataset.id));
$('nodes').addEventListener('focusout',()=>trace());
function transform(){
  $('world').style.transform='translate('+pan.x+'px,'+pan.y+'px) scale('+pan.z+')';
  $('percent').textContent=Math.round(pan.z*100)+'%';
  $('plus').disabled=pan.z>=2.1;
  $('minus').disabled=pan.z<=.08;
}
function fit(){
  if(!root)return;
  const z=Math.min(1.08,Math.max(.025,bounds.fit));
  pan={z,x:(vp.clientWidth-bounds.w*z)/2,y:(vp.clientHeight-52-bounds.h*z)/2};transform();
}
function zoom(z,x=vp.clientWidth/2,y=vp.clientHeight/2-26){
  z=Math.max(.08,Math.min(2.1,z));
  pan.x=x-(x-pan.x)*z/pan.z;pan.y=y-(y-pan.y)*z/pan.z;pan.z=z;transform();
}
function focusNode(n){
  const pos=bounds.positions?.get(n.id);if(!pos)return;
  const z=Math.max(1,pan.z);
  pan={z,x:vp.clientWidth/2-(pos.x+W/2)*z,y:(vp.clientHeight-52)/2-(pos.y+H/2)*z};transform();
}
function openDetail(n,focus=false){
  if(!n||!n.root)return;
  if(root?.id!==n.root.id)vertical=null;
  root=n.root;selected=n;
  renderTop();renderList();renderDetail();paint();
  if(focus||pan.z<.54)focusNode(n);
}
function choose(n){
  root=n?.root||null;selected=null;vertical=null;
  renderList();renderTop();renderDetail();paint();
}
function quoteBlock(type,label,text,source=''){
  const old=type==='fork',part=text.length>170?(old?'…'+text.slice(-170):text.slice(0,170)+'…'):text;
  return '<section class="quote-block"><h3>'+esc(label)+'</h3>'+source+'<div class="quote '+(old?'old':'')+'">'+esc(part)+'</div>'+
    (text.length>170?'<button class="text-btn" data-text="'+type+'">'+ui('expandQuote')+'</button>':'')+'</section>';
}
const states={root:'main',auto:'autoNaming',keep:'kept',restored:'restored',waiting:'waiting',busy:'summarizing',failed:'failed',default:'default'};
function renderDetail(){
  const n=selected,el=$('detail');el.hidden=!n;
  if(!n){el.innerHTML='';return;}
  const p=nodes.get(n.parent);
  el.dataset.lane=n.lane;
  const link=p?'<button class="line-link" data-parent="'+esc(p.id)+'">'+icon('branch',15)+'<span>'+esc(p.title)+'</span>'+icon('chevron',14)+'</button>':'';
  let body='';
  if(p){
    const who=(n.quoteRole||n.forkRole)==='user'?ui('you'):'Codex';
    const provenance=!n.quote&&n.forkConfidence==='shared'?' · '+ui('shared'):'';
    body+=quoteBlock(n.quote?'quote':'fork',n.quote||n.fork?stamp(n)+' · '+who+provenance:ui('forkPoint'),n.quote||n.fork||(i18n.language==='zh'?'没有可核对的共同消息，无法确定原句。':'No shared message could be verified.'),link);
    if(n.quote)body+='<button class="text-btn copy-citation" id="copy-quote">'+(i18n.language==='zh'?'复制引用':'Copy citation')+'</button>';
  }
  body+=quoteBlock('first',p?ui('firstBranch'):ui('firstMain'),n.first||(n.missing?(i18n.language==='zh'?'原会话不在本机索引中。':'The original thread is not indexed locally.'):ui('noNewQuestion')));
  if(n.last&&n.last!==n.first)body+=quoteBlock('last',ui('latestQuestion'),n.last);
  let note=serviceText(n.note,n.noteCode)||'';
  if(n.status==='auto')note=(i18n.language==='zh'?'原名为「':'Original title: “')+n.original+(i18n.language==='zh'?'」':'”');
  if(n.status==='keep')note=ui('manualKept');
  if(n.status==='restored')note=ui('restored');
  const blocked=n.archived?ui('archived'):n.active?ui('currentReply'):'';
  el.innerHTML='<div class="detail-head"><span>'+icon(p?'branch':'layers',16)+(p?ui('branchDetails'):ui('mainDetails'))+'</span>'+
    (n.missing?'':'<button id="read-node" class="text-btn">'+icon('bubble',15)+ui('fullConversation')+'</button>')+$btn('close',ui('closeDetail'))+'</div>'+
    '<div class="detail-scroll"><h2>'+esc(n.title)+'</h2><div class="sub">'+date(n.created,true)+' · '+n.count+' '+(i18n.language==='zh'?'次提问':n.count===1?'question':'questions')+' · '+ui(states[n.status]||'kept')+'</div>'+
    (n.summary?'<p class="summary">'+icon('spark',16)+'<span>'+esc(n.summary)+'</span></p>':'')+'<hr><div class="timeline">'+body+'</div>'+
    (note?'<div class="detail-note">'+esc(note)+'</div>':'')+
    (n.status==='auto'?'<button class="text-btn" data-undo="'+esc(n.id)+'">'+icon('undo',14)+ui('restoreOriginal')+'</button>':'')+
    (n.status==='failed'&&enabled?'<button class="text-btn" data-retry="'+esc(n.id)+'">'+(i18n.language==='zh'?'重新命名':'Retry naming')+'</button>':'')+'</div>'+
    (n.missing?'':'<div class="bottom">'+(blocked?'<small>'+blocked+'</small>':'')+
      '<button class="plain" id="fork-node" '+(blocked?'disabled':'')+'>'+icon('branch',16)+ui('newBranch')+'</button>'+
      '<button class="primary" id="open-node">'+ui('openCodex')+icon('open',16)+'</button></div>');
  el.querySelector('.detail-head .icon').onclick=closeDetail;
  if($('read-node'))$('read-node').onclick=()=>openConversation(n);
  if($('copy-quote'))$('copy-quote').onclick=async()=>{
    try{message(await rpc('copyQuote',{text:n.quote})==='copied'?ui('copied'):ui('copyFailed'));}
    catch(e){message(e.message);}
  };
  if($('open-node'))$('open-node').onclick=()=>openThread(n);
  if($('fork-node'))$('fork-node').onclick=()=>confirmFork(n);
}
$('read-root').onclick=()=>openConversation(root);
function closeDetail(){selected=null;renderList();renderTop();renderDetail();paint();}
async function openThread(n){try{await rpc('open',{id:n.id});}catch(e){message(e.message);}}
let creating=false,forkRequest=null;
function confirmFork(n,selection=null){
  const origin=selection?nodes.get(selection.owner):n;
  if(!origin||creating)return;
  forkRequest={id:n.id,...(selection?{selection}:{})};
  $('fork-title').textContent=origin.title;
  $('fork-project').textContent=projectLabel(origin)+(origin.id!==n.id?(i18n.language==='zh'?' · 原话所属会话':' · Source thread'):'');
  $('fork-heading').textContent=selection?(i18n.language==='zh'?'从第 '+selection.turn+' 轮之后分支？':'Fork after turn '+selection.turn+'?'):ui('createHere');
  $('fork-quote').hidden=!selection;
  $('fork-quote').textContent=selection?.quote||'';
  $('fork-error').hidden=true;
  $('fork-create').hidden=false;
  $('fork-description').textContent=window.branchDemo===true?(i18n.language==='zh'?'演示模式只预览分支，不会修改 Codex。':'Demo mode previews a fork without changing Codex.'):(selection?
    (selection.status==='completed'?(i18n.language==='zh'?'保留到这一轮的完整回复':'Keep the complete reply through this turn'):(i18n.language==='zh'?'这轮未正常完成，保留到它结束时已有的记录':'This turn did not finish; keep the record available so far'))+
    (i18n.language==='zh'?'，后续轮次不会带入。原句会预填到 Codex 输入框，由你编辑和发送。':'. Later turns are excluded. The quote will be prefilled in Codex for you to edit and send.'):
    ui('createDescription'));
  $('fork-create').textContent=window.branchDemo===true?(i18n.language==='zh'?'预览分支':'Preview fork'):ui('createOpen');
  $('fork-dialog').showModal();
}
$('fork-cancel').onclick=()=>$('fork-dialog').close();
$('fork-dialog').oncancel=e=>{if(creating)e.preventDefault();};
$('fork-create').onclick=async()=>{
  if(creating||!$('fork-dialog').open)return;
  creating=true;
  $('fork-create').disabled=$('fork-cancel').disabled=true;
  $('fork-create').textContent=i18n.language==='zh'?'正在创建…':'Creating…';
  try{
    const quoted=!!forkRequest.selection;
    const result=await rpc(quoted?'forkAt':'fork',forkRequest);
    $('fork-dialog').close();
    if($('reader').open)$('reader').close();
    $('search').value='';matches.clear();searchSeq++;
    pendingChild=result.id;
    update(result.snapshot,true);
    message(window.branchDemo?ui('previewReady'):result.warning?(i18n.language==='zh'?'已新建分支。':'Branch created. ')+serviceText(result.warning):result.opened?
      ui('createdOpening'):quoted?ui('openFailed'):ui('created'));
  }catch(e){
    if($('fork-dialog').open){
      $('fork-error').textContent=e.message;$('fork-error').hidden=false;
      $('fork-create').hidden=true;
    }else message(e.message);
  }finally{
    creating=false;
    $('fork-create').disabled=$('fork-cancel').disabled=false;
    $('fork-create').textContent=window.branchDemo===true?(i18n.language==='zh'?'预览分支':'Preview fork'):ui('createOpen');
  }
};
function history(){
  const items=rows.filter(r=>['auto','restored','failed','busy','default','waiting'].includes(r.status));
  const order=['busy','failed','default','auto','restored','waiting'];
  items.sort((a,b)=>order.indexOf(a.status)-order.indexOf(b.status)||(b.changed||b.created)-(a.changed||a.created));
  const total=items.filter(n=>n.status==='auto').length;
  const target=$('entries')?.scrollTop||0;
  const cfg=namingConfig||{};
  const demo=window.branchDemo===true;
  $('log-body').innerHTML='<div class="log-title"><h2>'+ui('autoNaming')+'</h2>'+$btn('close',ui('close'))+'</div>'+
    '<div class="setting naming-main"><div><b>'+ui('autoUpdate')+'</b><div class="sub">'+ui('localModelSummary')+'</div></div><button class="switch" role="switch" aria-label="'+ui('autoUpdate')+'" aria-checked="'+enabled+'" '+(demo?'disabled':'')+'></button></div>'+
    '<div class="naming-options">'+
      '<label><span>'+ui('provider')+'</span><select id="naming-provider" '+(demo?'disabled':'')+'><option value="ollama">Ollama</option><option value="openai">OpenAI-compatible</option></select></label>'+
      '<label><span>'+ui('endpoint')+'</span><input id="naming-endpoint" type="url" spellcheck="false" '+(demo?'disabled':'')+'></label>'+
      '<label><span>'+ui('model')+'</span><div class="model-row"><select id="naming-model" '+(demo?'disabled':'')+'><option value="">'+ui('chooseModel')+'</option></select><button class="icon" id="model-refresh" title="'+ui('refreshModels')+'" aria-label="'+ui('refreshModels')+'" '+(demo?'disabled':'')+'>'+icon('refresh',15)+'</button></div></label>'+
      '<label><span>'+ui('summaryLanguage')+'</span><select id="naming-language" '+(demo?'disabled':'')+'><option value="auto">'+ui('autoLanguage')+'</option><option value="zh">'+ui('simplifiedChinese')+'</option><option value="en">English</option></select></label>'+
      '<p class="local-note">'+(demo?ui('demoNote'):ui('localOnlyModel'))+'</p>'+
      '<div class="model-action"><small role="status" id="model-note"></small><button class="plain" id="save-naming" '+(demo?'hidden':'')+'>'+ui('saveSettings')+'</button></div></div>'+
    '<div class="sub">'+ui('keepGenerated')+' '+ui('namingContinues')+' '+ui('manualKept')+'</div>'+
    '<h3>'+ui('namingHistory')+' · '+ui('updatedCount')+' '+total+'</h3><div id="entries">'+
    (items.map(n=>'<div class="log-row"><button data-go="'+esc(n.id)+'"><b>'+esc(n.title)+'</b><small>'+esc(n.status==='auto'?ui('original')+'　'+n.original:serviceText(n.note,n.noteCode)||ui(states[n.status]))+'</small></button>'+
      (n.status==='auto'?'<button class="text-btn" data-undo="'+esc(n.id)+'">'+ui('restoreOriginal')+'</button>':n.status==='failed'&&enabled?'<button class="text-btn" data-retry="'+esc(n.id)+'">'+ui('retry')+'</button>':'')+'</div>').join('')||'<p class="sub">'+ui('emptyHistory')+'</p>')+'</div>';
  $('entries').scrollTop=target;
  const provider=$('naming-provider'), endpoint=$('naming-endpoint'), model=$('naming-model'), language=$('naming-language');
  provider.value=cfg.provider||'ollama'; language.value=cfg.language||'auto';
  endpoint.value=cfg.endpoint||(provider.value==='ollama'?'http://127.0.0.1:11434':'http://127.0.0.1:1234/v1');
  let query=0;
  const toggle=$('log-body').querySelector('.switch'), save=$('save-naming'), note=$('model-note');
  const refresh=$('model-refresh');
  const edited=()=>{$('log').dataset.edited='yes';note.textContent='';};
  delete $('log').dataset.edited;
  function resetModel(label){
    model.replaceChildren(new Option(label,''));
    model.disabled=true;
  }
  async function refreshModels(){
    if(demo)return;
    const token=++query, address=endpoint.value.trim();
    const old=model.value||(provider.value===cfg.provider&&address===cfg.endpoint?cfg.model:'');
    note.textContent='';
    resetModel(ui('loadingModels'));
    try{
      const list=await rpc('models',{provider:provider.value,endpoint:address});
      if(token!==query||!model.isConnected)return;
      if(!Array.isArray(list)||!list.length){resetModel(ui('noModels'));return;}
      resetModel(ui('chooseModel'));
      for(const name of list)model.add(new Option(name,name));
      model.value=list.includes(old)?old:'';
      model.disabled=false;
    }catch(e){
      if(token!==query||!model.isConnected)return;
      resetModel(ui('noModels'));note.textContent=e.message;
    }
  }
  provider.onchange=()=>{
    edited();
    endpoint.value=provider.value==='ollama'?'http://127.0.0.1:11434':'http://127.0.0.1:1234/v1';
    resetModel(ui('chooseModel'));refreshModels();
  };
  endpoint.oninput=()=>{edited();query++;resetModel(ui('chooseModel'));};
  endpoint.onchange=refreshModels;
  endpoint.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();endpoint.blur();}};
  model.onchange=language.onchange=edited;
  refresh.onclick=refreshModels;
  $('log-body').querySelector('.log-title .icon').onclick=()=>$('log').close();
  async function commit(next,disableOnly=false){
    if(demo||toggle.disabled)return;
    if(!disableOnly&&!model.value){note.textContent=ui('modelRequired');return;}
    toggle.disabled=save.disabled=true;
    const params=disableOnly?{enabled:false}:{enabled:next,provider:provider.value,
      endpoint:endpoint.value.trim(),model:model.value,language:language.value};
    try{
      const data=await rpc('automatic',params);
      delete $('log').dataset.edited;
      update(data,true);
      if($('model-note'))$('model-note').textContent=ui('settingsSaved');
    }catch(e){note.textContent=e.message;}
    finally{toggle.disabled=save.disabled=false;}
  }
  save.onclick=()=>commit(enabled);
  toggle.onclick=()=>commit(!enabled,enabled);
  refreshModels();
  if(!$('log').open)$('log').showModal();
}
function renderActivity(){
  const busy=rows.some(n=>n.status==='busy'),pending=rows.filter(n=>n.status==='default').length;
  $('history').classList.toggle('paused',!enabled);
  $('activity').textContent=!enabled?ui('paused'):busy?ui('summarizingActivity'):pending?pending+' '+ui('pendingActivity'):ui('enabledActivity');
}
function update(snapshot,force=false){
  if(snapshot.errorMessages)serviceErrors=snapshot.errorMessages;
  const {rows:data}=snapshot;
  enabled=snapshot.enabled===true; namingConfig={...namingConfig,...(snapshot.naming||{})}; version=snapshot.version; warning(serviceText(snapshot.error,snapshot.errorCode));
  if(!data)return;
  if(lastRefresh&&snapshot.checked>=lastRefresh){lastRefresh=0;$('sync').classList.remove('running');}
  const sig=JSON.stringify([enabled,!!snapshot.checked,data]);
  if(!force&&signature===sig)return;
  signature=sig;
  const oldRoot=root?.id, oldSelected=selected?.id;
  const viewData=()=>JSON.stringify(family(root).map(n=>[n.id,n.title,n.count,n.status,n.updated,n.fork,n.active,n.archived,n.project,n.first,n.last,n.quote]));
  const oldData=viewData();
  tree(data);
  if(!roots.some(inScope)&&roots.length)scope='all';
  if(!roots.some(isVisible))project='*';
  const prior=nodes.get(oldRoot)?.root;
  root=isVisible(prior)?prior:firstVisible();
  selected=nodes.get(oldSelected)?.root===root?nodes.get(oldSelected):null;
  if(!oldRoot)reveal(root);
  const dirty=oldData!==viewData();
  renderActivity();
  renderList();renderTop();
  if(dirty||!root){renderDetail();paint();}
  if(pendingChild&&nodes.has(pendingChild)){
    const child=nodes.get(pendingChild);pendingChild=null;
    reveal(child);openDetail(child,true);revealCurrent();
  }else if(!oldRoot)revealCurrent();
  if($('log').open&&!$('log').dataset.edited)history();
}
async function poll(){
  if(loading)return;loading=true;
  try{update(await rpc('snapshot',{version}));}catch(e){warning(e.message);}finally{loading=false;}
}
window.focusSearch=()=>{
  if($('fork-dialog').open)return;
  if($('reader').open){$('find-text').focus();$('find-text').select();return;}
  if($('log').open)$('log').close();$('rail').hidden=false;$('search').focus();$('search').select();
};
$('search').oninput=searchAll;
$('sort').onclick=()=>{sortBySize=!sortBySize;renderList();};
$('families').onclick=e=>{
  const group=e.target.closest('[data-group]');
  if(group){
    const key=group.dataset.group;
    if(groupClosed(key))expandGroup(key);else collapsed.add(key);
    renderList();
    [...$('families').querySelectorAll('[data-group]')].find(el=>el.dataset.group===key)?.focus({preventScroll:true});
    return;
  }
  const b=e.target.closest('[data-id]');if(!b)return;
  const n=nodes.get(b.dataset.id);
  if($('search').value.trim()||n.parent||n.all.length===1)openDetail(n);else choose(n);
};
$('panel').onclick=()=>{$('rail').hidden=!$('rail').hidden;};
$('sync').onclick=async()=>{
  $('sync').classList.add('running');lastRefresh=Math.floor(Date.now()/1000);
  try{await rpc('refresh');setTimeout(poll,450);}catch(e){warning(e.message);}
  setTimeout(()=>$('sync').classList.remove('running'),3000);
};
$('history').onclick=history;
$('open-root').onclick=()=>openThread(root);
$('recent').onclick=()=>openDetail(recent(root.all.filter(n=>n!==root))[0],true);
$('nodes').onclick=e=>{
  const b=e.target.closest('[data-id]');if(b)openDetail(nodes.get(b.dataset.id));
};
document.addEventListener('click',async e=>{
  const btn=e.target.closest('button');if(!btn)return;
  const d=btn.dataset;
  try{
    if(d.parent)openDetail(nodes.get(d.parent));
    if(d.go){$('log').close();$('search').value='';const n=nodes.get(d.go);reveal(n);openDetail(n);revealCurrent();}
    if(d.text&&selected){
      if(btn.classList.contains('expanded')){
        btn.previousElementSibling.textContent=btn.saved;btn.textContent=ui('expandQuote');btn.classList.remove('expanded');return;
      }
      const values=d.text==='quote'?{quote:selected.quote}:await rpc('text',{id:selected.id});
      btn.saved=btn.previousElementSibling.textContent;btn.previousElementSibling.textContent=values[d.text];
      btn.textContent=ui('collapseQuote');btn.classList.add('expanded');
    }
    if(d.undo){
      undoId=d.undo;$('confirm-text').textContent=ui('restoreConfirm')+nodes.get(undoId).original+ui('restoreConfirmEnd');
      $('confirm').showModal();
    }
    if(d.retry){update(await rpc('retry',{id:d.retry}),true);}
  }catch(err){message(err.message);}
});
$('cancel').onclick=()=>$('confirm').close();
$('apply').onclick=async()=>{
  $('apply').disabled=true;
  try{const data=await rpc('restore',{id:undoId});$('confirm').close();update(data,true);if(!$('log').open)message(ui('restoredToast'));}
  catch(e){$('confirm').close();if($('log').open)$('log').close();message(e.message);}
  finally{$('apply').disabled=false;}
};
$('minus').onclick=()=>zoom(pan.z/1.2);$('plus').onclick=()=>zoom(pan.z*1.2);$('fit').onclick=fit;
$('percent').onclick=()=>zoom(1);$('orient').onclick=()=>{vertical=!bounds.isVertical;paint();};
vp.addEventListener('wheel',e=>{
  e.preventDefault();const b=vp.getBoundingClientRect();
  if(e.ctrlKey||e.metaKey||e.deltaMode||Math.abs(e.deltaY)>65&&e.deltaX===0){
    zoom(pan.z*Math.exp(-Math.max(-120,Math.min(120,e.deltaY))*.0035),e.clientX-b.left,e.clientY-b.top);
  }else{pan.x-=e.deltaX;pan.y-=e.deltaY;transform();}
},{passive:false});
vp.onpointerdown=e=>{
  if(e.button||e.target.closest('button,#tools'))return;
  drag={x:e.clientX,y:e.clientY,startX:pan.x,startY:pan.y};vp.setPointerCapture(e.pointerId);vp.classList.add('panning');
};
vp.onpointermove=e=>{if(drag){pan.x=drag.startX+e.clientX-drag.x;pan.y=drag.startY+e.clientY-drag.y;transform();}};
vp.onpointerup=vp.onpointercancel=vp.onlostpointercapture=()=>{drag=null;vp.classList.remove('panning');};
document.onkeydown=e=>{
  if($('confirm').open||$('log').open||$('fork-dialog').open||e.target===$('project'))return;
  if((e.metaKey||e.ctrlKey)&&e.key==='f'){e.preventDefault();window.focusSearch();return;}
  if($('reader').open)return;
  if(e.key==='Escape'){
    if($('search').value){$('search').value='';searchAll();}
    else if(selected)closeDetail();
    return;
  }
  if(e.target===$('search')){
    if(e.key==='Enter'&&!e.isComposing)$('families').querySelector('.item')?.click();return;
  }
  if(!root||e.metaKey||e.ctrlKey)return;
  if(e.key==='0')fit();
  if(e.key==='+'||e.key==='=')zoom(pan.z*1.2);
  if(e.key==='-')zoom(pan.z/1.2);
  if(e.key.startsWith('Arrow')){
    const n=selected||root;const p=nodes.get(n.parent),peers=p?.kids||[n];
    const next=({ArrowLeft:p,ArrowRight:n.kids[0],ArrowUp:peers[peers.indexOf(n)-1],ArrowDown:peers[peers.indexOf(n)+1]})[e.key];
    if(next){e.preventDefault();openDetail(next);}
  }
};
let size='';
new ResizeObserver(()=>{
  const next=vp.clientWidth+'x'+vp.clientHeight;
  if(size!==next&&root){paint();if(selected&&pan.z<.54)focusNode(selected);}
  size=next;
}).observe(vp);
poll();setInterval(poll,2400);
