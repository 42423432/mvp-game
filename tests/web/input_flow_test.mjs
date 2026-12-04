// Unified keyboard/pointer regression against the real API, plus deterministic drag fixtures.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { JSDOM } from 'jsdom';
import { startTestServer } from './helpers/web_test_server.mjs';

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../frontend/webview');
const testServer = await startTestServer({base:process.argv[2]||process.env.WEB_BASE});
const BASE = testServer.base;
const nodeFetch = globalThis.fetch;
const dom = new JSDOM('<!doctype html><div id="app"></div>', { url: BASE, runScripts: 'dangerously', pretendToBeVisual: true });
dom.window.eval(fs.readFileSync(path.join(WEB, 'vendor/vue.global.prod.js'), 'utf8'));
globalThis.window = dom.window;
globalThis.document = dom.window.document;
globalThis.Vue = dom.window.Vue;
globalThis.fetch = (url, init) => nodeFetch(new URL(url, BASE), init);
Math.random = () => .000021;
const failures = [];
dom.window.addEventListener('error', (event) => failures.push(String(event.error || event.message)));
const { store, controls, cameraGesture } = await import(pathToFileURL(path.join(WEB, 'app.js')));
const { api } = await import(pathToFileURL(path.join(WEB, 'api.js')));
const tick = async () => { await Vue.nextTick(); await new Promise((r) => setTimeout(r, 5)); };
async function until(condition) {
  const deadline = Date.now()+5000;
  while (!condition()) {
    assert.ok(Date.now() < deadline, 'Timed out waiting for UI/backend');
    await new Promise((r) => setTimeout(r, 15));
  }
  await tick();
}
function key(key, extra = {}) {
  window.dispatchEvent(new window.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...extra }));
}
const originalCommand = api.command;
const checks = [];
try {
  assert.equal(cameraGesture.state.controlStyle,'remote');
  cameraGesture.state.enabled=true;await tick();
  document.querySelector('[data-camera-style="numbers"]').click();await tick();
  assert.equal(cameraGesture.state.controlStyle,'numbers');
  assert.equal(document.querySelector('[data-camera-style="numbers"]').getAttribute('aria-pressed'),'true');
  document.querySelector('[data-camera-style="pointer"]').click();
  assert.equal(cameraGesture.state.controlStyle,'pointer');
  document.querySelector('[data-camera-style="remote"]').click();
  cameraGesture.state.enabled=false;await tick();
  checks.push('default remote mode and in-game style selector');
  let cameraRequests = 0;
  Object.defineProperty(window.navigator, 'mediaDevices', { configurable:true, value:{
    async getUserMedia(constraints) {
      cameraRequests += 1;
      assert.equal(constraints.audio, false);
      throw Object.assign(new Error('Denied in test'), { name:'NotAllowedError' });
    },
  } });
  document.querySelector('[data-camera-toggle]').click();
  await until(() => cameraRequests === 1 && !cameraGesture.state.loading);
  assert.match(document.querySelector('.camera-mode-error').textContent, /权限/);
  assert.equal(cameraGesture.state.enabled, false);
  document.querySelector('[data-camera-stop]').click();
  await tick();
  assert.equal(document.querySelector('.camera-mode-panel').style.display, 'none');
  assert.equal(store.state.browserGestureActive, false);
  checks.push('in-game camera mode button, permission error and close');
  key('B');
  assert.equal(store.state.deckOpen, false, 'Title screen has no hidden deck modal');
  key('Tab');
  assert.ok(document.activeElement.classList.contains('mode-scroll'), 'Menu must be keyboard reachable');
  key('Enter');
  await until(() => !store.state.busy && !store.state.menu);
  checks.push('keyboard menu start');
  for (let i=0; store.screen.value !== 'combat' && i<12; i++) {
    const options = store.choices.value;
    const choice = options.find((item) => item.kind === 'battle') || options.find((item) => item.enabled !== false);
    assert.ok(choice, 'Run must have a reachable choice');
    const position = options.indexOf(choice)+1;
    key(String(position));
    assert.equal(store.state.selection?.kind, 'choice');
    key('Enter');
    await until(() => !store.state.busy && !store.state.selection);
  }
  assert.equal(store.screen.value, 'combat');
  const index = store.hand.value.findIndex((card) => card.playable);
  const playedBefore = store.session.value.stats.cards_played;
  key(String(index+1));
  assert.equal(store.session.value.stats.cards_played, playedBefore, 'Digits must not play cards');
  assert.equal(store.state.selection?.kind, 'card');
  key('T');
  key('Enter');
  await until(() => !store.state.busy && store.session.value.stats.cards_played === playedBefore+1);
  key('Enter', { repeat: true });
  await tick();
  assert.equal(store.session.value.stats.cards_played, playedBefore+1);
  checks.push('select -> target -> confirm, no repeated key submission');

  const selectable = store.hand.value.findIndex((card) => card.playable);
  key(String(selectable+1));
  key('Escape');
  assert.equal(store.state.selection, null);
  assert.equal(store.state.pauseOpen, false);
  key('Escape'); await tick();
  assert.equal(store.state.pauseOpen, true);
  const turn = store.combat.value.turn;
  key('1'); key('E');
  assert.equal(store.state.selection, null);
  assert.equal(store.combat.value.turn, turn);
  key('Escape'); await tick();
  assert.equal(store.state.pauseOpen, false);
  key('E'); await tick();
  assert.equal(store.state.confirmEndTurn, true);
  key('Enter', { repeat: true });
  assert.equal(store.combat.value.turn, turn);
  key('Enter');
  await until(() => !store.state.busy && !store.state.confirmEndTurn);
  assert.equal(store.combat.value.turn, turn+1);
  checks.push('layered Escape, modal isolation, end-turn confirmation');

  key('B'); await tick();
  assert.equal(store.state.deckOpen, true);
  key('Tab');
  assert.ok(document.querySelector('.deck-sheet').contains(document.activeElement));
  key('1');
  assert.equal(store.state.selection, null);
  key('Escape'); await tick();
  key('H'); await tick();
  assert.equal(store.state.helpOpen, true);
  key('Escape'); await tick();
  checks.push('deck/help focus scope');

  store.openPause(); await tick();
  const settingsButton = [...document.querySelectorAll('.overlay button')].find((button) => button.textContent === '设置');
  settingsButton.click(); await tick();
  const slider = document.querySelector('input[type="range"]');
  slider.focus(); key('Tab');
  assert.ok(document.querySelector('.overlay').contains(document.activeElement), 'Tab from a slider must stay in the modal');
  key('Escape'); await tick(); // settings -> pause menu
  key('Escape'); await tick(); // pause -> combat

  const realHand = store.state.view.combat.hand;
  const sample = realHand.find((card) => card.playable);
  store.state.view.combat.hand = Array.from({ length: 12 }, (_, i) => ({ ...sample, uid: `long-hand-${i}` }));
  await tick();
  key('9'); key('ArrowRight');
  assert.equal(document.activeElement.dataset.cardUid, 'long-hand-9');
  key('ArrowRight'); key('ArrowRight');
  assert.equal(document.activeElement.dataset.cardUid, 'long-hand-11');
  store.cancelSelection();
  store.state.view.combat.hand = realHand;
  await tick();
  checks.push('navigation reaches all twelve hand cards');

  // Preserve the API boundary while using a two-enemy fixture to inspect the exact drop command.
  const fixture = JSON.parse(JSON.stringify(store.state.view));
  fixture.combat.enemies = [fixture.combat.enemies[0], { ...fixture.combat.enemies[0], id: 'drop-target', name: '落点敌人' }];
  fixture.combat.hand = [{ ...fixture.combat.hand.find((card) => card.playable), targeted: true }];
  store.state.view = fixture;
  await tick();
  const commands = [];
  api.command = async (_session, command) => {
    commands.push(command);
    return { state: JSON.parse(JSON.stringify(fixture)), events: [] };
  };
  controls.remoteReset();
  controls.remoteDigit(1);
  controls.remoteNavigate('up');controls.remoteNavigate('right');
  assert.equal(document.querySelector('.remote-focus').dataset.enemyId,'drop-target');
  assert.equal(commands.length,0,'Remote navigation may select a target but cannot play a card');
  controls.remoteConfirm();await tick();
  assert.equal(commands.length,1);
  assert.equal(commands[0].payload.target_id,'drop-target');
  commands.length=0;controls.remoteReset();store.cancelSelection();await tick();
  checks.push('remote card selection -> enemy focus -> precise target confirmation');
  let hit = document.querySelector('[data-card-uid]');
  document.elementFromPoint = () => hit;
  let seq = 0;
  function frame(phase, x=.2, y=.7, options={}) {
    return controls.pointerFrame({ type: 'pointer', stream_id: 'test-pointer', seq: ++seq,
      timestamp_ms: seq*40, x, y, phase, tracking: true, pinched: phase === 'down' || (phase === 'move' && !!options.held), ...options });
  }
  frame('move'); frame('down'); frame('up');
  assert.equal(store.state.selection?.kind, 'card');
  assert.equal(commands.length, 0, 'Pinch selects a card before execution');
  store.cancelSelection();
  frame('move'); frame('down'); frame('move', .7, .3, { held: true });
  hit = document.querySelector('[data-enemy-id="drop-target"]');
  frame('up', .7, .3);
  await tick();
  assert.equal(commands.length, 1);
  assert.equal(commands[0].payload.target_id, 'drop-target', 'Drag must use the drop target rather than the old selection');
  const count = commands.length;
  hit = document.querySelector('[data-card-uid]');
  frame('move'); frame('down'); frame('move', .5, .4, { held: true });
  frame('cancel', .5, .4, { tracking: false, pinched: false });
  frame('up');
  assert.equal(commands.length, count);
  assert.equal(store.state.selection, null);
  frame('move'); frame('down');
  store.openHelp(); await tick();
  frame('up');
  assert.equal(commands.length, count, 'Opening a modal must cancel old presses');
  store.closeHelp(); await tick();
  hit = document.querySelector('[data-card-uid]');
  frame('move'); frame('down'); frame('move', .5, .4, { held:true });
  key('T');
  hit = document.querySelector('[data-enemy-id="drop-target"]');
  frame('up', .7, .3);
  assert.equal(commands.length, count, 'Switching to keyboard must cancel a pending drag');
  Object.defineProperty(document, 'visibilityState', { configurable:true, value:'hidden' });
  frame('move'); frame('down'); frame('up');
  assert.equal(commands.length, count, 'Hidden pages must not consume camera actions');
  Object.defineProperty(document, 'visibilityState', { configurable:true, value:'visible' });
  hit = [...document.querySelectorAll('.input-tools button')].find((button) => button.textContent.includes('操作帮助'));
  frame('move', .2, .1); frame('down', .2, .1);
  frame('move', .23, .1, { held:true }); frame('up', .23, .1);
  assert.equal(store.state.helpOpen, true, 'Movement within an ordinary captured button must not become a drag');
  store.closeHelp(); await tick();
  checks.push('pinch click, exact drag target, loss/modal cancellation');

  store.openPause(); await tick();
  [...document.querySelectorAll('[role="dialog"] button')].find(button => button.textContent === '设置').click();
  await tick();
  const volumeRange = document.querySelector('input[type="range"]');
  const originalVolume = store.state.settings.volume;
  volumeRange.getBoundingClientRect = () => ({ left: 0, width: window.innerWidth-1 });
  hit = volumeRange;
  frame('move', .2, .3); frame('down', .2, .3); frame('move', .8, .3, { held:true });
  assert.equal(store.state.settings.volume, .8, 'Pinching the ink settings slider updates volume');
  frame('cancel', .8, .3, { tracking:false, pinched:false });
  assert.equal(store.state.settings.volume, originalVolume, 'Lost tracking rolls back an unfinished slider drag');
  frame('move', .2, .3); frame('down', .2, .3); frame('up', .75, .3);
  assert.equal(store.state.settings.volume, .75, 'Releasing the slider commits the final position');
  key('Escape'); await tick(); key('Escape'); await tick();
  store.updateSettings({ volume: originalVolume });
  checks.push('pinch slider update, commit and loss rollback inside settings');

  const streamResponse = await nodeFetch(BASE+'/pointer/stream');
  const reader = streamResponse.body.getReader();
  await reader.read(); // initial SSE comment; subscriptions are never replayed
  const valid = { type:'pointer', stream_id:`bridge-${Date.now()}`, seq:1, timestamp_ms:100,
    x:.5, y:.5, phase:'move', tracking:true, pinched:false };
  const response = await nodeFetch(BASE+'/pointer', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(valid) });
  assert.equal(response.status, 202);
  assert.equal((await response.json()).accepted, true);
  const streamed = new TextDecoder().decode((await reader.read()).value);
  assert.ok(streamed.includes(valid.stream_id), 'POST packet must reach the SSE subscriber');
  await reader.cancel();
  const duplicate = await nodeFetch(BASE+'/pointer', { method:'POST', body:JSON.stringify(valid) });
  assert.equal((await duplicate.json()).accepted, false);
  const bad = await nodeFetch(BASE+'/pointer', { method:'POST', body:JSON.stringify({...valid, x:2}) });
  assert.equal(bad.status, 400);
  checks.push('HTTP -> SSE pointer delivery, validation and duplicate suppression');
  api.command = originalCommand;
  store.state.view = (await api.state(store.state.sessionId)).state;
  store.cancelSelection();
  await tick();
  // Drive the remainder of a real classic run through the public keyboard interface.
  for (let step=0; step<250 && !['victory','defeat'].includes(store.screen.value); step++) {
    if (store.screen.value === 'combat') {
      const cardIndex = store.hand.value.findIndex((card) => card.playable);
      if (cardIndex >= 0) {
        if (cardIndex < 9) key(String(cardIndex+1));
        else { document.querySelectorAll('[data-card-uid]')[cardIndex].focus(); key('Enter'); }
        key('Enter');
      } else { key('E'); await tick(); key('Enter'); }
    } else {
      const options = store.choices.value;
      const choice = options.find((item) => item.kind === 'leave' && item.enabled !== false) || options.find((item) => item.enabled !== false);
      assert.ok(choice, 'Every noncombat screen must have a keyboard path');
      const position = options.indexOf(choice);
      if (position < 9) { key(String(position+1)); key('Enter'); }
      else { document.querySelectorAll('[data-choice-index]')[position].focus(); key('Enter'); }
    }
    await until(() => !store.state.busy);
  }
  assert.ok(['victory','defeat'].includes(store.screen.value), 'Keyboard-only run must reach its result screen');
  checks.push(`keyboard-only classic run -> ${store.screen.value}`);
  store.toMenu(); await tick();
  [...document.querySelectorAll('.menu-links button')].find((button) => button.textContent === '设置').click();
  await tick();
  assert.ok(document.querySelector('.menu-panel'));
  key('Escape'); await tick();
  assert.equal(document.querySelector('.menu-panel'), null, 'Escape must close inline menu settings');
  checks.push('menu settings return and no invisible deck state');
  controls.remoteReset();controls.remoteDigit(1);controls.remoteConfirm();
  await until(()=>!store.state.busy && !store.state.menu);
  for(let step=0;step<250 && !['victory','defeat'].includes(store.screen.value);step++) {
    if(store.screen.value==='combat') {
      const index=store.hand.value.findIndex(card=>card.playable);
      if(index>=0) {
        controls.remoteDigit(Math.min(5,index+1));
        for(let pos=4;pos<index;pos++)controls.remoteNavigate('right');
        if(store.hand.value[index].targeted)controls.remoteNavigate('up');
        controls.remoteConfirm();
      }else {
        for(let attempt=0;attempt<7 && controls.remoteInfo().group!=='回合与确认';attempt++)controls.remoteNavigate('down');
        assert.equal(controls.remoteInfo().group,'回合与确认');
        for(let attempt=0;attempt<6 && controls.remoteInfo().label!=='终回合';attempt++)controls.remoteNavigate('right');
        assert.equal(controls.remoteInfo().label,'终回合');
        controls.remoteConfirm();await tick();
        assert.equal(store.state.confirmEndTurn,true);
        controls.remoteConfirm();
      }
    }else {
      const options=store.choices.value;
      const choice=options.find(item=>item.kind==='leave' && item.enabled!==false) || options.find(item=>item.enabled!==false);
      assert.ok(choice,'Every noncombat screen must have a remote path');
      const index=options.indexOf(choice);
      if(index<5)controls.remoteDigit(index+1);
      else {
        controls.remoteDigit(1);
        for(let attempt=0;attempt<options.length && document.querySelector('.remote-focus')?.dataset.choiceIndex!==String(choice.index);attempt++)controls.remoteNavigate('right');
      }
      controls.remoteConfirm();
    }
    await until(()=>!store.state.busy);
  }
  assert.ok(['victory','defeat'].includes(store.screen.value),'Remote-only run must reach its result screen');
  checks.push(`remote-only classic run -> ${store.screen.value}`);
  assert.deepEqual(failures, []);
  console.log(JSON.stringify({ passed: checks }, null, 2));
} finally {
  cameraGesture.destroy();
  api.command = originalCommand;
  controls.destroy();
  dom.window.close();
  await testServer.close();
}
