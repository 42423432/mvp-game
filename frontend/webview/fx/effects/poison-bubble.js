// Poison bubbles up: a few slow puffs that drift upward and spread. Sickly yellow-green, muted -
// it must stay clearly weaker than an impact so it does not compete with damage feedback.
import { Particles, Lights } from "../sim.js";

export const poisonBubble = {
  meta: {
    name: "Poison bubbles",
    size: [56, 56],
    origin: [28, 28],
    duration: 0.9,
    options: {
      palette: ["#0d1608", "#1f2f10", "#3d5a1e", "#6f8f2e", "#a8c44a", "#e2f08a"],
      seed: 11,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    for (let i = 0; i < 16; i++) {
      const x = ((i % 4) - 1.5) * 10;
      ps.spawn("smoke", x, 14, ((i % 3) - 1) * 6, -16 - (i % 5) * 7, 0.6 + (i % 3) * 0.15, C[3 + (i % 3)], 2 + (i % 3));
    }
    const lights = Lights();
    lights.add(0, 6, 18, C[4], 0.3, 0.8);
    return {
      update(dt) {
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
