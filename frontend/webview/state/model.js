// Read-only presentation of backend DTOs. Rules and command validation remain on the server.
const KIND_ALIASES = { attack:'attack', skill:'skill', power:'power', '攻击':'attack', '技能':'skill', '能力':'power' };
const KIND_LABELS = { attack:'攻击', skill:'技能', power:'能力' };
const KIND_ICONS = { attack:'sword', skill:'shield', power:'star' };
const FRAME_RARITIES = { uncommon:'uncommon', rare:'rare' };
const GLOW_RARITIES = { uncommon:'uncommon', rare:'rare' };
const list = value => Array.isArray(value) ? value : [];

export function normalizeKind(value) {
  return KIND_ALIASES[String(value || '').trim().toLowerCase()] || 'attack';
}

export function normalizeCard(card) {
  if (!card) return null;
  const kind = normalizeKind(card.type);
  return { ...card, kind, kindLabel:KIND_LABELS[kind], kindIcon:KIND_ICONS[kind],
    frameRarity:FRAME_RARITIES[card.rarity] || 'common',
    glow:GLOW_RARITIES[card.rarity] || (kind === 'power' ? 'power' : '') };
}

export function createViews(state, computed) {
  const session = computed(() => state.view?.session || {});
  const combat = computed(() => state.view?.combat || null);
  const screen = computed(() => state.menu ? 'menu' : state.view?.screen || 'boot');
  const enemies = computed(() => list(combat.value?.enemies));
  const aliveEnemies = computed(() => enemies.value.filter(enemy => enemy.alive));
  const hand = computed(() => list(combat.value?.hand).map(normalizeCard));
  const choices = computed(() => list(state.view?.choices).map(choice => ({ ...choice, card:normalizeCard(choice.card) })));
  const story = computed(() => state.view?.story || null);
  const deck = computed(() => list(session.value.deck).map(normalizeCard));
  const pileCards = computed(() => Object.fromEntries(['draw','discard','exhaust'].map(name =>
    [name,list(combat.value?.pile_cards?.[name]).map(normalizeCard)])));
  return { session, combat, screen, enemies, aliveEnemies, hand, choices, story, deck, pileCards };
}
