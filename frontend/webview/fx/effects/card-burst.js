// Playing a card: a coloured rune ring expanding at the player, orbiting sparks thrown off the
// rim, and a short bright pulse. The palette comes from the card kind, so attack/skill/power read
// differently at a glance.
import { Particles, Lights } from "../sim.js";
import { shock, rays, orbitSparks } from "./flash.js";

export const cardBurst = {
  meta: {
    name: "Card burst",
    size: [80, 80],
    origin: [40, 40],
    duration: 0.6,
    options: {
      palette: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a"],
      seed: 4,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    orbitSparks(ps, o.seed, 10, 14, 0.45, C[4]);
    ps.burst(0, 0, 16, C.slice(1), 150, 0.4);
    const lights = Lights();
    lights.add(0, 0, 30, C[4], 0.7, 0.3);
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
          p.circle(0, 0, 4 * k + 1, C[5], 0.85 * k);
        }
        if (t < 0.42) {
          const k = 1 - t / 0.42;
          shock(p, 8 + 22 * (1 - k), C[4], 0.8 * k, 2);
          shock(p, 5 + 14 * (1 - k), C[2], 0.45 * k, 1);
          rays(p, 6, 8, 12 + 16 * (1 - k), C[5], 0.35 * k, -t);
        }
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
