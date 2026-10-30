// Meta progression: a level that belongs to the player, not to a run.
//
// Kept in this browser (same shelf as settings and the last-run pointer) so no contract or
// backend state changes; the run itself stays server-authoritative.
const KEY = "carddepths.profile";
const MAX_AWARDED = 40;

export const DEFAULT_PROFILE = { xp: 0, runs: 0, wins: 0, bestFloor: 0, awarded: [] };

// XP needed to go from `level` to `level + 1`: 100, 150, 200, ...
export function xpToNext(level) {
  return 100 + (Math.max(1, level) - 1) * 50;
}

export function levelInfo(totalXp) {
  const total = Math.max(0, Math.floor(Number(totalXp) || 0));
  let level = 1;
  let rest = total;
  while (rest >= xpToNext(level)) {
    rest -= xpToNext(level);
    level += 1;
  }
  return { level, xp: rest, need: xpToNext(level), total };
}

// Keep in sync with backend/domain/run_state.py::meta_bonus (the backend is the authority;
// this copy only feeds the preview text on the title screen).
export function bonusForLevel(level) {
  const lv = Math.max(1, Math.min(99, Math.floor(Number(level) || 1)));
  return { hp: Math.min(5, Math.floor((lv - 1) / 2)), gold: Math.min(20, (lv - 1) * 2) };
}

export function normalizeProfile(raw) {
  const stored = raw && typeof raw === "object" ? raw : {};
  return {
    xp: Math.max(0, Math.floor(Number(stored.xp) || 0)),
    runs: Math.max(0, Math.floor(Number(stored.runs) || 0)),
    wins: Math.max(0, Math.floor(Number(stored.wins) || 0)),
    bestFloor: Math.max(0, Math.floor(Number(stored.bestFloor) || 0)),
    awarded: Array.isArray(stored.awarded) ? stored.awarded.filter((id) => typeof id === "string").slice(-MAX_AWARDED) : [],
  };
}

export function loadProfile() {
  try {
    return normalizeProfile(JSON.parse(window.localStorage.getItem(KEY) || "null"));
  } catch (err) {
    return normalizeProfile(null);
  }
}

export function saveProfile(profile) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(profile));
  } catch (err) {
    // private mode: the level simply does not persist
  }
}

// One award per session id, so re-opening the ledger (or resuming a finished run) cannot farm XP.
export function awardRun(profile, run) {
  const current = normalizeProfile(profile);
  const sessionId = run && run.sessionId ? String(run.sessionId) : "";
  if (!sessionId || current.awarded.includes(sessionId)) {
    return { profile: current, gained: 0, leveled: false, info: levelInfo(current.xp) };
  }
  const floor = Math.max(0, Math.floor(Number(run.floor) || 0));
  const victory = Boolean(run.victory);
  const gained = floor * 10 + (victory ? 50 : 0);
  const before = levelInfo(current.xp);
  const next = {
    ...current,
    xp: current.xp + gained,
    runs: current.runs + 1,
    wins: current.wins + (victory ? 1 : 0),
    bestFloor: Math.max(current.bestFloor, floor),
    awarded: [...current.awarded, sessionId].slice(-MAX_AWARDED),
  };
  const info = levelInfo(next.xp);
  return { profile: next, gained, leveled: info.level > before.level, info };
}
