// Player preferences. Stored in this browser only, applied to the document and the audio bank.
// Nothing here touches the backend: settings are presentation, not state.

const KEY = "carddepths.settings";

export const DEFAULTS = { volume: 0.6, muted: false, reducedMotion: false };

function clampVolume(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return DEFAULTS.volume;
  return Math.min(1, Math.max(0, number));
}

export function loadSettings() {
  try {
    const stored = JSON.parse(window.localStorage.getItem(KEY) || "{}") || {};
    return {
      volume: clampVolume(stored.volume),
      muted: Boolean(stored.muted),
      reducedMotion: Boolean(stored.reducedMotion),
    };
  } catch (err) {
    return { ...DEFAULTS };
  }
}

export function saveSettings(settings) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(settings));
  } catch (err) {
    // private mode or a full quota: preferences simply do not persist, nothing else breaks
  }
}

export function applySettings(settings) {
  const root = document.documentElement;
  root.dataset.reducedMotion = settings.reducedMotion ? "on" : "";
  root.dataset.audio = settings.muted || settings.volume <= 0 ? "off" : "on";
}
