import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM,VirtualConsole} from 'jsdom';
import {createGame} from '../../frontend/webview/app/create-game.js';
import {api} from '../../frontend/webview/api.js';
import {ScreenOutlet} from '../../frontend/webview/app/screen-outlet.js';

const dom=new JSDOM('<div id="app"></div>',{url:'http://127.0.0.1',runScripts:'dangerously',pretendToBeVisual:true});
dom.window.eval(fs.readFileSync(new URL('../../frontend/webview/vendor/vue.global.prod.js',import.meta.url),'utf8'));
test.after(()=>dom.window.close());

function setup() {
  dom.window.document.body.innerHTML='<div id="app"></div>';
  globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.Vue=dom.window.Vue;
  const original=api.health;api.health=async()=>({modes:['classic','daily','endless']});
  const game=createGame();
  return {dom,game,close(){game.destroy();api.health=original;}};
}
test('shell gives the camera a separate dock, isolates modal backgrounds, and unmounts cleanly',async()=>{
  const h=setup();try {
    await Vue.nextTick();
    assert.ok(document.querySelector('.app-header .input-tools'));
    assert.ok(document.querySelector('.game-main .menu-stage'));
    assert.ok(document.querySelector('.game-dock .camera-mode-panel'));
    assert.equal(document.querySelector('.game-dock').style.display,'none');
    h.game.camera.state.enabled=true;await Vue.nextTick();
    assert.ok(document.querySelector('.game-shell.has-input-dock'));
    assert.equal(document.querySelector('.game-main').contains(document.querySelector('.camera-mode-panel')),false);
    h.game.store.openHelp();await Vue.nextTick();
    assert.equal(document.querySelector('.game-main').hasAttribute('inert'),true);
    assert.equal(document.querySelector('.game-dock').hasAttribute('inert'),true);
    assert.ok(document.querySelector('[role="dialog"]'));
    h.game.store.closeHelp();await Vue.nextTick();
    assert.equal(document.querySelector('.game-main').hasAttribute('inert'),false);
    h.game.destroy();h.game.destroy();
    assert.equal(document.getElementById('app').children.length,0);
  }finally{h.close();}
});
test('an interrupted command exposes a recovery action without offering automatic replay',async()=>{
  const h=setup();try {
    h.game.store.state.needsRecovery=true;let recovered=0;
    h.game.store.recover=()=>{recovered++;};await Vue.nextTick();
    document.querySelector('.recovery-notice button').click();
    assert.equal(recovered,1);
    h.game.store.openHelp();await Vue.nextTick();
    assert.equal(document.querySelector('.recovery-notice'),null,'Recovery must not float above a modal');
  }finally{h.close();}
});

test('remote center feedback stays visible while the camera preview is folded',async()=>{
  const h=setup();try {
    Object.assign(h.game.camera.state,{enabled:true,controlling:true,previewVisible:false,
      remotePhase:'return',remoteOffset:[1,-.1],remoteProgress:.5});
    await Vue.nextTick();
    const meter=document.querySelector('.camera-steering');
    assert.ok(meter);
    assert.equal(meter.dataset.remotePhase,'return');
    assert.match(meter.textContent,/回到中框/);
    assert.equal(meter.querySelector('progress').value,50);
    assert.equal(document.querySelector('.camera-mode-preview').style.display,'none');
    h.game.camera.state.remotePhase='ready';await Vue.nextTick();
    assert.match(meter.textContent,/可以移动/);
    h.game.camera.setControlStyle('pointer');await Vue.nextTick();
    assert.equal(document.querySelector('.camera-steering'),null);
  }finally{h.close();}
});
test('every linked feature stylesheet exists and parses without CSS errors',()=>{
  const errors=[];
  const virtualConsole=new VirtualConsole();virtualConsole.on('jsdomError',error=>errors.push(error.message));
  const dom=new JSDOM('',{virtualConsole});
  try {
    const html=fs.readFileSync(new URL('../../frontend/webview/index.html',import.meta.url),'utf8');
    const paths=[...html.matchAll(/<link\s+rel="stylesheet"\s+href="([^"]+)"/g)].map(match=>match[1]);
    assert.ok(paths.length>=6);
    for(const path of paths) {
      const css=fs.readFileSync(new URL(`../../frontend/webview/${path}`,import.meta.url),'utf8');
      const style=dom.window.document.createElement('style');style.textContent=css;dom.window.document.head.appendChild(style);
      assert.ok(style.sheet,`${path} must parse as a stylesheet`);
    }
    assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('a failed screen is contained and changing screens recovers the outlet',async()=>{
  globalThis.Vue=dom.window.Vue;
  const host=dom.window.document.createElement('div');dom.window.document.body.appendChild(host);
  const store={screen:Vue.ref('combat'),choices:Vue.ref([]),state:{},toMenu(){this.screen.value='menu';}};
  const component={...ScreenOutlet,components:{
    CombatView:{render(){throw new Error('broken screen');}},
    MenuView:{template:'<div data-recovered>菜单已恢复</div>'},
  }};
  const application=Vue.createApp(component,{store:Vue.markRaw(store)});
  try {
    application.mount(host);await Vue.nextTick();
    assert.ok(host.querySelector('[role="alert"]'));
    store.screen.value='menu';await Vue.nextTick();
    assert.ok(host.querySelector('[data-recovered]'));
    assert.equal(host.querySelector('[role="alert"]'),null);
  }finally{application.unmount();host.remove();}
});

test('a queued gesture auto-start cannot reopen a disposed application',async()=>{
  for(const dispose of ['destroy','pagehide']) {
    dom.window.document.body.innerHTML='<div id="app"></div>';
    dom.window.history.replaceState({},'', '/?input=gesture');
    globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.Vue=dom.window.Vue;
    const original=api.health;api.health=async()=>({modes:['classic']});
    let starts=0;
    const camera={state:Vue.reactive({enabled:false}),start(){starts++;},stop(){},destroy(){},attach(){}};
    const game=createGame({camera});
    try {
      if(dispose==='destroy')game.destroy();else dom.window.dispatchEvent(new dom.window.Event('pagehide'));
      await Vue.nextTick();assert.equal(starts,0,dispose);
      assert.equal(dom.window.document.getElementById('app').children.length,0,dispose);
    }finally{game.destroy();api.health=original;dom.window.history.replaceState({},'','/');}
  }
});
