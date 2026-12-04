// Effects consume events before replacing the DTO so played-card artwork is still available.
import {formatEvent} from '../eventtext.js';
import {effectsFor} from '../fx/plan.js';
import {normalizeKind} from './model.js';

const CUES = {card_played:'play_card', block_gain:'block', energy:'energy', heal:'heal',
  potion_used:'energy', enemy_died:'hit', combat_won:'victory', defeat:'defeat'};
const BOSS_IDS = new Set(['depth_lord','corrupted_bishop','capybara','hachimi']);
const SHOWCASE_SAMPLE = {elbow:'elbow', chicken_beauty:'chicken', fish_guts:'guts'};
function cueFor(event) {
  if (event.kind === 'damage') return 'hit';
  if (event.kind === 'gold') return Number(event.amount) > 0 ? 'coin' : null;
  return CUES[event.kind] || null;
}

export function createFeedback({state, views, audio, lifecycle}) {
  const {hand, session, combat, screen} = views;
  let floatSequence = 0;
  const still = () => Boolean(state.settings.reducedMotion);

  function showFloats(events) {
    for (const event of events) {
      if (event.kind !== 'damage') continue;
      const id = ++floatSequence;
      state.floats.push({id, target:event.target === 'player' ? 'player' : event.target,
        text:String(event.amount ?? 0), tone:(event.amount || 0) >= 15 ? 'crit' : event.blocked ? 'block' : ''});
      lifecycle.after(`float:${id}`, 900, () => {
        const index = state.floats.findIndex(item => item.id === id);
        if (index >= 0) state.floats.splice(index, 1);
      });
    }
    if (state.floats.length > 16) {
      for (const item of state.floats.splice(0, state.floats.length - 16)) lifecycle.clear(`float:${item.id}`);
    }
  }

  function spawnEffects(events) {
    const kindOf = cardId => normalizeKind(hand.value.find(card => card.card_id === cardId)?.type);
    for (const event of events) {
      for (const request of effectsFor(event, kindOf, still())) state.fx.push(request);
    }
  }

  function pulseCharacters(events) {
    const bump = (target, kind) => {
      if (target) state.charImpulse[target] = {kind, seq:(state.charImpulse[target]?.seq || 0) + 1};
    };
    for (const event of events) {
      if (event.kind === 'damage') bump(event.target === 'player' ? 'player' : event.target, 'hurt');
      else if (event.kind === 'card_played') bump('player', 'attack');
      else if (event.kind === 'block_gain' && event.target === 'player') bump('player', 'block');
      else if (event.kind === 'enemy_died') bump(event.target, 'dead');
    }
  }

  function playCues(events) {
    let played = 0;
    for (const event of events) {
      const cue = cueFor(event);
      if (cue && ++played <= 6) audio.play(cue);
    }
  }

  function showCardShowcase(card) {
    const sample = SHOWCASE_SAMPLE[card.card_id];
    if (!sample) return;
    const spoken = sample === 'elbow' ? 1150 + (audio.sampleDuration('quote') || 1.44) * 1000 :
      (audio.sampleDuration(sample) || 1.8) * 1000;
    state.showcase = {art:card.art, card:card.card_id};
    state.showcaseMs = Math.round(spoken + 220);
    lifecycle.after('showcase', state.showcaseMs, () => {state.showcase = null;});
  }

  function play(events) {
    if (!lifecycle.isActive()) return;
    for (const line of events.flatMap(formatEvent)) state.log.push(line);
    if (state.log.length > 220) state.log.splice(0, state.log.length - 220);
    showFloats(events);
    spawnEffects(events);
    pulseCharacters(events);
    playCues(events);
    for (const event of events) {
      if (event.kind !== 'card_played') continue;
      const played = hand.value.find(card => card.card_id === event.card && card.art);
      if (played) showCardShowcase(played);
    }
    if (events.some(event => event.kind === 'card_played' && event.card === 'elbow')) {
      audio.playSample('elbow');
      state.shake = true;
      lifecycle.after('shake', 520, () => {state.shake = false;});
      lifecycle.after('quote', 1150, () => audio.playSample('quote'));
    }
    if (events.some(event => event.kind === 'card_played' && event.card === 'chicken_beauty')) audio.playSample('chicken');
    if (events.some(event => event.kind === 'card_played' && event.card === 'fish_guts')) audio.playSample('guts');
  }

  function afterSync(events) {
    if (!lifecycle.isActive() || !events.some(event => event.kind === 'reshuffle')) return;
    state.shuffling = true;
    lifecycle.after('shuffle', 700, () => {state.shuffling = false;});
    audio.play('shuffle');
    state.banner = '废牌堆重新洗牌';
    lifecycle.after('banner', 1100, () => {state.banner = '';});
  }

  function syncStaging() {
    if (!lifecycle.isActive()) return;
    const floor = Number(session.value.floor || 0);
    if (floor && floor !== state.floorSeen) {
      state.floorSeen = floor;
      if (!state.menu && !still()) {
        state.floorNum = floor;
        state.floorSeq += 1;
        state.floorShow = true;
        lifecycle.after('floor', 1650, () => {state.floorShow = false;});
      }
    }
    const turn = combat.value?.turn || 0;
    if (turn && turn !== state.turn) {
      state.turn = turn;
      if (screen.value === 'combat' && !still()) {
        state.turnNum = turn;
        state.turnSeq += 1;
        state.turnShow = true;
        lifecycle.after('turn', 1250, () => {state.turnShow = false;});
      }
    } else if (!turn) state.turn = 0;
    const foes = combat.value?.enemies || [];
    const boss = foes.find(enemy => BOSS_IDS.has(enemy.def_id));
    const token = boss ? foes.map(enemy => enemy.id).join(',') : '';
    if (boss && token !== state.bossToken) {
      state.bossToken = token;
      if (boss.name && !still()) {
        state.bossName = boss.name;
        state.bossSeq += 1;
        state.bossShow = true;
        lifecycle.after('boss', 1950, () => {state.bossShow = false;});
      }
    } else if (!boss) state.bossToken = '';
  }

  function reset() {
    lifecycle.clearTimers();
    state.floats = [];
    state.banner = '';
    state.shake = state.shuffling = false;
    state.showcase = null;
    state.floorSeen = 0;
    state.bossToken = '';
    state.floorShow = state.bossShow = state.turnShow = false;
    state.fx.splice(0);
    state.charImpulse = {};
  }
  return {play, afterSync, syncStaging, reset};
}
