'use strict';
// All mutations live inside this closure. No native bridge or network client.
(() => {
  window.branchDemo=true;
  const url=new URL(location.href);
  const lang=url.searchParams.get('lang');
  const zh=lang==='zh'||(lang!=='en'&&navigator.language.toLowerCase().startsWith('zh'));
  window.branchLanguage=zh?'zh':'en';
  document.documentElement.lang=zh?'zh-CN':'en';
  window.branchTheme=['dark','light'].includes(url.searchParams.get('theme'))?url.searchParams.get('theme'):'system';
  const t=(en,cn)=>zh?cn:en;
  const el=id=>document.getElementById(id);
  const pages=new Map(), library=[];
  const now=Math.floor(Date.now()/1000);
  let revision=1;
  const topic=t('Search experience','搜索体验');
  function add(id,parent,title,turn,pairs,project=topic,age=1,quote=''){
    const prev=parent?pages.get(parent):[];
    const history=prev.filter(m=>m.turn<=turn).map(m=>({...m,inherited:true}));
    const own=pairs.flatMap((pair,i)=>pair.map((text,k)=>({
      id:id+'-'+i+'-'+k,turn:i+1+turn,turnId:id+'-t'+i,owner:id,role:k?'assistant':'user',
      inherited:false,text,status:'completed'
    })));
    pages.set(id,[...history,...own]);
    const anchor=history.at(-1);
    const row={id,parent,title,created:now-age*86400,updated:now-age*86400,
      project,projectId:project,projectPosition:project===topic?1:2,archived:false,active:false,
      first:own[0]?.text||'',last:own.at(-2)?.text||'',count:pairs.length,quote,quoteTurn:quote?turn:0,
      fork:anchor?.text||'',forkRole:anchor?.role||'',forkTurn:turn,forkConfidence:turn?'exact':'',
      status:parent?(pairs.length?'keep':'waiting'):'root'};
    library.push(row);
    return row;
  }
  const quote=t('We send the same query twice.','同一个关键词会重复请求。');
  add('search',null,t('Faster search','搜索页提速'),0,[
    [t('Search takes a second to respond. Where should I look first?','搜索页要等一秒才有响应，先从哪里排查？'),t('Measure three things separately. Time the query, count requests, then measure rendering.','把一次搜索拆成三段。先测查询耗时，再数请求，最后看列表渲染。')],
    [t('What does the query plan tell us?','查询计划里有什么线索？'),t('The database scans the entire table for a prefix match.','前缀查询会扫描整张表。')],
    [t('What happens when I hit Enter?','按下回车时，网络面板里发生了什么？'),t('The debounce timer fires just after Enter. ','按下回车之后，防抖计时器也触发了。')+quote],
    [t('How can we prevent that race?','怎么避免这两个请求撞在一起？'),t('Cancel the pending timer on Enter and reuse the in-flight request.','回车时先取消等待中的计时器，再复用已经发出的请求。')],
    [t('Why is scrolling still slow?','为什么滚动列表还是会卡？'),t('The list renders 500 rows even though only 12 are visible.','一次渲染了 500 行，屏幕上只能看到 12 行。')]],topic,9);
  add('index','search',t('Check the index','数据库 · 检查索引'),2,[
    [t('Compare the query plan with a prefix index.','建前缀索引前后，查询计划有什么变化？'),t('The second plan uses an index range scan.','第二份查询计划改用索引范围扫描。')]],topic,7);
  add('cache','search',t('Cache repeat queries','缓存 · 复用搜索结果'),3,[
    [t('How long should results stay in memory?','缓存多久合适？'),t('Start with 30 seconds. Include the active filters in the cache key.','可以先试 30 秒。把筛选条件放进缓存键。')],
    [t('What happens when someone edits a record?','如果有人编辑了记录呢？'),t('Invalidate the affected results when the write succeeds.','写入成功后，让相关结果立刻失效。')]],topic,5,quote);
  add('key','cache',t('Compare filter keys','筛选 · 比较缓存键'),4,[
    [t('Test two filters on the same query.','试试关键词相同、筛选条件不同的两次请求。'),t('Keep separate entries and sort filter keys first.','分开存储，并固定筛选键顺序。')]],topic,0);
  add('render','search',t('Render fewer rows','列表 · 优化渲染'),5,[
    [t('Render only the visible rows.','只渲染可见区域的行。'),t('Keep a buffer of four rows above and below the viewport.','在可见区域上下各多保留四行。')]],topic,2);
  const docs=t('Field notes','田野笔记');
  add('guide',null,t('A walk by the river','河畔漫步指南'),0,[[t('Plan a short walk from the old station.','规划一条从旧车站出发的步行路线。'),t('Walk along the river to the bookshop, about 25 minutes.','沿河走到书店，大约需要 25 分钟。')]],docs,10);
  add('rain','guide',t('Plan a rainy route','路线 · 雨天备选'),1,[[t('What if it rains?','下雨了怎么办？'),t('Take the covered arcade from the station.','沿着车站旁的骑楼走。')]],docs,8);
  add('map',null,t('Sketch a pocket map','制作口袋地图'),0,[[t('Which landmarks belong on the map?','地图上需要哪些地标？'),t('Mark the bridge, the station, and the bookshop.','标出桥、车站和书店。')]],docs,11);
  const snapshot=()=>({version:[revision],checked:now,enabled:false,rows:library.map(r=>({...r}))});
  function simulate(method,p){
    const row=library.find(r=>r.id===p.id);
    switch(method){
      case 'snapshot':return p.version?.[0]===revision?{version:[revision],checked:now,enabled:false}:snapshot();
      case 'refresh':return true;
      case 'theme':window.branchTheme=p.mode;return p.mode;
      case 'language':
        url.searchParams.set('lang',p.mode);
        url.searchParams.set('theme',window.branchTheme);location.href=url.href;return p.mode;
      case 'search':return library.filter(r=>pages.get(r.id).some(m=>m.text.toLowerCase().includes(p.term))).map(r=>r.id);
      case 'transcript':return pages.get(p.id);
      case 'text':return {first:row.first,last:row.last,fork:row.fork};
      case 'fork':case 'forkAt':{
        const sel=p.selection;
        const source=library.find(r=>r.id===(sel?.owner||row.id));
        const turn=sel?.turn||pages.get(source.id).at(-1).turn;
        if(revision>12)throw Error(t('Reset the demo to try another fork.','请重置演示后再试。'));
        const id='preview-'+revision++;
        const next=add(id,source.id,t('New branch','新分支')+' · '+t('Turn ','第 ')+turn+t('',' 轮'),turn,[],source.project,0,sel?.quote);
        if(sel){
          next.quoteRole=pages.get(source.id).find(m=>m.id===sel.messageId)?.role;
          el('demo-github').textContent=t('Star or download on GitHub ↗','去 GitHub 收藏或下载 ↗');
          el('demo-banner').classList.add('has-quote');
        }
        return {id,opened:false,warning:'',snapshot:snapshot()};
      }
      default:throw Error(t('Available in the Mac app. This demo uses sample data only.','此操作仅在 Mac 版提供。演示只使用虚构数据。'));
    }
  }
  window.branchDemoBridge={postMessage({id,method,params}){
    queueMicrotask(()=>{try{window.receiveNative({id,result:simulate(method,params||{})});}
      catch(e){window.receiveNative({id,error:e.message});}});
  }};
  // On narrow screens use an indented tree. The desktop arrangement would
  // shrink every label to less than half size to fit three generations.
  window.branchDemoLayout=(tree,selection,viewport)=>{
    if(viewport.clientWidth>=610 || !matchMedia('(max-width: 880px)').matches)return false;
    const positions=new Map(),links=[],cards=[];
    const path=new Set();
    for(let n=selection;n;n=nodes.get(n.parent))path.add(n.id);
    const indent=30, gap=14;
    compactMode=true;H=92;W=Math.max(238,Math.min(345,viewport.clientWidth-94));
    let width=0;
    tree.all.forEach((n,i)=>{
      const x=n.depth*indent,y=i*(H+gap);
      positions.set(n.id,{x,y});width=Math.max(width,x+W);
      const origin=positions.get(n.parent);
      if(origin){
        const cx=origin.x+14,cy=y+H/2;
        links.push(`<path data-lane="${n.lane}" data-edge="${n.id}" class="${path.has(n.id)?'lit':''}" d="M ${cx} ${origin.y+H} V ${cy-9} Q ${cx} ${cy} ${cx+9} ${cy} H ${x}"/>`);
      }
      const label=n.parent?stamp(n):t('Main thread','主线');
      cards.push(`<button class="card ${n.parent?'':'main'} ${selection===n?'selected':''}" data-lane="${n.lane}" data-id="${n.id}" style="left:${x}px;top:${y}px;width:${W}px;height:${H}px">
        <span class="meta"><span class="kicker">${icon(n.parent?'turn':'branch',14)}${esc(label)}</span>${relativeDate(n.created)}</span>
        <b>${esc(n.title)}</b><span class="snippet">${esc(preview(n))}</span>${origin?'<i class="port"></i>':''}</button>`);
    });
    const h=tree.all.length*(H+gap)-gap;
    bounds={w:width,h,positions,isVertical:true,fit:Math.min(1.08,(viewport.clientWidth-24)/width,Math.max(.78,(viewport.clientHeight-127)/h))};
    el('nodes').className='compact';
    el('nodes').innerHTML=cards.join('');
    el('edges').innerHTML=links.join('');
    el('world').classList.toggle('inspecting',!!selection);
    return true;
  };
  el('demo-flag').textContent=t('Interactive demo','互动演示');
  el('demo-info').textContent=t('Sample chats only. Changes disappear on reload.','仅使用虚构会话，刷新即重置。');
  el('demo-reset').textContent=t('Reset','重置');el('demo-reset').onclick=()=>location.reload();
  el('demo-lang').textContent=t('中文','EN');
  el('demo-lang').onclick=()=>simulate('language',{mode:t('zh','en')});
  el('demo-try').textContent=t('Try quote-to-fork →','试试划词分支 →');
  el('demo-try').onclick=async()=>{
    choose(nodes.get('search'));await openConversation(nodes.get('search'));
    showTurn(2);
    const block=el('messages').querySelector('[data-entry="5"]');
    const range=document.createRange(),sel=window.getSelection();
    const start=block.textContent.indexOf(quote);
    range.setStart(block.firstChild,start);range.setEnd(block.firstChild,start+quote.length);
    sel.removeAllRanges();sel.addRange(range);captureRange();
  };
  document.addEventListener('DOMContentLoaded',()=>{
    const small=matchMedia('(max-width: 880px)');
    const adapt=()=>{el('rail').hidden=small.matches;};
    adapt();small.addEventListener('change',adapt);
    el('families').addEventListener('click',event=>{
      if(small.matches&&event.target.closest('.item'))el('rail').hidden=true;
    });
    el('viewport').addEventListener('click',()=>{if(small.matches)el('rail').hidden=true;});
  });
})();
