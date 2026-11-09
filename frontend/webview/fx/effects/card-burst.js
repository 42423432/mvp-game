// A colored burst at the caster when a card is played; the palette is picked by card kind.
import { Particles, Lights } from "../sim.js";

export const cardBurst = {
  meta: {
    name: "Card burst",
    size: [48, 48],
    origin: [24, 24],
    duration: 0.5,
    options: { palette: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a"], seed: 1 },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed, 30);
    const lights = Lights();
    ps.burst(0, 0, 16, C.slice(1), 170, 0.4);
    lights.add(0, 0, 22, C[3], 0.7, 0.25);
    let t = 0;
    return {
      update(dt) { t += dt; ps.update(dt); lights.update(dt); },
      draw(p) {
        if (t < 0.1) p.ring(0, 0, 4 + t * 60, C[5], 0.7 * (1 - t / 0.1), 2);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
