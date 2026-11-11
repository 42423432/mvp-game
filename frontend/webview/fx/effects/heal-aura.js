// Healing climbs: a column of bright motes rising from the feet past the head, a soft central ring
// and small cross glints. The motes are drawn procedurally (not as smoke puffs) because a pile of
// low-alpha discs reads as a grey dust cloud, which is exactly wrong for a heal.
import { Rng } from "../rng.js";
import { Lights } from "../sim.js";
import { cross } from "./flash.js";

export const healAura = {
  meta: {
    name: "Heal aura",
    size: [80, 80],
    origin: [40, 40],
    duration: 0.95,
    options: {
      palette: ["#04140a", "#0a2a14", "#12601f", "#1f9a34", "#3fd070", "#a8ffc4"],
      seed: 5,
    },
  },

  create(o) {
    const C = o.palette;
    const R = Rng(o.seed);
    const motes = [];
    for (let i = 0; i < 22; i++) {
      motes.push({
        x: R.range(-24, 24),
        y: R.range(16, 30),
        speed: R.range(26, 54),
        tint: R.int(3, 5),
        wide: R.chance(0.4),
        delay: R.range(0, 0.22),
      });
    }
    const glints = [
      { x: -9, tint: 5 },
      { x: 8, tint: 4 },
      { x: 0, tint: 5 },
    ];
    const lights = Lights();
    lights.add(0, 4, 30, C[4], 0.5, 0.8);
    lights.add(0, 18, 16, C[5], 0.4, 0.45);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        lights.update(dt);
      },
      draw(p) {
        const k = 1 - Math.min(1, t / 0.95);
        p.ring(0, 10, 8 + 14 * (1 - k), C[4], 0.5 * k, 2);
        p.disc(0, 10, 3 + 4 * (1 - k), C[5], 0.3 * k);
        for (const m of motes) {
          const age = t - m.delay;
          if (age <= 0) continue;
          const a = Math.min(1, age / 0.1) * Math.max(0, 1 - age / 1.0) * 0.9;
          if (a <= 0.02) continue;
          const x = m.x + Math.sin(age * 3.4 + m.x) * 1.6;
          const y = m.y - m.speed * age;
          p.dot(x, y, C[m.tint], a);
          if (m.wide) {
            p.dot(x + 1, y, C[m.tint], a * 0.6);
            p.dot(x, y + 1, C[m.tint], a * 0.5);
          }
        }
        const rise = 20 - 26 * Math.min(1, t / 0.95);
        glints.forEach((g, i) => cross(p, g.x, rise + i * 6, 2, C[g.tint], 0.5 * k));
        lights.draw(p);
      },
    };
  },
};
