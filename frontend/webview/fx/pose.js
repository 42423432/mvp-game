// Character rig maths: a flat portrait is not a model, but it can be *driven* like one.
//
// Every character gets a seeded idle (breath + weight shift + tilt) and short reaction impulses
// (hurt / attack / block / death). The pose is a small bag of numbers applied as one CSS transform,
// so the maths stays pure, testable and off the render path: the Vue component just writes the
// result into style.transform once per frame.
import { Rng } from "./rng.js";

const clamp = (value, lo, hi) => Math.min(hi, Math.max(lo, value));
const easeOut = (k) => 1 - Math.pow(1 - k, 3);
const easeInOut = (k) => (k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2);

export const ZERO = { dx: 0, dy: 0, rot: 0, sx: 1, sy: 1, flash: 0 };

// How long each reaction lasts, in seconds.
export const REACTIONS = { hurt: 0.42, attack: 0.5, block: 0.36, dead: 0 };

// A fallen character: toppled away from the player (+54 deg = falls to the right) and nudged right
// so the body stays inside its own column instead of lying across the neighbouring enemy.
export const DEAD_POSE = { dx: 14, dy: 5, rot: 54, sx: 1, sy: 1, flash: 0 };

export function makeIdle(seed = 0) {
  const R = Rng((seed >>> 0) || 1);
  return {
    speed: R.range(0.85, 1.25),
    phase: R.range(0, Math.PI * 2),
    sway: R.range(0.6, 1.4),
    tilt: R.range(0.5, 1.2),
    weight: R.range(-1, 1),
  };
}

// Two slow sine waves, never in phase: a pure breath looks mechanical, a breath plus a weight
// shift looks alive.
export function idlePose(t, id = makeIdle(1)) {
  const breath = Math.sin(t * 1.9 * id.speed + id.phase);
  const shift = Math.sin(t * 0.7 * id.speed + id.phase * 0.73);
  return {
    dx: 1.0 * shift * id.weight,
    dy: -0.95 * (breath + 1) * id.sway,
    rot: 0.95 * id.tilt * shift,
    sx: 1 + 0.014 * breath,
    sy: 1 + 0.026 * breath,
    flash: 0,
  };
}

export function reactionPose(kind, age) {
  const duration = REACTIONS[kind];
  if (!duration || age < 0 || age >= duration) return { ...ZERO };
  const k = age / duration;
  if (kind === "hurt") {
    // one sharp bump: knocked back and squashed, recovered well before the next hit lands
    const p = Math.sin(Math.PI * Math.min(1, k * 1.15));
    return { dx: -6 * p, dy: -2 * p, rot: -4 * p, sx: 1 + 0.07 * p, sy: 1 - 0.09 * p, flash: 0.9 * p };
  }
  if (kind === "attack") {
    // wind up (back, small), strike (lunge forward, stretch), settle
    const wind = easeInOut(clamp(k / 0.32, 0, 1));
    const strike = Math.sin(Math.PI * clamp((k - 0.32) / 0.68, 0, 1));
    return {
      dx: -5 * wind + 21 * strike,
      dy: -2 * wind - 3 * strike,
      rot: -4 * wind + 7 * strike,
      sx: 1 - 0.04 * wind + 0.07 * strike,
      sy: 1 + 0.05 * wind - 0.06 * strike,
      flash: 0,
    };
  }
  if (kind === "block") {
    // brace: sink and widen, hold, release
    const p = Math.sin(Math.PI * clamp(k, 0, 1));
    return { dx: 0, dy: 2.5 * p, rot: 0, sx: 1 + 0.08 * p, sy: 1 - 0.1 * p, flash: 0 };
  }
  return { ...ZERO };
}

export function combinePose(base, extra) {
  return {
    dx: clamp(base.dx + extra.dx, -26, 26),
    dy: clamp(base.dy + extra.dy, -14, 14),
    rot: clamp(base.rot + extra.rot, -80, 20),
    sx: clamp(base.sx * extra.sx, 0.8, 1.2),
    sy: clamp(base.sy * extra.sy, 0.8, 1.2),
    flash: Math.max(base.flash, extra.flash),
  };
}

// Cheap stable hash so a character id picks a stable personality without storing anything.
export function seedOf(text) {
  let h = 2166136261;
  for (let i = 0; i < String(text).length; i++) {
    h ^= String(text).charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function cssTransform(pose) {
  return `translate3d(${pose.dx.toFixed(2)}px, ${pose.dy.toFixed(2)}px, 0) ` +
    `rotate(${pose.rot.toFixed(2)}deg) scale(${pose.sx.toFixed(3)}, ${pose.sy.toFixed(3)})`;
}

export function cssFlash(pose) {
  if (pose.flash <= 0.03) return "";
  return `brightness(${(1 + pose.flash * 0.8).toFixed(2)}) saturate(${(1 - pose.flash * 0.2).toFixed(2)}) ` +
    `drop-shadow(0 0 ${(10 * pose.flash).toFixed(0)}px rgba(255, 90, 70, ${(0.75 * pose.flash).toFixed(2)}))`;
}
