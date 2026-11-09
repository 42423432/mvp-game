// An enemy shattering: tumbling debris, a big smoke puff and a fading light.
import { Particles, Lights } from "../sim.js";

export const deathBurst = {
  meta: {
    name: "Death burst",
    size: [64, 64],
    origin: [32, 32],
    duration: 0.9,
    options: { palette: ["#0a0a0c", "#1c1c22", "#33333c", "#555560", "#8a8a96", "#c4c4d0", "#ffffff"], seed: 1 },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed, 40);
    const lights = Lights();
    ps.debris(0, 0, 26, C.slice(3, 7));
    for (let i = 0; i < 10; i++) ps.spawn("smoke", 0, 0, (i - 5) * 6, -30 - i * 4, 0.6 + i * 0.05, C[0], 3 + (i % 3));
    lights.add(0, 0, 54, C[4], 0.9, 0.55);
    let t = 0;
    return {
      update(dt) { t += dt; ps.update(dt); lights.update(dt); },
      draw(p) {
        if (t < 0.08) p.circle(0, 0, 5 * (1 - t / 0.08), C[6], 0.9);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
