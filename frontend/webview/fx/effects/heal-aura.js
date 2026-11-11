// Healing climbs: motes rise from the feet past the head, under a soft pulse. Slow and calm on
// purpose, so a heal never reads as a hit.
import { Particles, Lights } from "../sim.js";

export const healAura = {
  meta: {
    name: "Heal aura",
    size: [64, 64],
    origin: [32, 32],
    duration: 0.85,
    options: {
      palette: ["#04140a", "#0a2a14", "#12601f", "#1f9a34", "#3fd070", "#a8ffc4"],
      seed: 5,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    for (let i = 0; i < 14; i++) {
      const x = -20 + (40 * i) / 13;
      ps.spawn("smoke", x, 22, x * 0.2, -18 - (i % 5) * 5, 0.45 + (i % 4) * 0.08, C[4 + (i % 2)], 1);
    }
    const lights = Lights();
    lights.add(0, 4, 24, C[4], 0.45, 0.7);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        const k = 1 - Math.min(1, t / 0.85);
        p.disc(0, 8, 7 + 12 * (1 - k), C[3], 0.45 * k);
        p.disc(0, 8, 4 + 6 * (1 - k), C[5], 0.3 * k);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
