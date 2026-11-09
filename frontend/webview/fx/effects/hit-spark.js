// A small impact: a white flash, a light flare and a radial burst of sparks.
import { Particles, Lights } from "../sim.js";
import { mix } from "../color.js";

export const hitSpark = {
  meta: {
    name: "Hit spark",
    size: [48, 48],
    origin: [24, 24],
    duration: 0.45,
    options: { palette: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a", "#fff6d6", "#ffffff"], seed: 1 },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    const lights = Lights();
    ps.burst(0, 0, 22, C.slice(2), 240, 0.4);
    lights.add(0, 0, 26, C[4], 0.9, 0.3);
    let t = 0;
    return {
      update(dt) { t += dt; ps.update(dt); lights.update(dt); },
      draw(p) {
        if (t < 0.06) {
          const k = 1 - t / 0.06;
          p.circle(0, 0, 4 * k, C[6], 0.9 * k);
          p.glow(0, 0, 16 * k + 4, C[6], 0.9 * k);
        }
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
