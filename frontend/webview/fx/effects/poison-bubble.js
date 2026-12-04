// Poison bubbles up: a slow haze at the feet, real bubble outlines (ring + highlight pixel) drifting
// upward, and a few pops near the head where they burst. Sickly yellow-green and muted - it must
// stay clearly weaker than an impact so it never competes with damage feedback.
import { Rng } from "../rng.js";
import { Lights } from "../sim.js";

export const poisonBubble = {
  meta: {
    name: "Poison bubbles",
    size: [72, 72],
    origin: [36, 36],
    duration: 1.05,
    options: {
      palette: ["#0d1608", "#1f2f10", "#3d5a1e", "#6f8f2e", "#a8c44a", "#e2f08a"],
      seed: 11,
    },
  },

  create(o) {
    const C = o.palette;
    const R = Rng(o.seed);
    const bubbles = [];
    for (let i = 0; i < 16; i++) {
      bubbles.push({
        x: R.range(-24, 24),
        y: R.range(16, 30),
        r: R.int(2, 4),
        speed: R.range(18, 38),
        delay: R.range(0, 0.3),
        wob: R.range(0.8, 2.2),
      });
    }
    const pops = bubbles.slice(0, 4).map((b, i) => ({ x: b.x, y: -2 - i * 6, at: 0.45 + i * 0.08 }));
    const lights = Lights();
    lights.add(0, 8, 24, C[4], 0.35, 0.9);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        lights.update(dt);
      },
      draw(p) {
        const fade = Math.max(0, 1 - t / 1.05);
        p.disc(0, 22, 13, C[3], 0.4 * fade);
        for (const b of bubbles) {
          const age = t - b.delay;
          if (age <= 0) continue;
          const a = Math.min(1, age / 0.12) * (1 - age / 1.15);
          if (a <= 0.03) continue;
          const x = b.x + Math.sin(age * 2.4 * b.wob) * 2;
          const y = b.y - b.speed * age;
          p.ring(x, y, b.r, C[4], 0.75 * a, 1);
          p.dot(x - 1, y - 1, C[5], 0.95 * a);
        }
        for (const pop of pops) {
          const d = t - pop.at;
          if (d > 0 && d < 0.2) {
            const k = 1 - d / 0.2;
            p.ring(pop.x, pop.y, 2 + 6 * k, C[4], 0.5 * k, 1);
            p.dot(pop.x, pop.y, C[5], 0.8 * k);
          }
        }
        lights.draw(p);
      },
    };
  },
};
