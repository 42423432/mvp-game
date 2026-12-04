import { Rng } from "./rng.js";
import { rgba } from "./color.js";

// Minimal seeded particle system: sparks (streaks), smoke (translucent puffs) and debris
// (tumbling pixels), plus additive lights. Stepped in fixed dt so physics is deterministic.
export function Particles(seed, groundY = Infinity) {
  const R = Rng(seed);
  const ps = [];

  function spawn(kind, x, y, vx, vy, life, color, size = 1) {
    ps.push({ kind, x, y, vx, vy, life, age: 0, color, size, rot: R.range(0, 6.28), vr: R.range(-6, 6) });
  }

  return {
    spawn,
    burst(x, y, n, ramp, speed = 200, life = 0.5) {
      for (let i = 0; i < n; i++) {
        const a = R.range(0, Math.PI * 2), sp = R.range(speed * 0.3, speed);
        spawn("spark", x, y, Math.cos(a) * sp, Math.sin(a) * sp - 40,
          R.range(life * 0.5, life), ramp[R.int(0, ramp.length - 1)]);
      }
      for (let i = 0; i < Math.floor(n / 2); i++) {
        spawn("smoke", x, y, R.range(-30, 30), R.range(-50, -10),
          R.range(0.4, 0.9), ramp[0], R.range(2, 4));
      }
    },
    debris(x, y, n, ramp) {
      for (let i = 0; i < n; i++) {
        const a = R.range(-Math.PI, 0), sp = R.range(60, 260);
        spawn("debris", x, y, Math.cos(a) * sp, Math.sin(a) * sp,
          R.range(0.5, 1.1), ramp[R.int(0, ramp.length - 1)]);
      }
    },
    update(dt) {
      const next = [];
      for (const p of ps) {
        p.age += dt;
        if (p.age >= p.life) continue;
        if (p.kind === "spark") p.vy += 500 * dt;
        else if (p.kind === "smoke") { p.vy -= 20 * dt; p.vx *= Math.max(0, 1 - 2 * dt); }
        else if (p.kind === "debris") { p.vy += 900 * dt; p.rot += p.vr * dt; }
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        if (p.y > groundY) { p.y = groundY; p.vy *= -0.4; }
        next.push(p);
      }
      ps.length = 0;
      ps.push(...next);
    },
    draw(p) {
      for (const s of ps) {
        const k = 1 - s.age / s.life;
        if (s.kind === "spark") p.line(s.x, s.y, s.x - s.vx * 0.03, s.y - s.vy * 0.03, s.color, k);
        else if (s.kind === "smoke") p.disc(s.x, s.y, s.size * (1 + s.age * 1.5), s.color, 0.3 * k);
        else p.dot(s.x, s.y, s.color, k);
      }
    },
    get count() { return ps.length; },
  };
}

export function Lights() {
  const ls = [];
  return {
    add(x, y, r, color, k, life) { ls.push({ x, y, r, color, k, life, age: 0 }); },
    update(dt) {
      for (const l of ls) l.age += dt;
      for (let i = ls.length - 1; i >= 0; i--) if (ls[i].age >= ls[i].life) ls.splice(i, 1);
    },
    draw(p) {
      for (const l of ls) {
        const k = l.k * Math.pow(1 - l.age / l.life, 2);
        if (k > 0.01) p.glow(l.x, l.y, l.r, l.color, k);
      }
    },
    get count() { return ls.length; },
  };
}
