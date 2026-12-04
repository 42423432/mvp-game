// Enemy death: debris and smoke plus a soul wisp climbing out of the wreck, two shockwave rings
// and a warm light pulse. The wisp is what makes a kill feel different from a big hit.
import { Particles, Lights } from "../sim.js";
import { shock, cross } from "./flash.js";

export const deathBurst = {
  meta: {
    name: "Death burst",
    size: [96, 96],
    origin: [48, 48],
    duration: 0.95,
    options: {
      palette: ["#160a14", "#3a0e24", "#6b1230", "#a81f3a", "#e2533a", "#ffa24a", "#ffe08a", "#fff6e0"],
      seed: 2,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed, 52);
    ps.debris(0, 0, 26, C.slice(2));
    ps.burst(0, 0, 24, C.slice(3), 220, 0.5);
    for (let i = 0; i < 12; i++) {
      ps.spawn("smoke", (i - 6) * 4, 4, (i - 6) * 3, -26 - (i % 4) * 6, 0.6 + (i % 5) * 0.07, C[2], 3 + (i % 3));
    }
    // the wisp: a slow, bright column that keeps rising after the debris lands
    for (let i = 0; i < 8; i++) {
      ps.spawn("smoke", ((i % 3) - 1) * 3, 10, ((i % 3) - 1) * 2, -34 - i * 4, 1.1 + i * 0.05, C[6], 1 + (i % 2));
    }
    const lights = Lights();
    lights.add(0, 0, 40, C[5], 0.9, 0.3);
    lights.add(0, -6, 54, C[4], 0.5, 0.8);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        // dust first, energy shapes over it: smoke drawn last used to bury the lower half of the ring
        ps.draw(p);
        if (t < 0.12) {
          const k = 1 - t / 0.12;
          p.circle(0, 0, 6 * k + 2, C[7], 0.9 * k);
          cross(p, 0, 0, 10 * k + 4, C[7], 0.7 * k);
        }
        if (t < 0.6) {
          const k = 1 - t / 0.6;
          shock(p, 8 + 30 * (1 - k), C[6], 0.7 * k, 2);
          shock(p, 4 + 18 * (1 - k), C[4], 0.45 * k, 1);
        }
        lights.draw(p);
      },
    };
  },
};
