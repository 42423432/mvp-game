// A small impact, now with choreography: a hot white core and lens-flare cross for the first two
// frames, two expanding shockwave rings and eight short rays while the sparks fly, plus a slow
// ember tail so the eye stays on the hit after the flash is gone.
import { Particles, Lights } from "../sim.js";
import { rays, shock, cross } from "./flash.js";

export const hitSpark = {
  meta: {
    name: "Hit spark",
    size: [72, 72],
    origin: [36, 36],
    duration: 0.6,
    options: {
      palette: ["#1f0303", "#4a0808", "#7a0e0e", "#b01515", "#e01f1f", "#ff3333", "#ff6666", "#ffffff"],
      seed: 1,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    ps.burst(0, 0, 34, C.slice(2), 300, 0.45);
    ps.burst(0, 0, 12, C.slice(3), 120, 0.85);
    ps.debris(0, 0, 8, C.slice(2));
    const lights = Lights();
    lights.add(0, 0, 44, C[5], 1.0, 0.22);
    lights.add(0, 0, 58, C[4], 0.75, 0.5);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        if (t < 0.1) {
          const k = 1 - t / 0.1;
          p.circle(0, 0, 5 * k + 1, C[7], k);
          cross(p, 0, 0, 9 * k + 3, C[7], 0.9 * k);
        }
        if (t < 0.34) {
          const k = 1 - t / 0.34;
          shock(p, 6 + 26 * (1 - k), C[6], 0.85 * k, 2);
          shock(p, 3 + 17 * (1 - k), C[4], 0.55 * k, 1);
          rays(p, 8, 5, 10 + 22 * (1 - k), C[5], 0.5 * k, t * 2);
        }
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
