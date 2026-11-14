// Ambient motes around a character: the "the air is alive" layer.
//
// Deliberately not part of sim.js: those particles are physics (gravity, ground bounce, debris),
// while ambience is a slow column of bright specks drifting up from the feet. Owning the loop here
// keeps it cheap (no collisions, no ground) and lets a preset describe a mood in one object.
import { Rng } from "./rng.js";
import { hex } from "./color.js";

export const PRESETS = {
  // the hero burns warm: slow, bright, a few twinkles
  hero: { count: 18, rise: [26, 54], life: [1.8, 3.2], size: 2, spread: 24, twinkle: 0.4, tint: ["#8a5a18", "#d99a2e", "#ffd27a", "#fff6d8"] },
  // enemies leak cold dust: faster, wider, a little dimmer than the hero
  enemy: { count: 14, rise: [22, 46], life: [1.4, 2.6], size: 1, spread: 30, twinkle: 0.22, tint: ["#3a5372", "#6a90b8", "#a8cbe8", "#eef8ff"] },
  // poisoned enemies ooze sick green bubbles
  poison: { count: 16, rise: [16, 36], life: [1.8, 3.2], size: 2, spread: 26, twinkle: 0.12, tint: ["#3f5216", "#7a9a2e", "#b8d45a", "#f0ffa8"] },
  // a corpse smoulders out: few, fat, dim (but still readable against the faded sprite)
  dead: { count: 8, rise: [12, 26], life: [2.0, 3.4], size: 3, spread: 32, twinkle: 0, tint: ["#4a4a56", "#6e6e7c", "#9a9aa8", "#c4c4d0"] },
};

export function pickPreset(enemy) {
  if (!enemy) return "hero";
  if (enemy.alive === false) return "dead";
  const statuses = enemy.statuses || [];
  const poisoned = statuses.some((s) => s && (s.key === "poison" || s.label === "中毒"));
  return poisoned ? "poison" : "enemy";
}

// `height` is the character height in canvas pixels: motes are recycled once they rise past the
// head, so a short enemy does not keep a tall column of dust alive.
export function createField(presetKey, seed, height = 118) {
  const cfg = PRESETS[presetKey] || PRESETS.enemy;
  const R = Rng((seed >>> 0) || 1);
  const colors = cfg.tint.map(hex);
  const ps = [];
  const rate = cfg.count / ((cfg.life[0] + cfg.life[1]) / 2); // particles per second
  let acc = 0;

  const spawn = (seededY = null) => ({
    x: R.range(-cfg.spread, cfg.spread),
    y: seededY === null ? R.range(-4, 2) : seededY,
    vy: R.range(cfg.rise[0], cfg.rise[1]),
    life: R.range(cfg.life[0], cfg.life[1]),
    age: 0,
    size: R.chance(0.3) ? cfg.size + 1 : cfg.size,
    wob: R.range(0.6, 2.2),
    phase: R.range(0, 6.28),
    drift: R.range(-6, 6),
    color: colors[R.int(0, colors.length - 1)],
    twinkle: R.chance(cfg.twinkle),
  });

  // Warm start: without this the field visibly "fills up" from the feet during the first two
  // seconds of every fight. Seeded motes start already spread along the body instead.
  for (let i = 0; i < cfg.count; i++) {
    const seeded = spawn(R.range(-height * 0.95, -4));
    seeded.age = R.range(0, seeded.life * 0.45);
    ps.push(seeded);
  }

  return {
    preset: presetKey,
    update(dt) {
      acc += dt;
      const step = 1 / rate;
      while (acc >= step) {
        acc -= step;
        if (ps.length < cfg.count * 2) ps.push(spawn());
      }
      for (const q of ps) {
        q.age += dt;
        q.y -= q.vy * dt;
        q.x += (Math.sin(q.age * q.wob + q.phase) * 8 + q.drift) * dt;
      }
      for (let i = ps.length - 1; i >= 0; i--) {
        const q = ps[i];
        if (q.age >= q.life || q.y < -height - 12) ps.splice(i, 1);
      }
    },
    draw(p) {
      for (const q of ps) {
        const k = Math.min(1, q.age / 0.25) * (1 - q.age / q.life);
        if (k <= 0.02) continue;
        // p.dot is a single pixel, so "size" has to become a real disc or every mote is a 1px
        // speck that disappears at the canvas scale the stage is drawn at.
        if (q.size > 1) p.circle(q.x | 0, q.y | 0, q.size - 1, q.color, 0.8 * k);
        else p.dot(q.x, q.y, q.color, 0.95 * k);
        p.glow(q.x, q.y, q.twinkle ? 5 : 3, q.color, (q.twinkle ? 0.5 : 0.22) * k);
      }
    },
    get count() {
      return ps.length;
    },
    get capacity() {
      return cfg.count * 2;
    },
  };
}
