import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
import {CharacterRig} from '../../frontend/webview/views/character-rig.js';
import {PortraitImage} from '../../frontend/webview/components/portrait-image.js';
import {PLAYER_PORTRAIT} from '../../frontend/webview/portraits.js';
import {PlayerPanel} from '../../frontend/webview/views/combat/player-panel.js';
import {MenuView} from '../../frontend/webview/views/menu.js';
import {createStore} from '../../frontend/webview/store.js';
import {api} from '../../frontend/webview/api.js';

// Reuse one Vue runtime: compiled component templates must not cross runtime instances.
const dom=new JSDOM('',{url:'http://127.0.0.1',runScripts:'dangerously'});
dom.window.eval(fs.readFileSync(new URL('../../frontend/webview/vendor/vue.global.prod.js',import.meta.url),'utf8'));
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.Vue=dom.window.Vue;
test.after(()=>dom.window.close());

function mount(component,props={}) {
  const host=document.createElement('div');document.body.appendChild(host);
  const state=Vue.reactive({src:PLAYER_PORTRAIT.src,fallback:PLAYER_PORTRAIT.fallback,alt:PLAYER_PORTRAIT.name,...props});
  const app=Vue.createApp({render(){return Vue.h(component,state);}});
  app.mount(host);
  return {host,state,close(){app.unmount();host.remove();}};
}
async function fail(host) {
  const image=host.querySelector('img');assert.ok(image,'An image must exist before its error event');
  image.dispatchEvent(new dom.window.Event('error'));await Vue.nextTick();
  return image;
}
const variants=[['still portrait',PortraitImage,{}],['animated rig',CharacterRig,
  {target:'player',store:Vue.markRaw({state:{settings:{reducedMotion:true},charImpulse:{}}})}]];

for(const [name,component,props] of variants) {
  test(`${name} attempts new art, then the legacy image, then a glyph without retry loops`,async()=>{
    const h=mount(component,props);try {
      assert.equal(h.host.querySelector('img').getAttribute('src'),PLAYER_PORTRAIT.src);
      await fail(h.host);
      assert.equal(h.host.querySelector('img').getAttribute('src'),PLAYER_PORTRAIT.fallback);
      const old=await fail(h.host);
      assert.equal(h.host.querySelector('img'),null);
      assert.equal(h.host.querySelector('.portrait-glyph,.rig-glyph').textContent,'提');
      old.dispatchEvent(new dom.window.Event('error'));await Vue.nextTick();
      assert.equal(h.host.querySelector('img'),null);
    }finally{h.close();}
  });
  test(`${name} restarts its load sequence when either source URL changes`,async()=>{
    const h=mount(component,props);try {
      await fail(h.host);await fail(h.host);
      h.state.src='/assets/characters/player-next.png';await Vue.nextTick();
      assert.equal(h.host.querySelector('img').getAttribute('src'),h.state.src);
      await fail(h.host);
      assert.equal(h.host.querySelector('img').getAttribute('src'),PLAYER_PORTRAIT.fallback);
      h.state.fallback='/assets/generated/player-alternate.png';await Vue.nextTick();
      assert.equal(h.host.querySelector('img').getAttribute('src'),h.state.src);
      await fail(h.host);
      assert.equal(h.host.querySelector('img').getAttribute('src'),h.state.fallback);
      await fail(h.host);assert.equal(h.host.querySelector('img'),null);
    }finally{h.close();}
  });
  test(`${name} does not reload an identical fallback URL`,async()=>{
    const h=mount(component,{...props,fallback:PLAYER_PORTRAIT.src});try {
      await fail(h.host);assert.equal(h.host.querySelector('img'),null);
    }finally{h.close();}
  });
}

test('enemies without an authored fallback retain their original error-to-glyph behaviour',async()=>{
  const h=mount(CharacterRig,{...variants[1][2],src:'/assets/generated/enemy_golem.png',fallback:'',alt:'泥偶',target:'enemy'});
  try {await fail(h.host);assert.equal(h.host.querySelector('img'),null);assert.equal(h.host.querySelector('.rig-glyph').textContent,'泥');}
  finally{h.close();}
});

test('menu and battle use the same authored hero and fallback with no game-rule changes',async()=>{
  const original=api.health;api.health=async()=>({modes:['classic','daily','endless']});
  const store=createStore();
  store.state.menu=false;
  store.state.view={screen:'combat',session:{hp:60,max_hp:60,potions:[]},combat:{energy:3,max_energy:3,statuses:[],piles:{draw:5,discard:0,exhaust:0}}};
  const mounted=[];
  try {
    for(const component of [MenuView,PlayerPanel]) {
      const host=document.createElement('div');document.body.appendChild(host);
      const app=Vue.createApp(component,{store:Vue.markRaw(store)});app.mount(host);mounted.push({app,host});
      await Vue.nextTick();
      assert.equal(host.querySelector('img').getAttribute('src'),PLAYER_PORTRAIT.src);
      await fail(host);
      assert.equal(host.querySelector('img').getAttribute('src'),PLAYER_PORTRAIT.fallback);
    }
    assert.equal(mounted[1].host.querySelector('.hero-name').textContent,PLAYER_PORTRAIT.name);
    assert.equal(store.session.value.hp,60);assert.equal(store.combat.value.energy,3);
    assert.match(mounted[0].host.textContent,/ink-v8-lantern-art/);
  }finally {for(const {app,host} of mounted){app.unmount();host.remove();}store.destroy();api.health=original;}
});
