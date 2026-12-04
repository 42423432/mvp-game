// Composition root for session transport, presentation and input state.
import {api as defaultApi} from './api.js';
import * as defaultAudio from './audio.js';
import {applySettings, loadSettings, saveSettings} from './settings.js';
import {describeRun, forgetRun, loadRunPointer, rememberRun} from './session.js';
import {awardRun, levelInfo, loadProfile, saveProfile} from './profile.js';
import {initialState} from './state/initial.js';
import {createViews} from './state/model.js';
import {createLifecycle} from './state/lifecycle.js';
import {createFeedback} from './state/feedback.js';
import {createInteraction} from './state/interaction.js';

export {normalizeKind} from './state/model.js';

export function createStore(options = {}) {
  const {reactive, computed} = options.vue || globalThis.Vue;
  const client = options.api || defaultApi;
  const audio = options.audio || defaultAudio;
  const random = options.random || Math.random;
  const lifecycle = createLifecycle(options.clock || globalThis);
  const requests = new Set();
  const pointer = loadRunPointer();
  const state = reactive(initialState({pointer, settings:loadSettings(), profile:loadProfile(),
    continueInfo:describeRun(pointer)}));
  const views = createViews(state, computed);
  const {session, screen, aliveEnemies} = views;
  const feedback = createFeedback({state, views, audio, lifecycle});
  const interaction = createInteraction({state, views, send, isActive:lifecycle.isActive,
    document:options.document || globalThis.document});

  applySettings(state.settings);
  audio.configure(state.settings);

  async function request(method, ...args) {
    const controller = new AbortController();
    requests.add(controller);
    try {
      return await client[method](...args, {signal:controller.signal});
    } finally {
      requests.delete(controller);
    }
  }

  function abortRequests() {
    for (const controller of requests) controller.abort();
    requests.clear();
  }

  function invalidate() {
    // Rejected abort promises must see an expired generation before their catch runs.
    lifecycle.invalidate();
    abortRequests();
  }

  function refreshPointer() {
    state.pointer = loadRunPointer();
    state.continueInfo = describeRun(state.pointer);
  }

  function remember() {
    if (!lifecycle.isActive() || state.menu || !state.sessionId) return;
    if (screen.value === 'victory' || screen.value === 'defeat') {
      forgetRun();
      refreshPointer();
      return;
    }
    rememberRun({sessionId:state.sessionId, mode:state.mode,
      floor:session.value.floor || 1, savedAt:lifecycle.now()});
    refreshPointer();
  }

  function awardProfileIfFinished() {
    if (!lifecycle.isActive() || !state.view || !state.sessionId) return;
    const screenName = state.view.screen;
    if (!['victory','defeat'].includes(screenName)) return;
    const result = awardRun(state.profile, {sessionId:state.sessionId,
      floor:session.value.floor || 0, victory:screenName === 'victory'});
    if (!result.gained) return;
    state.profile = result.profile;
    saveProfile(state.profile);
    state.lastAward = {gained:result.gained, level:result.info.level, leveled:result.leveled};
  }

  function sync(payload) {
    if (!lifecycle.isActive()) return;
    interaction.cancelSelection();
    state.confirmEndTurn = false;
    state.view = payload.state || payload;
    if (!lifecycle.isActive()) return;
    feedback.syncStaging();
    if (!state.target || !aliveEnemies.value.some(enemy => enemy.id === state.target))
      state.target = aliveEnemies.value[0]?.id || null;
    remember();
    awardProfileIfFinished();
  }

  function prepareRun() {
    invalidate();
    feedback.reset();
    interaction.cancelSelection();
    state.confirmEndTurn = state.helpOpen = false;
    state.error = '';
    state.log = [];
    state.turn = 0;
    state.lastAward = null;
    state.pauseOpen = state.deckOpen = false;
    state.needsRecovery = false;
    state.busy = true;
    return lifecycle.capture();
  }

  async function start(mode = state.mode) {
    if (!lifecycle.isActive() || state.busy) return;
    const token = prepareRun();
    try {
      // Daily owns its seed on the backend. Every POST is attempted exactly once.
      const seed = mode === 'daily' ? null : Math.floor(random() * 1_000_000);
      const created = await request('create', mode, seed, levelInfo(state.profile.xp).level);
      if (!lifecycle.isCurrent(token)) return;
      state.sessionId = created.session_id;
      state.mode = mode;
      state.seed = (created.state?.session || {}).seed ?? seed;
      state.menu = false;
      sync(created);
    } catch (error) {
      if (lifecycle.isCurrent(token)) state.error = error.uncertain ?
        '开局结果尚未确认，请检查连接后再操作' : error.message;
    } finally {
      if (lifecycle.isCurrent(token)) state.busy = false;
    }
  }

  async function resume() {
    if (!lifecycle.isActive() || state.busy) return;
    const saved = loadRunPointer();
    if (!saved) {state.error = '没有可继续的对局'; return;}
    const token = prepareRun();
    try {
      const payload = await request('state', saved.sessionId);
      if (!lifecycle.isCurrent(token)) return;
      const sessionBlock = (payload.state || {}).session || {};
      state.sessionId = saved.sessionId;
      state.mode = sessionBlock.mode || saved.mode || 'classic';
      state.menu = false;
      sync(payload);
    } catch (error) {
      if (!lifecycle.isCurrent(token)) return;
      forgetRun();
      refreshPointer();
      state.error = '上一局已经不存在了，请重新开始';
    } finally {
      if (lifecycle.isCurrent(token)) state.busy = false;
    }
  }

  function toMenu() {
    if (!lifecycle.isActive()) return;
    invalidate();
    feedback.reset();
    interaction.cancelSelection();
    state.confirmEndTurn = state.helpOpen = false;
    state.menu = true;
    state.sessionId = state.view = null;
    state.log = [];
    state.error = '';
    state.pauseOpen = state.deckOpen = state.busy = state.needsRecovery = false;
  }

  function abandon() {
    if (!lifecycle.isActive()) return;
    forgetRun();
    refreshPointer();
    toMenu();
  }

  async function resync(token) {
    try {
      const payload = await request('state', state.sessionId);
      if (!lifecycle.isCurrent(token)) return false;
      sync(payload);
      state.needsRecovery = false;
      state.error = '已重新同步，请确认本次操作结果';
      return true;
    } catch (error) {
      if (lifecycle.isCurrent(token)) {
        state.needsRecovery = true;
        state.error = '操作结果尚未确认，请先重新同步后继续';
      }
      return false;
    }
  }

  async function recover() {
    if (!lifecycle.isActive() || !state.sessionId || state.busy) return false;
    const token = lifecycle.capture();
    state.busy = true;
    try {return await resync(token);}
    finally {if (lifecycle.isCurrent(token)) state.busy = false;}
  }

  async function send(command) {
    if (!lifecycle.isActive() || !state.sessionId || state.busy || state.needsRecovery) return;
    const token = lifecycle.capture();
    state.busy = true;
    state.error = '';
    try {
      const payload = await request('command', state.sessionId, command);
      if (!lifecycle.isCurrent(token)) return;
      const events = payload.events || [];
      feedback.play(events);
      sync(payload);
      feedback.afterSync(events);
    } catch (error) {
      if (!lifecycle.isCurrent(token)) return;
      state.error = error.message;
      if (error.uncertain) {
        state.needsRecovery = true;
        await resync(token);
      }
    } finally {
      if (lifecycle.isCurrent(token)) state.busy = false;
    }
  }

  function updateSettings(patch) {
    if (!lifecycle.isActive()) return;
    Object.assign(state.settings, patch);
    saveSettings(state.settings);
    applySettings(state.settings);
    audio.configure(state.settings);
  }

  function markOtherTab() {
    if (!lifecycle.isActive()) return;
    state.otherTab = true;
    refreshPointer();
  }
  function clearOtherTab() {if (lifecycle.isActive()) state.otherTab = false;}
  function destroy() {
    if (!lifecycle.isActive()) return;
    interaction.cancelSelection();
    lifecycle.destroy();
    abortRequests();
    feedback.reset();
    state.busy = state.confirmEndTurn = false;
  }

  return {state, ...views, ...interaction, start, resume, abandon, toMenu, recover, destroy,
    assetUrl:name => `/assets/generated/${name}.png`, updateSettings, markOtherTab, clearOtherTab};
}
