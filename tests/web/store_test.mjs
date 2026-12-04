import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
import {createStore, normalizeKind} from '../../frontend/webview/store.js';
import {input} from '../../frontend/webview/input.js';
import {createApi} from '../../frontend/webview/api.js';

const vueSource = fs.readFileSync(new URL('../../frontend/webview/vendor/vue.global.prod.js', import.meta.url), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));
function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => {resolve = yes; reject = no;});
  return {promise, resolve, reject};
}
function clock() {
  let time = 0, sequence = 0;
  const jobs = new Map(), cancelled = [];
  return {
    now:() => time,
    setTimeout(callback, milliseconds) {const id = ++sequence; jobs.set(id, {callback, at:time + milliseconds}); return id;},
    clearTimeout(id) {if (jobs.has(id)) cancelled.push(jobs.get(id).callback); jobs.delete(id);},
    get pending() {return jobs.size;},
    deliverCancelled() {for (const callback of cancelled.splice(0)) callback();},
    advance(milliseconds) {
      const end = time + milliseconds;
      while (jobs.size) {
        const [id, job] = [...jobs].sort((a,b) => a[1].at - b[1].at || a[0] - b[0])[0];
        if (job.at > end) break;
        time = job.at; jobs.delete(id); job.callback();
      }
      time = end;
    },
  };
}
function view({screen = 'combat', floor = 1, turn = 1, hand = true} = {}) {
  const card = {uid:'c1', card_id:'elbow', name:'肘击', type:'技能', rarity:'uncommon', art:'custom_face',
    playable:true, targeted:true};
  return {screen, session:{floor, seed:21, mode:'classic', deck:[card], potions:[{index:0, id:'p1', name:'药水', usable:true}]},
    combat:screen === 'combat' ? {turn, enemies:[{id:'e1', name:'深渊领主', def_id:'depth_lord', alive:true}],
      hand:hand ? [card] : [], pile_cards:{draw:[card], discard:[], exhaust:[]}} : null,
    choices:[], story:null};
}
function setup(options = {}) {
  const dom = new JSDOM('<!doctype html><html><body><button>确认</button></body></html>',
    {url:'http://localhost/', runScripts:'outside-only'});
  dom.window.eval(vueSource);
  globalThis.window = dom.window; globalThis.document = dom.window.document;
  if (options.profile) window.localStorage.setItem('carddepths.profile', JSON.stringify(options.profile));
  const calls = {create:[], command:[], state:[], sounds:[], samples:[]};
  const handlers = {
    create:options.create || (() => ({session_id:'run-1', state:view()})),
    command:options.command || (() => ({state:view(), events:[]})),
    state:options.state || (() => ({state:view()})),
  };
  const api = Object.fromEntries(['create','command','state'].map(name => [name, async (...args) => {
    calls[name].push(args); return handlers[name](...args);
  }]));
  const fakeClock = clock();
  const audio = {configure() {}, sampleDuration:() => 1.5,
    play:name => calls.sounds.push(name), playSample:name => calls.samples.push(name)};
  const store = createStore({api, audio, clock:fakeClock, random:() => .123,
    vue:dom.window.Vue, document:dom.window.document});
  return {store, calls, handlers, api, clock:fakeClock, dom,
    close() {store.destroy(); dom.window.close();}};
}
const playedEvents = [
  {kind:'card_played', card:'elbow', name:'肘击'},
  {kind:'damage', target:'e1', amount:18, hp_loss:18},
  {kind:'reshuffle', amount:3},
];
async function play(h) {
  assert.equal(h.store.selectCard('c1'), true);
  assert.equal(h.store.commitSelection(), true);
  await settle();
}

test('computed card presentation preserves DTOs, progression and input state contracts', async t => {
  const h = setup({profile:{xp:250}}); t.after(() => h.close());
  await h.store.start();
  assert.deepEqual(h.calls.create.map(args => args.slice(0,3)), [['classic',123000,3]]);
  assert.ok(h.calls.create[0][3].signal instanceof AbortSignal);
  assert.equal(h.store.hand.value[0].kind, 'skill');
  assert.equal(h.store.hand.value[0].frameRarity, 'uncommon');
  assert.equal(h.store.hand.value[0].kindIcon, 'shield');
  assert.equal(h.store.state.view.combat.hand[0].kind, undefined);
  assert.equal(h.store.deck.value[0].kindLabel, '技能');
  assert.equal(h.store.pileCards.value.draw[0].kind, 'skill');
  assert.equal(normalizeKind(' 能力 '), 'power');
  for (const field of ['gestureSelectedIndex','gesturePotionMode','browserGestureActive','pointerTracking','pointerReason'])
    assert.ok(field in h.store.state, field);
  h.store.state.view.combat = {};
  assert.deepEqual([...h.store.hand.value], []);
  assert.deepEqual([...h.store.enemies.value], []);
});

test('destroying a pending start prevents response, error and persistence writes', async t => {
  for (const reject of [false,true]) {
    const pending = deferred();
    const h = setup({create:() => pending.promise}); t.after(() => h.close());
    const request = h.store.start();
    await h.store.start();
    assert.equal(h.calls.create.length, 1, 'A second click cannot create a second session');
    h.store.destroy();
    const stopped = JSON.stringify(h.store.state);
    if (reject) pending.reject(new Error('late failure'));
    else pending.resolve({session_id:'late-run', state:view()});
    await request;
    assert.equal(JSON.stringify(h.store.state), stopped);
    assert.equal(h.dom.window.localStorage.getItem('carddepths.run'), null);
    assert.equal(h.clock.pending, 0);
  }
});

test('feedback keeps the played artwork, sounds and their visible expiry', async t => {
  const h = setup({command:() => ({state:view({hand:false}), events:playedEvents})}); t.after(() => h.close());
  await h.store.start();
  await play(h);
  assert.equal(h.store.state.showcase.art, 'custom_face', 'Artwork comes from the hand before the response replaces it');
  assert.equal(h.store.state.floats[0].text, '18');
  assert.equal(h.store.state.charImpulse.e1.kind, 'hurt');
  assert.ok(h.store.state.fx.some(effect => effect.effect === 'crit-burst'));
  assert.deepEqual(h.calls.samples, ['elbow']);
  assert.ok(h.calls.sounds.includes('shuffle'));
  assert.equal(h.store.state.banner, '废牌堆重新洗牌');
  h.clock.advance(900);
  assert.equal(h.store.state.floats.length, 0);
  assert.equal(h.store.state.shake, false);
  assert.equal(h.store.state.shuffling, false);
  assert.ok(h.store.state.showcase);
  h.clock.advance(250);
  assert.deepEqual(h.calls.samples, ['elbow','quote']);
  assert.equal(h.store.state.banner, '');
  h.clock.advance(3000);
  assert.equal(h.store.state.showcase, null);
  assert.equal(h.store.state.floorShow || h.store.state.bossShow || h.store.state.turnShow, false);
  assert.equal(h.clock.pending, 0);
});

test('destroy clears every feedback timer and late queued callbacks cannot play a quote', async t => {
  const h = setup({command:() => ({state:view(), events:playedEvents})}); t.after(() => h.close());
  await h.store.start(); await play(h);
  assert.ok(h.clock.pending > 0);
  h.store.destroy();
  assert.equal(h.clock.pending, 0);
  const stopped = JSON.stringify(h.store.state);
  h.clock.deliverCancelled(); h.clock.advance(10000);
  assert.deepEqual(h.calls.samples, ['elbow']);
  assert.equal(JSON.stringify(h.store.state), stopped);
  assert.equal(h.store.state.floats.length + h.store.state.fx.length, 0);
  assert.equal(h.store.state.banner, '');
  assert.equal(h.store.state.showcase, null);
});

test('menu navigation invalidates an old command while a newly started run stays authoritative', async t => {
  const pending = deferred();
  const h = setup({command:() => pending.promise}); t.after(() => h.close());
  await h.store.start();
  h.store.selectCard('c1'); h.store.commitSelection();
  h.store.toMenu();
  h.handlers.create = () => ({session_id:'run-2', state:view({floor:2})});
  await h.store.start();
  pending.resolve({state:view({screen:'victory', floor:99}), events:playedEvents});
  await settle(); h.clock.deliverCancelled();
  assert.equal(h.store.state.sessionId, 'run-2');
  assert.equal(h.store.screen.value, 'combat');
  assert.equal(h.store.session.value.floor, 2);
  assert.equal(h.store.state.profile.xp, 0);
  assert.deepEqual(h.calls.samples, []);
  assert.equal(h.store.state.log.length, 0);
  assert.equal(JSON.parse(h.dom.window.localStorage.getItem('carddepths.run')).sessionId, 'run-2');
});

test('returning to menu cancels delayed feedback and a new run starts without stale overlays', async t => {
  const h = setup({command:() => ({state:view(), events:playedEvents})}); t.after(() => h.close());
  await h.store.start(); await play(h);
  h.store.toMenu();
  assert.equal(h.clock.pending, 0);
  assert.equal(h.store.state.shake || h.store.state.shuffling || h.store.state.floorShow, false);
  await h.store.start();
  h.clock.deliverCancelled();
  assert.equal(h.store.state.floorShow, true, 'A cancelled old callback cannot clear the new entrance');
  h.clock.advance(1200);
  assert.deepEqual(h.calls.samples, ['elbow']);
});

test('unknown POST results trigger one GET reconciliation and never replay the command', async t => {
  const uncertain = Object.assign(new Error('connection lost'), {uncertain:true});
  const h = setup({command:() => {throw uncertain;}, state:() => ({state:view({turn:2})})}); t.after(() => h.close());
  await h.store.start(); await play(h);
  assert.equal(h.calls.command.length, 1);
  assert.equal(h.calls.state.length, 1);
  assert.equal(h.store.combat.value.turn, 2);
  assert.equal(h.store.state.needsRecovery, false);
  assert.equal(h.store.state.error, '已重新同步，请确认本次操作结果');
  h.clock.advance(10000); await settle();
  assert.equal(h.calls.command.length, 1);
});

test('failed reconciliation blocks further submissions until explicit GET recovery succeeds', async t => {
  const uncertain = Object.assign(new Error('timeout'), {uncertain:true});
  const h = setup({command:() => {throw uncertain;}, state:() => {throw new Error('offline');}}); t.after(() => h.close());
  await h.store.start(); await play(h);
  assert.equal(h.store.state.needsRecovery, true);
  assert.equal(h.store.selectCard('c1'), false);
  h.store.handleIntent(input.playCard('c1','e1'));
  assert.equal(h.calls.command.length, 1);
  h.handlers.state = () => ({state:view({turn:3})});
  assert.equal(await h.store.recover(), true);
  assert.equal(h.calls.state.length, 2);
  assert.equal(h.calls.command.length, 1);
  assert.equal(h.store.state.needsRecovery, false);
  assert.equal(h.store.combat.value.turn, 3);
  assert.equal(h.store.selectCard('c1'), true);
});

test('a recovery response cannot write after store destruction', async t => {
  const pending = deferred();
  const h = setup({state:() => pending.promise}); t.after(() => h.close());
  await h.store.start();
  const recovering = h.store.recover();
  h.store.destroy();
  const stopped = JSON.stringify(h.store.state);
  pending.resolve({state:view({screen:'victory',floor:99})});
  await recovering;
  assert.equal(JSON.stringify(h.store.state), stopped);
});

test('explicit confirmation submits once and finished-run XP cannot be awarded twice', async t => {
  const pending = deferred();
  const h = setup({command:() => pending.promise, state:() => ({state:view({screen:'victory',floor:3})})});
  t.after(() => h.close());
  await h.store.start();
  assert.equal(h.store.selectCard('c1'), true);
  assert.equal(h.store.commitSelection(), true);
  assert.equal(h.store.commitSelection(), false);
  assert.equal(h.calls.command.length, 1);
  pending.resolve({state:view({screen:'victory',floor:3}), events:[]});
  await settle();
  assert.equal(h.store.state.profile.xp, 80);
  assert.equal(h.store.state.lastAward.gained, 80);
  await h.store.recover();
  assert.equal(h.store.state.profile.xp, 80);
  assert.equal(h.store.state.profile.runs, 1);
});

test('disposed public actions cannot restart transport or mutate UI and preferences', async t => {
  const h = setup(); t.after(() => h.close());
  await h.store.start(); h.store.destroy();
  const stopped = JSON.stringify(h.store.state);
  await h.store.start(); await h.store.resume(); await h.store.recover();
  h.store.openHelp(); h.store.openPause(); h.store.openDeck(); h.store.toMenu(); h.store.abandon();
  h.store.selectCard('c1'); h.store.requestEndTurn(); h.store.updateSettings({muted:true});
  h.store.markOtherTab(); h.store.handleIntent(input.playCard('c1','e1'));
  assert.equal(JSON.stringify(h.store.state), stopped);
  assert.equal(h.calls.create.length, 1);
  assert.equal(h.calls.command.length + h.calls.state.length, 0);
});

test('transport method replacement stays live and a known rejection neither retries nor resynchronizes', async t => {
  const h = setup(); t.after(() => h.close());
  await h.store.start();
  let attempts = 0;
  h.api.command = async () => {attempts += 1; throw new Error('这张牌现在打不出');};
  await play(h);
  h.clock.advance(10000); await settle();
  assert.equal(attempts, 1);
  assert.equal(h.calls.state.length, 0);
  assert.equal(h.store.state.needsRecovery, false);
  assert.equal(h.store.state.busy, false);
  assert.equal(h.store.state.error, '这张牌现在打不出');
});

test('daily starts omit a client seed and resuming the saved run performs only a GET', async t => {
  const daily = view({floor:2}); daily.session.mode = 'daily';
  const h = setup({create:() => ({session_id:'daily-run', state:daily}), state:() => ({state:daily})});
  t.after(() => h.close());
  await h.store.start('daily');
  assert.deepEqual(h.calls.create.map(args => args.slice(0,3)), [['daily',null,1]]);
  h.store.toMenu();
  await h.store.resume();
  assert.equal(h.store.state.sessionId, 'daily-run');
  assert.equal(h.store.state.mode, 'daily');
  assert.equal(h.store.session.value.floor, 2);
  assert.equal(h.calls.create.length, 1);
  assert.deepEqual(h.calls.state.map(args => args.slice(0,1)), [['daily-run']]);
  assert.ok(h.calls.state[0][1].signal instanceof AbortSignal);
  assert.equal(h.calls.command.length, 0);
});

test('leaving a store aborts real API requests and releases transport timers', async t => {
  for (const action of ['start','resume','command','recover','reconcile']) {
    for (const leave of ['toMenu','destroy']) {
      await t.test(`${action} / ${leave}`, async t => {
        const h = setup(); t.after(() => h.close());
        const seen = [];
        let held = false;
        Object.assign(h.api, createApi({clock:h.clock, fetch:async (url, {method, signal}) => {
          seen.push({url, method, signal, held});
          if (held && action === 'reconcile' && method === 'POST') throw new Error('connection lost');
          if (held) return new Promise((resolve, reject) => {
            signal.addEventListener('abort', () => reject(new Error('aborted')), {once:true});
          });
          return new Response(JSON.stringify({session_id:'transport-run', state:view(), events:[]}),
            {headers:{'Content-Type':'application/json'}});
        }}));
        if (action !== 'start') {
          await h.store.start();
          h.clock.advance(10000);
          if (action === 'resume') h.store.toMenu();
        }
        held = true;
        let request;
        if (action === 'start') request = h.store.start();
        else if (action === 'resume') request = h.store.resume();
        else if (action === 'recover') request = h.store.recover();
        else {
          h.store.selectCard('c1');
          h.store.commitSelection();
        }
        await settle();
        const pending = seen.at(-1);
        assert.equal(pending.held, true);
        assert.equal(pending.signal.aborted, false);
        assert.equal(h.clock.pending, 1, 'Only the held transport timeout remains');
        const attempted = seen.length;
        h.store[leave]();
        const stopped = JSON.stringify(h.store.state);
        assert.equal(pending.signal.aborted, true, 'The fetch receives the store cancellation');
        await request; await settle();
        assert.equal(h.clock.pending, 0, 'Aborting releases createApi’s own timeout');
        assert.equal(JSON.stringify(h.store.state), stopped, 'Cancellation cannot write an error or recovery state');
        assert.equal(seen.length, attempted, 'Cancellation never sends a new recovery GET or repeats a POST');
        assert.ok(seen.filter(call => !call.held).every(call => !call.signal.aborted),
          'Completed requests have already left the store request registry');
      });
    }
  }
});
