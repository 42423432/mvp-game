// Blocking reads as a shield: two rotating hexagon rims that expand and spin down, sparks flicked
// off the rim and a cool light pulse. Hexagons (not circles) so a block never looks like a hit.
import { Particles, Lights } from "../sim.js";
import { hexRing } from "./flash.js";

export const blockShield = {
  meta: {
    name: "Block shield",
    size: [72, 72],
    origin: [36, 36],
    duration: 0.7,
    options: {
      palette: ["#061a2a", "#0b3050", "#124c7a", "#1f6fa8", "#3fa0d8", "#8fd0f0"],
      seed: 3,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    // sparks flicked outward off the rim, plus a couple of motes climbing the bubble
    for (let i = 0; i < 14; i++) {
      const a = (i * Math.PI * 2) / 14;
      ps.spawn("spark", Math.cos(a) * 15, Math.sin(a) * 15, Math.cos(a) * 55, Math.sin(a) * 55 - 20, 0.3 + (i % 3) * 0.06, C[4 + (i % 2)]);
    }
    for (let i = 0; i < 6; i++) {
      ps.spawn("smoke", (i - 2.5) * 5, 8, 0, -14 - i * 2, 0.35 + i * 0.03, C[5], 1);
    }
    const lights = Lights();
    lights.add(0, 0, 34, C[4], 0.55, 0.45);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        const k = 1 - Math.min(1, t / 0.7);
        // inner bubble first, then the two spinning rims
        p.disc(0, 0, 13, C[2], 0.22 * k);
        p.disc(0, 0, 8, C[4], 0.18 * k);
        hexRing(p, 11 + 6 * (1 - k), C[5], 0.95 * k, t * 1.4, 2);
        hexRing(p, 16 + 12 * (1 - k), C[3], 0.5 * k, -t * 1.1, 2);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
