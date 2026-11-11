// Blocking reads as a shield, not as an impact: two expanding rings in front of the target plus
// a few motes drifting up from the rim. Cool palette, no white flash (that is for damage).
import { Particles, Lights } from "../sim.js";

export const blockShield = {
  meta: {
    name: "Block shield",
    size: [56, 56],
    origin: [28, 28],
    duration: 0.55,
    options: {
      palette: ["#061a2a", "#0b3050", "#124c7a", "#1f6fa8", "#3fa0d8", "#8fd0f0"],
      seed: 3,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    for (let i = 0; i < 9; i++) {
      const x = -16 + (32 * i) / 8;
      ps.spawn("smoke", x, 6, x * 0.35, -12 - (i % 3) * 4, 0.3 + (i % 4) * 0.05, C[4 + (i % 2)], 1);
    }
    const lights = Lights();
    lights.add(0, 0, 26, C[4], 0.45, 0.4);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        const k = 1 - Math.min(1, t / 0.55);
        p.disc(0, 0, 9, C[2], 0.3 * k);
        p.ring(0, 0, 9 + 14 * (1 - k), C[5], 0.9 * k, 2);
        p.ring(0, 0, 7 + 22 * (1 - k), C[3], 0.35 * k, 2);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
