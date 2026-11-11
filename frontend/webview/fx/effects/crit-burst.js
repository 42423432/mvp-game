// A critical hit: everything the normal hit does, bigger and with a second delayed crack. The
// extra staging (a beat between the two shocks) is what sells "that one hurt".
import { Particles, Lights } from "../sim.js";
import { rays, shock, cross } from "./flash.js";

export const critBurst = {
  meta: {
    name: "Crit burst",
    size: [104, 104],
    origin: [52, 52],
    duration: 0.75,
    options: {
      palette: ["#4a1712", "#8a1f17", "#c9281f", "#f2561d", "#ff8a2a", "#ffc23d", "#ffe26b", "#fff3a6", "#ffffff"],
      seed: 7,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    ps.burst(0, 0, 52, C.slice(2), 340, 0.5);
    ps.burst(0, 0, 18, C.slice(3), 130, 0.9);
    ps.debris(0, 0, 14, C.slice(2));
    const lights = Lights();
    lights.add(0, 0, 22, C[7], 0.55, 0.15);
    lights.add(0, 0, 38, C[4], 0.3, 0.38);
    let t = 0;
    let cracked = false;
    return {
      update(dt) {
        t += dt;
        if (!cracked && t >= 0.14) {
          // the second crack: a fresh burst so the flash is not one single puff
          cracked = true;
          ps.burst(0, 0, 26, C.slice(3), 260, 0.4);
          lights.add(0, 0, 22, C[8], 0.5, 0.16);
        }
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        if (t < 0.13) {
          const k = 1 - t / 0.13;
          p.circle(0, 0, 7 * k + 2, C[8], k);
          cross(p, 0, 0, 16 * k + 5, C[8], 0.95 * k);
        }
        if (t < 0.5) {
          const k = 1 - t / 0.5;
          shock(p, 10 + 44 * (1 - k), C[7], 0.9 * k, 2);
          shock(p, 6 + 30 * (1 - k), C[5], 0.6 * k, 2);
          shock(p, 3 + 18 * (1 - k), C[3], 0.4 * k, 1);
        }
        if (t > 0.12 && t < 0.55) {
          const k = 1 - (t - 0.12) / 0.43;
          rays(p, 12, 8, 16 + 34 * (1 - k), C[6], 0.45 * k, t * 3);
        }
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
