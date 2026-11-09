// A small impact: a white flash, a light flare and a radial burst of sparks.
import { Particles, Lights } from "../sim.js";
import { mix } from "../color.js";

export const hitSpark = {
  meta: {
    name: "Hit spark",
    size: [48, 48],
    origin: [24, 24],
    duration: 0.45,
    options: { palette: ["#1f0303", "#4a0808", "#7a0e0e", "#b01515", "#e01f1f", "#ff3333", "#ff6666", "#ffffff"], seed: 1 },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    const lights = Lights();
    ps.burst(0, 0, 22, C.slice(2), 240, 0.4);
    lights.add(0, 0, 40, C[4], 0.9, 0.35);
    let t = 0;
    return {
      update(dt) { t += dt; ps.update(dt); lights.update(dt); },
      draw(p) {
        if (t < 0.06) {
          const k = 1 - t / 0.06;
          p.circle(0, 0, 4 * k, C[6], 0.9 * k);
          p.glow(0, 0, 26 * k + 6, C[6], 0.9 * k);
        }
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
