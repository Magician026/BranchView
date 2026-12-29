'use strict';
// An open reader is a stable snapshot. Background refreshes of the tree must
// not move the selection or change the source of a pending quotation.
let reading=null, readIndex=0, selectedQuote=null, readTimer, scrollFrame;
const text=k=>window.i18n?.text(k)||k;
const isZh=()=>window.i18n?.language==='zh';
const readPrompt=()=>text('selectText');
const readingPane=$('read-scroll');
const readDialog=$('reader');

function setQuote(value,note){
  selectedQuote=value;
  $('read-guide').textContent=note||readPrompt();
  $('read-fork').disabled=!value;
  $('read-dialog-actions')?.classList.toggle('has-selection',!!value);
}
function showTurn(index,align='start'){
  const line=reading?.sections[index];
  if(!line)return;
  line.scrollIntoView({block:align});
  markTurn(index);
}
function markTurn(index){
  const nav=$('turns');
  if(!reading||!nav.children[index])return;
  const current=nav.querySelector('[aria-current]');
  const next=nav.children[index];
  if(current===next)return;
  current?.removeAttribute('aria-current');
  next.setAttribute('aria-current','true');
  if(next.offsetTop<nav.scrollTop||next.offsetTop+next.offsetHeight>nav.scrollTop+nav.clientHeight){
    nav.scrollTop=next.offsetTop-(nav.clientHeight-next.offsetHeight)/2;
  }
}
readingPane.addEventListener('scroll',()=>{
  cancelAnimationFrame(scrollFrame);
  scrollFrame=requestAnimationFrame(()=>{
    if(!reading?.sections.length)return;
    const top=readingPane.scrollTop+80;
    let index=reading.sections.findLastIndex(s=>s.offsetTop<=top);
    if(readingPane.scrollTop+readingPane.clientHeight>=readingPane.scrollHeight-3)index=reading.sections.length-1;
    markTurn(Math.max(0,index));
  });
});
$('turns').onclick=e=>{
  const button=e.target.closest('[data-turn]');
  if(button)showTurn(Number(button.dataset.turn));
};
function renderConversation(items){
  const model=reading;
  const turns=[];
  let group;
  model.items=items;
  for(const [i,item] of items.entries()){
    if(!group||item.turn!==group.number){
      group={number:item.turn,inherited:item.inherited,items:[]};
      turns.push(group);
    }
    group.items.push({i,item});
  }
  const branch=turns.findIndex(t=>!t.inherited);
  model.branch=branch;
  $('read-meta').textContent=projectLabel(model.node)+' · '+turns.length+' '+(!isZh()&&turns.length===1?'turn':text('turns'))+' · '+items.length+' '+text('messages');
  $('read-jump').hidden=branch<=0;
  $('turns').innerHTML=turns.map((t,i)=>{
    const label=norm((t.items.find(x=>x.item.role==='user')||t.items[0]).item.text);
    return '<button data-turn="'+i+'" title="'+esc(label.slice(0,140))+'"><small>'+String(t.number).padStart(2,'0')+'</small><span>'+esc(label.slice(0,54))+'</span></button>';
  }).join('');
  $('messages').innerHTML=turns.map((t,i)=>{
    const entry=t.items[0].item;
    const owner=nodes.get(entry.owner);
    const tag=t.inherited?text('inherited')+' '+(owner?.title||text('originalThread')):(branch>0&&branch===i?text('branchStartsHere'):'');
    const status=({inProgress:text('inProgress'),interrupted:text('interrupted'),failed:text('unfinished')})[entry.status];
    const heading='<div class="turn-label"><b>'+text('turn')+' '+t.number+(isZh()?' 轮':'')+'</b>'+(tag?'<span title="'+esc(tag)+'">'+esc(tag)+'</span>':'')+
      (status?'<em>'+status+'</em>':'')+'<i></i></div>';
    return '<section class="read-turn">'+heading+t.items.map(({i,item})=>{
      const user=item.role==='user';
      return '<article class="utterance'+(user?' asked':'')+'"><div class="speaker">'+
        (user?icon('bubble',15)+text('you'):icon('spark',15)+'Codex')+
        '<button class="use-message" data-cite="'+i+'" aria-label="'+text('quoteMessage')+'">'+icon('branch',14)+text('quoteMessage')+'</button></div>'+
        '<div class="passage" data-entry="'+i+'"></div></article>';
    }).join('')+'</section>';
  }).join('')||'<p class="read-empty">'+text('emptyTranscript')+'</p>';
  model.sections=[...$('messages').querySelectorAll('.read-turn')];
  model.blocks=[...$('messages').querySelectorAll('.passage')];
  for(const [i,block] of model.blocks.entries())block.textContent=items[i].text;
  $('read-end').disabled=!items.length;
  readingPane.scrollTop=0;
  $('turns').scrollTop=0;
  setQuote(null);
  if(branch>0)showTurn(branch);
  else markTurn(0);
  if($('find-text').value.trim())findInConversation();
}
async function openConversation(n,refresh=false){
  if(!n||n.missing)return;
  const ticket=++readIndex;
  reading={node:n,sections:[],items:[],blocks:[],hits:[],hit:-1,branch:-1};
  const lastScroll=readingPane.scrollTop;
  setQuote(null);
  if(!refresh)$('find-text').value='';
  $('reader-heading').textContent=n.title;
  window.reading=reading;
  $('read-meta').textContent=text('loadingTranscript');
  $('read-hits').textContent='';
  $('turns').replaceChildren();
  $('messages').innerHTML='<p class="read-empty">'+text('loadingTranscript')+'</p>';
  $('read-jump').hidden=true;
  $('read-end').disabled=$('read-prev').disabled=$('read-next').disabled=true;
  if(!readDialog.open)readDialog.showModal();
  try{
    const result=await rpc('transcript',{id:n.id});
    if(ticket!==readIndex)return;
    renderConversation(result);
    if(refresh&&!$('find-text').value.trim())readingPane.scrollTop=lastScroll;
  }catch(e){
    if(ticket===readIndex){
      $('messages').textContent=e.message;
      $('read-meta').textContent=text('readFailed');
    }
  }
}
$('read-refresh').onclick=()=>openConversation(reading?.node,true);
$('read-close').onclick=()=>readDialog.close();
readDialog.onclose=()=>{
  ++readIndex;
  clearTimeout(readTimer);
  cancelAnimationFrame(scrollFrame);
  reading=selectedQuote=null;window.reading=null;
  $('messages').replaceChildren();$('turns').replaceChildren();
  $('find-text').value='';
};
$('read-end').onclick=()=>{readingPane.scrollTop=readingPane.scrollHeight;};
$('read-jump').onclick=()=>showTurn(reading.branch);

function browseHit(direction){
  const {hits}=reading;
  if(!hits.length)return;
  hits[reading.hit]?.classList.remove('current-hit');
  reading.hit=(reading.hit+direction+hits.length)%hits.length;
  hits[reading.hit].classList.add('current-hit');
  hits[reading.hit].scrollIntoView({block:'center'});
  $('read-hits').textContent=(reading.hit+1)+' / '+hits.length;
}
function findInConversation(){
  if(!reading)return;
  const term=$('find-text').value.trim();
  const pattern=term?new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'giu'):null;
  reading.hits=[];reading.hit=-1;
  setQuote(null);
  for(const [i,block] of reading.blocks.entries()){
    const text=reading.items[i].text;
    if(!pattern){block.textContent=text;continue;}
    const parts=document.createDocumentFragment();
    let last=0;
    for(const match of text.matchAll(pattern)){
      parts.append(text.slice(last,match.index));
      const mark=document.createElement('mark');
      mark.textContent=match[0];parts.append(mark);
      reading.hits.push(mark);last=match.index+match[0].length;
    }
    parts.append(text.slice(last));
    block.replaceChildren(parts);
  }
  $('read-hits').textContent=term?'0 / 0':'';
  $('read-prev').disabled=$('read-next').disabled=!reading.hits.length;
  browseHit(1);
}
$('find-text').oninput=()=>{clearTimeout(readTimer); readTimer=setTimeout(findInConversation,120);};
$('find-text').onkeydown=e=>{
  if(e.key==='Enter'&&!e.isComposing){e.preventDefault();browseHit(e.shiftKey?-1:1);}
  if(e.key==='Escape'&&e.target.value){e.preventDefault();e.stopPropagation();e.target.value='';findInConversation();}
};
$('read-prev').onclick=()=>browseHit(-1);
$('read-next').onclick=()=>browseHit(1);
function captureQuote(item,raw,prefix){
  const quote=raw.trim();
  if(!quote){setQuote(null);return;}
  const count=Array.from(quote).length;
  if(count>2000){setQuote(null,isZh()?'选中的内容超过 2000 字，请缩短引用。':'Selection exceeds 2,000 characters. Shorten the quote.');return;}
  if(!item.turnId||!item.status){setQuote(null,isZh()?'这条旧消息缺少可核对的轮次，仅供阅读。':'This older message has no verifiable turn and is read-only.');return;}
  if(!['completed','interrupted','failed'].includes(item.status)){setQuote(null,isZh()?'这轮还在进行中，请选择已结束的轮次。':'This turn is still running. Choose a completed turn.');return;}
  const owner=nodes.get(item.owner);
  if(!owner||owner.missing||owner.archived){setQuote(null,isZh()?'原会话已归档或不在本机，暂时无法分支。':'The source thread is archived or unavailable locally.');return;}
  // Ranges count UTF-16 code units. The service validates offsets in Unicode
  // scalar values, including quotes that follow emoji and non-BMP characters.
  const start=Array.from(prefix+raw.slice(0,raw.indexOf(quote))).length;
  const selection={messageId:item.id,turnId:item.turnId,owner:item.owner,turn:item.turn,quote,start,status:item.status};
  setQuote(selection,isZh()?'已选 '+count+' 字　·　保留到第 '+item.turn+' 轮结束'+(item.inherited?'　·　来自原会话':''):count+' characters selected · Keeps the conversation through turn '+item.turn+(item.inherited?' · From the source thread':''));
}
function passageOf(node){
  return (node?.nodeType===Node.TEXT_NODE?node.parentElement:node)?.closest('.passage');
}
function captureRange(){
  if(!reading||!readDialog.open||$('fork-dialog').open)return;
  const selection=window.getSelection();
  if(!selection.rangeCount||selection.isCollapsed){setQuote(null);return;}
  const range=selection.getRangeAt(0);
  const block=passageOf(range.startContainer);
  if(!block||block!==passageOf(range.endContainer)){
    setQuote(null,isZh()?'请在同一条消息内划选原句。':'Select a quote within one message.');return;
  }
  const before=document.createRange();
  before.selectNodeContents(block);before.setEnd(range.startContainer,range.startOffset);
  captureQuote(reading.items[Number(block.dataset.entry)],range.toString(),before.toString());
}
document.addEventListener('selectionchange',captureRange);
$('messages').onclick=e=>{
  const button=e.target.closest('[data-cite]');
  if(!button||!reading)return;
  const i=Number(button.dataset.cite);
  const range=document.createRange();
  range.selectNodeContents(reading.blocks[i]);
  const selection=window.getSelection();
  selection.removeAllRanges();selection.addRange(range);
  captureRange();
};
$('read-fork').onmousedown=e=>e.preventDefault();
$('read-fork').onclick=()=>{
  if(selectedQuote&&reading)confirmFork(reading.node,selectedQuote);
};
window.openConversation=openConversation;
