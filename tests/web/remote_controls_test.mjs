import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { JSDOM } from 'jsdom';
import { createControls } from '../../frontend/webview/controls.js';
import { createCameraGesture } from '../../frontend/webview/camera_gesture.js';
import { handPose } from './helpers/hand_fixture.mjs';
import {createTargets} from '../../frontend/webview/interaction/targets.js';

function setup(screen='combat') {
  const dom=new JSDOM('<div id="app"></div>',{url:'http://127.0.0.1',pretendToBeVisual:true,runScripts:'dangerously'});
  dom.window.eval(fs.readFileSync(new URL('../../frontend/webview/vendor/vue.global.prod.js',import.meta.url),'utf8'));
  globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.Vue=dom.window.Vue;
  const commands=[],selections=[];
  const state=Vue.reactive({sessionId:'one',selection:null,target:'e1',busy:false,pauseOpen:false,deckOpen:false,helpOpen:false,confirmEndTurn:false});
  const store={state,screen:Vue.ref(screen),combat:Vue.ref({turn:1}),session:Vue.ref({floor:1}),
    hand:Vue.ref(Array.from({length:12},(_,i)=>({uid:`c${i+1}`}))),choices:Vue.ref([]),
    selectCard(id) {selections.push(id);if(id==='c2') return false;state.selection={kind:'card',id};return true;},
    selectPotion(index) {selections.push(`potion:${index}`);state.selection={kind:'potion',index};return true;},
    selectChoice(index) {selections.push(`choice:${index}`);state.selection={kind:'choice',index};return true;},
    cancelSelection() {state.selection=null;},
    commitSelection(target=state.target) {if(!state.selection)return false;commands.push({...state.selection,target});state.selection=null;return true;},
    handleIntent(intent) {state.target=intent.payload.target;},
  };
  const root=document.getElementById('app');
  root.innerHTML=`<nav data-input-group="tools"><button id="tool">帮助</button></nav>
    <div data-input-group="potions"><button data-potion-index="0">药水</button></div>
    <div data-input-group="enemies"><button data-enemy-id="e1">敌人一</button><button data-enemy-id="e2">敌人二</button><button class="dead" data-enemy-id="dead">死敌</button></div>
    <div data-input-group="hand">${store.hand.value.map(card=>`<button data-card-uid="${card.uid}" aria-label="${card.uid}">${card.uid}</button>`).join('')}</div>
    <div data-input-group="actions"><button id="end">结束回合</button></div>
    <section class="camera-mode-panel"><button data-camera-stop>关闭摄像头</button></section>`;
  const controls=createControls(store);
  function renderHand(cards=store.hand.value) {
    store.hand.value=cards;
    root.querySelector('[data-input-group="hand"]').innerHTML=cards.map(card=>
      `<button data-card-uid="${card.uid}" aria-label="${card.uid}">${card.uid}</button>`).join('');
  }
  return {dom,store,state,root,controls,commands,selections,renderHand,close(){controls.destroy();dom.window.close();}};
}

function observeDomWork(env) {
  let queries=0,styles=0;
  const documentQuery=env.Document.prototype.querySelectorAll;
  const elementQuery=env.Element.prototype.querySelectorAll;
  const computedStyle=env.getComputedStyle;
  env.Document.prototype.querySelectorAll=function(...args){queries++;return documentQuery.apply(this,args);};
  env.Element.prototype.querySelectorAll=function(...args){queries++;return elementQuery.apply(this,args);};
  env.getComputedStyle=function(...args){styles++;return computedStyle.apply(this,args);};
  return {get queries(){return queries;},get styles(){return styles;},
    clear(){queries=styles=0;},
    restore(){env.Document.prototype.querySelectorAll=documentQuery;env.Element.prototype.querySelectorAll=elementQuery;env.getComputedStyle=computedStyle;}};
}

test('initial hand focus ignores the camera button, numbers select without committing and confirmation is explicit',()=>{
  const h=setup();try {
    document.querySelector('[data-camera-stop]').focus();
    assert.equal(h.controls.remoteRefresh().label,'c1');
    assert.equal(h.state.selection,null,'Observing the initial focus must not select a card');
    assert.equal(document.querySelectorAll('.remote-focus').length,1);
    assert.equal(h.commands.length,0);
    assert.equal(h.controls.remoteDigit(3),true);
    assert.equal(h.state.selection.id,'c3');
    assert.equal(h.commands.length,0);
    h.controls.remoteConfirm();
    assert.deepEqual(h.commands,[{kind:'card',id:'c3',target:'e1'}]);
  }finally{h.close();}
});
test('up from hand selects enemies, preserves the pending card and commits the precise highlighted enemy',()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);h.controls.remoteNavigate('up');
    assert.equal(h.controls.remoteInfo().group,'敌人');
    assert.equal(h.state.selection.id,'c4');
    h.controls.remoteNavigate('right');
    assert.equal(h.controls.remoteInfo().label,'敌人二');
    h.controls.remoteConfirm();
    assert.equal(h.commands[0].target,'e2');
    assert.equal(h.commands[0].id,'c4');
    h.controls.remoteNavigate('down');
    assert.equal(h.controls.remoteInfo().label,'c4');
  }finally{h.close();}
});
test('moving from the initial highlighted card to enemies selects it before precise target confirmation',()=>{
  const h=setup();try {
    assert.equal(h.controls.remoteRefresh().label,'c1');
    assert.equal(h.state.selection,null);
    h.controls.remoteNavigate('up');
    assert.equal(h.state.selection.id,'c1');
    assert.equal(h.commands.length,0);
    h.controls.remoteNavigate('right');h.controls.remoteConfirm();
    assert.deepEqual(h.commands,[{kind:'card',id:'c1',target:'e2'}]);
  }finally{h.close();}
});
test('a passively recovered adjacent card can immediately move to enemies and play',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(3);h.controls.remoteConfirm();
    h.state.busy=true;h.renderHand(h.store.hand.value.filter(card=>card.uid!=='c3'));
    h.state.busy=false;await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'c4');
    assert.equal(h.state.selection,null);
    h.controls.remoteNavigate('up');h.controls.remoteNavigate('right');h.controls.remoteConfirm();
    assert.deepEqual(h.commands,[{kind:'card',id:'c3',target:'e1'},{kind:'card',id:'c4',target:'e2'}]);
  }finally{h.close();}
});
test('an unplayable highlighted card clears an older selection when moving to enemies',()=>{
  const h=setup();try {
    h.renderHand([h.store.hand.value[1],...h.store.hand.value.filter(card=>card.uid!=='c2')]);
    h.store.selectCard('c4');
    assert.equal(h.controls.remoteRefresh().label,'c2');
    assert.equal(h.state.selection.id,'c4','Passive highlighting must leave game selection unchanged');
    h.controls.remoteNavigate('up');
    assert.equal(h.state.selection,null);
    h.controls.remoteNavigate('right');h.controls.remoteConfirm();
    assert.equal(h.commands.length,0);
  }finally{h.close();}
});
test('a passively restored potion is selected when moving into enemy targets',()=>{
  const h=setup();try {
    h.controls.remoteRefresh();h.controls.remoteNavigate('up');h.controls.remoteNavigate('up');
    assert.equal(h.controls.remoteInfo().group,'药水');
    h.store.cancelSelection();h.controls.remoteReset({preserveFocus:true});
    assert.equal(h.controls.remoteRefresh().group,'药水');
    assert.equal(h.state.selection,null);
    h.controls.remoteNavigate('down');h.controls.remoteNavigate('right');h.controls.remoteConfirm();
    assert.deepEqual(h.commands,[{kind:'potion',index:0,target:'e2'}]);
  }finally{h.close();}
});
test('unplayable cards cannot commit an earlier selection and cards beyond five remain reachable',()=>{
  const h=setup();try {
    h.controls.remoteDigit(1);h.controls.remoteDigit(2);h.controls.remoteConfirm();
    assert.equal(h.commands.length,0);
    assert.equal(h.state.selection,null);
    h.controls.remoteDigit(5);for(let i=0;i<7;i++)h.controls.remoteNavigate('right');
    assert.equal(h.controls.remoteInfo().label,'c12');
    h.controls.remoteConfirm();assert.equal(h.commands[0].id,'c12');
  }finally{h.close();}
});
test('modal scope traps gestures and exposes range adjustment with input events',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);
    document.body.insertAdjacentHTML('beforeend','<div role="dialog"><button id="back">返回</button><input type="range" min="0" max="1" step=".1" value=".5"></div>');
    h.state.pauseOpen=true;await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().group,'当前窗口');
    assert.equal(h.controls.remoteDigit(3),false);
    h.controls.remoteNavigate('right');
    const slider=document.querySelector('input');let changes=0;slider.addEventListener('input',()=>changes++);
    h.controls.remoteNavigate('right');assert.equal(slider.value,'0.6');
    h.controls.remoteNavigate('left');assert.equal(slider.value,'0.5');assert.equal(changes,2);
    assert.equal(h.commands.length,0);
  }finally{h.close();}
});
test('busy, hidden pages and detached targets cannot dispatch stale actions',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);h.state.busy=true;
    assert.equal(h.controls.remoteConfirm(),false);
    assert.equal(h.controls.remoteNavigate('left'),false);
    assert.equal(h.controls.remoteInfo().count,0);
    h.state.busy=false;await Vue.nextTick();
    h.controls.remoteDigit(3);document.querySelector('[data-card-uid="c3"]').remove();
    assert.equal(h.controls.remoteInfo().count,0);
    h.controls.remoteRefresh();assert.equal(document.querySelector('.remote-focus')?.dataset.cardUid,'c4');
    Object.defineProperty(document,'visibilityState',{value:'hidden',configurable:true});
    assert.equal(h.controls.remoteConfirm(),false);assert.equal(h.controls.remoteDigit(4),false);
    assert.equal(h.commands.length,0);
  }finally{h.close();}
});
test('menu and disabled choice ordinals remain consistent and real keyboard use clears remote highlight',()=>{
  const h=setup('menu');try {
    h.root.innerHTML='<div data-input-group="tools"><button>工具</button></div><div data-input-group="menu"><button class="mode-card">模式一</button><button class="mode-card" disabled>模式二</button><button class="mode-card">模式三</button></div>';
    assert.equal(h.controls.remoteRefresh().label,'模式一');
    assert.equal(h.controls.remoteDigit(2),false);
    h.controls.remoteDigit(3);assert.equal(h.controls.remoteInfo().label,'模式三');
    h.controls.handleKey(new window.KeyboardEvent('keydown',{key:'ArrowLeft',cancelable:true}));
    assert.equal(document.querySelectorAll('.remote-focus').length,0);
    const keyboardFocus=document.activeElement;
    h.controls.remoteRefresh();
    assert.equal(document.activeElement,keyboardFocus,'Camera observations must preserve the keyboard focus');
    h.controls.remoteReset();h.root.innerHTML='<div data-input-group="choices"><button data-choice-index="0" disabled>不能选</button><button data-choice-index="1">可选</button></div>';
    h.store.screen.value='route';h.store.choices.value=[{index:0},{index:1}];
    assert.equal(h.controls.remoteDigit(1),false);assert.equal(h.controls.remoteDigit(2),true);
    assert.equal(h.state.selection.index,1);assert.equal(h.commands.length,0);
  }finally{h.close();}
});

test('busy transitions keep the same card UID across DOM replacement without selecting it again',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);
    h.controls.remoteConfirm();
    assert.equal(h.state.selection,null);
    const selected=h.selections.length;
    h.state.busy=true;
    assert.equal(document.querySelectorAll('.remote-focus').length,0);
    const cards=h.store.hand.value;
    h.renderHand([cards[11],cards[3],...cards.filter(card=>!['c12','c4'].includes(card.uid))]);
    h.state.busy=false;
    await Vue.nextTick();
    assert.equal(h.controls.remoteInfo().count,0,'Reading must not restore or mutate focus');
    assert.equal(h.controls.remoteRefresh().label,'c4');
    assert.equal(h.controls.remoteInfo().index,2,'UID takes precedence over the previous position');
    assert.equal(document.activeElement.dataset.cardUid,'c4');
    for(let i=0;i<10;i++)h.controls.remoteInfo();
    assert.equal(h.selections.length,selected,'Camera status polling must not select the played card again');
    assert.equal(h.state.selection,null);
    assert.equal(h.commands.length,1);
    h.controls.remoteConfirm();
    assert.equal(h.commands[1].id,'c4');
  }finally{h.close();}
});

test('a removed card moves focus to its next neighbour and removing the last card moves left',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);
    h.controls.remoteConfirm();
    h.state.busy=true;
    h.renderHand(h.store.hand.value.filter(card=>card.uid!=='c4'));
    h.state.busy=false;
    await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'c5');
    assert.equal(h.state.selection,null);
    // Refreshing the surviving UID also updates its ordinal before a later removal.
    h.renderHand(h.store.hand.value.filter(card=>card.uid!=='c1'));
    assert.equal(h.controls.remoteRefresh().label,'c5');
    assert.equal(h.controls.remoteInfo().index,3);
    h.renderHand(h.store.hand.value.filter(card=>card.uid!=='c5'));
    assert.equal(h.controls.remoteRefresh().label,'c6');
    while(h.controls.remoteInfo().label!=='c12')h.controls.remoteNavigate('right');
    h.state.busy=true;
    h.renderHand(h.store.hand.value.filter(card=>card.uid!=='c12'));
    h.state.busy=false;
    await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'c11');
  }finally{h.close();}
});

test('rearming a gesture keeps enemy and hand group memories through busy and turn changes',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(5);
    h.controls.remoteNavigate('up');h.controls.remoteNavigate('right');
    assert.equal(h.state.target,'e2');
    h.state.busy=true;
    h.controls.remoteReset({preserveFocus:true}); // Camera scene-context reset.
    assert.equal(h.controls.remoteConfirm(),false);
    h.store.combat.value.turn++;
    h.state.busy=false;
    h.controls.remoteReset({preserveFocus:true});
    await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'敌人二');
    assert.equal(h.state.selection.id,'c5');
    assert.equal(h.state.target,'e2');
    h.controls.remoteConfirm();
    assert.deepEqual(h.commands,[{kind:'card',id:'c5',target:'e2'}]);
    h.controls.remoteNavigate('down');
    assert.equal(h.controls.remoteInfo().label,'c5');
  }finally{h.close();}
});

test('nested dialogs isolate actions and closing them restores their parent and the previous hand UID',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);
    document.body.insertAdjacentHTML('beforeend','<div role="dialog" id="pause"><button id="resume">继续</button><input id="volume" type="range" value="50"></div>');
    h.state.pauseOpen=true;await Vue.nextTick();
    h.controls.remoteRefresh();h.controls.remoteNavigate('right');
    assert.equal(document.activeElement.id,'volume');
    document.body.insertAdjacentHTML('beforeend','<div role="dialog" id="help"><button disabled>不可用</button><button id="help-close">关闭帮助</button></div>');
    let clicks=0;document.getElementById('help-close').addEventListener('click',()=>clicks++);
    h.state.helpOpen=true;await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'关闭帮助');
    assert.equal(h.controls.remoteInfo().count,1);
    assert.equal(h.controls.remoteDigit(1),false);
    h.controls.remoteConfirm();assert.equal(clicks,1);assert.equal(h.commands.length,0);
    document.getElementById('help').remove();h.state.helpOpen=false;await Vue.nextTick();
    h.controls.remoteRefresh();assert.equal(document.activeElement.id,'volume');
    document.getElementById('pause').remove();h.state.pauseOpen=false;await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'c4');
    assert.equal(h.state.selection.id,'c4');
    h.controls.remoteConfirm();assert.equal(h.commands[0].id,'c4');
  }finally{h.close();}
});

test('a new session or screen discards old focus while an explicit reset clears group memory',async()=>{
  const h=setup();try {
    h.controls.remoteDigit(5);h.state.sessionId='two';await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'c1');
    h.controls.remoteDigit(5);h.controls.remoteReset();
    assert.equal(h.controls.remoteInfo().count,0);
    assert.equal(h.controls.remoteRefresh().label,'c1');
    h.controls.remoteDigit(4);
    h.root.innerHTML='<div data-input-group="choices"><button data-choice-index="0">第一条路线</button><button data-choice-index="1">第二条路线</button></div>';
    h.store.screen.value='route';h.store.choices.value=[{index:0},{index:1}];await Vue.nextTick();
    assert.equal(h.controls.remoteRefresh().label,'第一条路线');
    h.controls.remoteDigit(2);assert.equal(h.controls.remoteInfo().label,'第二条路线');
  }finally{h.close();}
});

test('remoteInfo is a pure read even before initialization or after a target detaches',()=>{
  const h=setup();try {
    const before=document.activeElement;
    for(let i=0;i<3;i++)assert.equal(h.controls.remoteInfo().count,0);
    assert.equal(document.activeElement,before);assert.equal(h.state.selection,null);
    assert.equal(document.querySelectorAll('.remote-focus').length,0);
    h.controls.remoteDigit(3);
    const selected=h.state.selection, selections=h.selections.length;
    document.querySelector('[data-card-uid="c3"]').remove();
    for(let i=0;i<3;i++)assert.equal(h.controls.remoteInfo().count,0);
    assert.equal(h.state.selection,selected);assert.equal(h.selections.length,selections);
    assert.equal(document.querySelectorAll('.remote-focus').length,0);
    assert.equal(h.commands.length,0);
  }finally{h.close();}
});

test('stationary remote frames reuse the DOM snapshot without rescanning or recomputing visibility',()=>{
  const h=setup(),work=observeDomWork(h.dom.window);try {
    h.controls.remoteRefresh();assert.ok(work.queries>0,'First observation must discover the real DOM');
    work.clear();
    for(let frame=0;frame<200;frame++) {
      assert.equal(h.controls.remoteRefresh().label,'c1');
      assert.equal(h.controls.remoteInfo().count,12);
    }
    assert.equal(work.queries,0,'Static camera frames must never query the whole DOM again');
    assert.equal(work.styles,0,'Static camera frames must never recompute every target visibility');
    assert.equal(h.state.selection,null);assert.equal(h.commands.length,0);
  }finally{work.restore();h.close();}
});

test('focus classes, visual transforms, pointer cursor decoration and live labels do not invalidate candidates',()=>{
  const h=setup(),work=observeDomWork(h.dom.window);try {
    h.controls.remoteRefresh();work.clear();
    for(let step=0;step<12;step++)h.controls.remoteNavigate(step%2?'left':'right');
    assert.equal(work.queries,0,'Moving the highlight must not invalidate its own target list');
    const card=document.querySelector('[data-card-uid="c1"]');
    card.style.transform='translateY(-4px)';card.style.outline='2px solid gold';
    card.removeAttribute('aria-label');card.textContent='新的可见标签';
    document.elementFromPoint=()=>card;
    const clock=h.dom.window.performance.now();
    for(let seq=1;seq<=20;seq++)h.controls.pointerFrame({phase:'move',seq,timestamp_ms:clock+seq,
      stream_id:'decoration',x:.4,y:.5,tracking:true,pinched:false});
    assert.equal(h.controls.remoteInfo().label,'新的可见标签');
    assert.equal(work.queries,0,'A cursor and label rendering must not invalidate game candidates');
    work.clear();for(let frame=0;frame<20;frame++)h.controls.remoteRefresh();
    assert.equal(work.queries,0);assert.equal(work.styles,0);
  }finally{work.restore();h.close();}
});

test('a view replacing visual classes can restore the highlight without selecting or creating an invalidation loop',()=>{
  const h=setup(),work=observeDomWork(h.dom.window);try {
    h.controls.remoteRefresh();const card=document.querySelector('[data-card-uid="c1"]');
    card.className='card-slot picked';
    assert.equal(h.controls.remoteInfo().label,'c1');
    assert.equal(card.classList.contains('remote-focus'),false,'Status reads never change visual state');
    work.clear();h.controls.remoteRefresh();assert.equal(card.classList.contains('remote-focus'),true);
    for(let frame=0;frame<30;frame++)h.controls.remoteRefresh();
    assert.equal(work.queries,0);assert.equal(h.state.selection,null);assert.equal(h.selections.length,0);
  }finally{work.restore();h.close();}
});

for(const [name,disable,enable] of [
  ['disabled',el=>el.disabled=true,el=>el.disabled=false],
  ['aria-disabled',el=>el.setAttribute('aria-disabled','true'),el=>el.removeAttribute('aria-disabled')],
  ['hidden',el=>el.hidden=true,el=>el.hidden=false],
  ['inert',el=>el.setAttribute('inert',''),el=>el.removeAttribute('inert')],
  ['aria-hidden',el=>el.setAttribute('aria-hidden','true'),el=>el.removeAttribute('aria-hidden')],
  ['display',el=>el.style.display='none',el=>el.style.display=''],
  ['visibility',el=>el.style.visibility='hidden',el=>el.style.visibility=''],
  ['dead class',el=>el.classList.add('dead'),el=>el.classList.remove('dead')],
])test(`cached targets synchronously respect ${name} and become reachable after it clears`,()=>{
  const h=setup(),work=observeDomWork(h.dom.window);try {
    h.controls.remoteDigit(3);const card=document.querySelector('[data-card-uid="c3"]');
    work.clear();disable(card);
    assert.equal(h.controls.remoteInfo().count,0,'The observer microtask must not be required for safety');
    assert.ok(work.queries>0,'Operational changes must invalidate candidates');
    assert.equal(h.controls.activateElement(card),false);
    assert.equal(h.controls.remoteDigit(3),false);
    assert.equal(h.commands.length,0);
    enable(card);assert.equal(h.controls.remoteRefresh().label,'c3');
    h.controls.remoteConfirm();assert.equal(h.commands[0].id,'c3');
  }finally{work.restore();h.close();}
});

test('visibility inherited from ancestors, class rules and viewport changes invalidate the snapshot',()=>{
  const h=setup(),work=observeDomWork(h.dom.window);try {
    const hand=document.querySelector('[data-input-group="hand"]');
    h.controls.remoteDigit(3);hand.setAttribute('inert','');
    assert.equal(h.controls.remoteInfo().count,0);assert.equal(h.controls.remoteDigit(3),false);
    hand.removeAttribute('inert');assert.equal(h.controls.remoteRefresh().label,'c3');
    document.head.insertAdjacentHTML('beforeend','<style>.concealed-by-rule {display:none}</style>');
    hand.classList.add('concealed-by-rule');assert.equal(h.controls.remoteInfo().count,0);
    hand.classList.remove('concealed-by-rule');assert.equal(h.controls.remoteRefresh().label,'c3');
    work.clear();h.dom.window.dispatchEvent(new window.Event('resize'));
    assert.equal(h.controls.remoteRefresh().label,'c3');assert.ok(work.queries>0);
    work.clear();h.controls.remoteRefresh();assert.equal(work.queries,0);
  }finally{work.restore();h.close();}
});

test('DOM-only modal changes invalidate the scope and an empty top dialog never exposes background controls',()=>{
  const h=setup();try {
    h.controls.remoteDigit(4);
    document.body.insertAdjacentHTML('beforeend','<div role="dialog" id="first"><button id="inside">窗口按钮</button></div>');
    assert.equal(h.controls.remoteInfo().count,0);assert.equal(h.controls.remoteRefresh().label,'窗口按钮');
    document.body.insertAdjacentHTML('beforeend','<div role="dialog" id="top"><button disabled>不能操作</button></div>');
    assert.equal(h.controls.remoteRefresh().count,0);assert.equal(h.controls.remoteConfirm(),false);
    assert.equal(h.controls.remoteDigit(1),false);assert.equal(h.commands.length,0);
    document.getElementById('top').hidden=true;
    assert.equal(h.controls.remoteRefresh().label,'窗口按钮');
    document.getElementById('first').remove();
    assert.equal(h.controls.remoteRefresh().label,'c4');
    h.controls.remoteConfirm();assert.equal(h.commands[0].id,'c4');
  }finally{h.close();}
});

test('semantic menu targets retain original ordinals and long hands scroll the actual focused card',()=>{
  const h=setup('menu');try {
    h.root.innerHTML='<div data-input-group="menu"><button data-game-mode="a">模式甲</button><button data-game-mode="b" disabled>模式乙</button><button data-game-mode="c">模式丙</button></div>';
    assert.equal(h.controls.remoteRefresh().label,'模式甲');
    assert.equal(h.controls.remoteDigit(2),false);assert.equal(h.controls.remoteDigit(3),true);
    assert.equal(h.controls.remoteInfo().label,'模式丙');
    h.controls.handleKey(new window.KeyboardEvent('keydown',{key:'1',cancelable:true}));
    assert.equal(document.activeElement.textContent,'模式甲');
  }finally{h.close();}
  const combat=setup();try {
    const last=document.querySelector('[data-card-uid="c12"]');let scrolls=0;
    last.scrollIntoView=options=>{scrolls++;assert.equal(options.inline,'nearest');};
    combat.controls.remoteDigit(5);for(let n=0;n<7;n++)combat.controls.remoteNavigate('right');
    assert.equal(document.activeElement,last);assert.equal(scrolls,1);
  }finally{combat.close();}
});

test('keyboard entry prefers the page main group before header tools and then cycles other groups',()=>{
  for(const [screen,group] of [['menu','menu'],['route','choices'],['combat','hand']]) {
    const h=setup(screen);try {
      h.root.innerHTML=`<a class="skip-link" href="#main">跳到游戏</a>
        <nav data-input-group="tools"><button id="header-tool">工具</button></nav>
        <main id="main" data-input-group="${group}"><button id="primary">主要操作</button><button>第二项</button></main>
        <aside data-input-group="camera"><button id="camera-tool">摄像头设置</button></aside>`;
      const tab=()=>h.controls.handleKey(new window.KeyboardEvent('keydown',{key:'Tab',cancelable:true}));
      tab();assert.equal(document.activeElement.id,'primary',screen);
      tab();assert.equal(document.activeElement.id,'camera-tool');
      tab();assert.equal(document.activeElement.id,'header-tool');
      tab();assert.equal(document.activeElement.id,'primary');
      assert.equal(h.commands.length,0);
    }finally{h.close();}
  }
});

test('pointer capture still rejects replays, busy transitions and disabled releases after module extraction',async()=>{
  const h=setup();try {
    let clock=0;h.dom.window.performance.now=()=>clock;
    const button=document.getElementById('tool');let clicks=0;
    button.addEventListener('click',()=>clicks++);document.elementFromPoint=()=>button;
    const packet=(phase,seq,pinched=phase==='down',extra={})=>({phase,seq,pinched,timestamp_ms:clock,
      stream_id:'pointer-regression',x:.3,y:.4,tracking:true,...extra});
    assert.equal(h.controls.pointerFrame(packet('down',1)),false,'A fresh stream must first see an open hand');
    h.controls.pointerFrame(packet('move',2));h.controls.pointerFrame(packet('down',3));
    h.controls.pointerFrame(packet('up',4));assert.equal(clicks,1);
    assert.equal(h.controls.pointerFrame(packet('up',4)),false);assert.equal(clicks,1);
    h.controls.pointerFrame(packet('move',5));h.controls.pointerFrame(packet('down',6));
    h.state.busy=true;h.state.busy=false;await Vue.nextTick();
    assert.equal(h.controls.pointerFrame(packet('up',7)),false);assert.equal(clicks,1);
    h.controls.pointerFrame(packet('move',8));h.controls.pointerFrame(packet('down',9));
    button.disabled=true;h.controls.pointerFrame(packet('up',10));assert.equal(clicks,1);
    button.disabled=false;h.controls.pointerFrame(packet('move',11));h.controls.pointerFrame(packet('down',12));
    clock=500;assert.equal(h.controls.pointerFrame(packet('up',13,false,{timestamp_ms:0})),false);
    assert.equal(clicks,1,'An old release must remain stale after the split');
    h.controls.destroy();assert.equal(h.controls.pointerFrame(packet('move',14)),false);
    assert.equal(document.querySelector('.hand-cursor'),null);
  }finally{h.close();}
});

test('replacing a captured card or opening a dialog during a drag cannot commit a stale release',()=>{
  for(const replaceCard of [true,false]) {
    const h=setup();try {
      h.dom.window.performance.now=()=>0;
      h.store.hand.value.find(card=>card.uid==='c3').targeted=true;
      const card=document.querySelector('[data-card-uid="c3"]');let hit=card;
      const enemy=document.querySelector('[data-enemy-id="e2"]');document.elementFromPoint=()=>hit;
      const packet=(phase,seq,x=.3,pinched=phase!=='up'&&phase!=='move')=>({phase,seq,pinched,
        timestamp_ms:0,stream_id:'drag-regression',x,y:.4,tracking:true});
      h.controls.pointerFrame(packet('move',1));h.controls.pointerFrame(packet('down',2));
      hit=enemy;h.controls.pointerFrame(packet('move',3,.7,true));
      assert.equal(h.state.selection.id,'c3');
      if(replaceCard)card.replaceWith(card.cloneNode(true));
      else document.body.insertAdjacentHTML('beforeend','<div role="dialog"><button>弹层</button></div>');
      assert.equal(h.controls.pointerFrame(packet('up',4,.7)),false);
      assert.equal(h.commands.length,0);assert.equal(h.state.selection,null);
    }finally{h.close();}
  }
});

for (const changeScreen of [false,true]) {
test(`camera numeric confirmation preserves release protection across ${changeScreen?'screen changes':'busy frames'}`,async()=>{
  const h=setup(),env=h.dom.window;
  let clock=0,nextFrame=null,points=handPose(),camera;
  const track=new env.EventTarget();track.stop=()=>{};track.getSettings=()=>({deviceId:'fixture'});
  const media={getTracks:()=>[track],getVideoTracks:()=>[track]};
  Object.defineProperty(env.navigator,'mediaDevices',{value:{getUserMedia:async()=>media}});
  const video={currentTime:0,readyState:4,srcObject:null,play:async()=>{}};
  const detector={close(){},async detect(){
    return {landmarks:[points.map(([x,y,z])=>({x:1-x,y,z}))],handedness:[[{categoryName:'Left',score:.99}]]};
  }};
  async function frames(pose,count=1) {
    for(let i=0;i<count;i++) {
      points=pose;clock+=50;video.currentTime+=.05;
      const frame=nextFrame;nextFrame=null;
      assert.ok(frame,'Camera must schedule the next fixture frame');
      await frame();
    }
  }
  try {
    camera=createCameraGesture(h.store,h.controls,{environment:env,controlStyle:'numbers',now:()=>clock,
      requestFrame:callback=>{nextFrame=callback;return 1;},cancelFrame:()=>{nextFrame=null;},
      detectorFactory:async()=>detector});
    camera.attach(video,null);await camera.start();
    for(let i=0;!camera.state.controlling && i<30;i++)await frames(handPose());
    assert.equal(camera.state.controlling,true);
    await frames(handPose(3),12);
    assert.equal(h.controls.remoteInfo().label,'c3');
    await frames(handPose(1,{pinch:true}),4);
    assert.deepEqual(h.commands,[{kind:'card',id:'c3',target:'e1'}]);
    const selected=h.selections.length;
    h.state.busy=true;h.renderHand(h.store.hand.value.filter(card=>card.uid!=='c3'));
    await frames(handPose(1,{pinch:true}),4);
    if(changeScreen) {
      h.store.choices.value=Array.from({length:6},(_,index)=>({index}));
      h.root.innerHTML=`<div data-input-group="choices">${h.store.choices.value.map(choice=>
        `<button data-choice-index="${choice.index}">奖励${choice.index+1}</button>`).join('')}</div>`;
      h.store.screen.value='reward';
    }
    h.state.busy=false;
    await frames(handPose(1,{pinch:true}),4);
    const recovered=changeScreen?'奖励1':'c4';
    assert.equal(camera.state.remoteTarget,recovered);
    await frames(handPose(1),3); // A brief release pose must not consume the stable-pose protection.
    await frames(handPose(),12);
    assert.equal(h.controls.remoteInfo().label,recovered,'Opening after confirmation must not choose the fifth item');
    assert.equal(h.selections.length,selected);
    assert.equal(h.commands.length,1,'A held pinch crossing busy cannot submit twice');
    await frames(handPose(changeScreen?2:1),12);
    assert.equal(h.controls.remoteInfo().label,changeScreen?'奖励2':'c1','A deliberate new digit must still work after release');
  }finally{camera?.destroy();h.close();}
});
}

test('native log summaries stay actionable while skip destinations do not capture gameplay input',()=>{
  const h=setup();let targets;
  try {
    const destination=document.createElement('main');destination.tabIndex=-1;
    destination.innerHTML='<details><summary>战报</summary><p>上一回合记录</p></details>';
    h.root.appendChild(destination);
    targets=createTargets();
    const summary=destination.querySelector('summary');
    assert.equal(targets.items().includes(destination),false);
    assert.equal(targets.items().includes(summary),true);
    summary.focus();h.controls.handleKey(new window.KeyboardEvent('keydown',{key:'Enter',cancelable:true}));
    assert.equal(destination.querySelector('details').open,true);
    h.controls.handleKey(new window.KeyboardEvent('keydown',{key:'Enter',cancelable:true}));
    assert.equal(destination.querySelector('details').open,false);
  }finally{targets?.destroy();h.close();}
});
