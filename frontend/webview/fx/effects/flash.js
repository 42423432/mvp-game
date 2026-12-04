// Shared flash primitives. Everything here draws around the effect origin (0, 0) through the
// painter, so the caller only supplies sizes and fade factors. Kept separate from sim.js because
// these are pure "draw a shape this frame" helpers, not simulation.
import { Rng } from "../rng.js";

export function rays(p, count, inner, outer, color, alpha, phase = 0) {
  for (let i = 0; i < count; i++) {
    const a = phase + (i * Math.PI * 2) / count;
    p.line(Math.cos(a) * inner, Math.sin(a) * inner, Math.cos(a) * outer, Math.sin(a) * outer, color, alpha);
  }
}

export function shock(p, radius, color, alpha, thickness = 1) {
  if (radius > 0.5) p.ring(0, 0, radius, color, alpha, thickness);
}

export function cross(p, x, y, size, color, alpha) {
  p.line(x - size, y, x + size, y, color, alpha);
  p.line(x, y - size, x, y + size, color, alpha);
}

export function hexRing(p, radius, color, alpha, spin = 0, thickness = 1) {
  const pts = [];
  for (let i = 0; i < 6; i++) {
    const a = spin + (i * Math.PI) / 3;
    pts.push([Math.cos(a) * radius, Math.sin(a) * radius]);
  }
  for (let i = 0; i < 6; i++) {
    const [x0, y0] = pts[i];
    const [x1, y1] = pts[(i + 1) % 6];
    for (let w = 0; w < thickness; w++) {
      p.line(x0, y0 + w, x1, y1 + w, color, alpha);
    }
  }
}

// Sparks thrown tangentially around a ring: reads as energy orbiting the impact, and it costs one
// spawn per particle with no extra simulation state.
export function orbitSparks(ps, seed, radius, count, life, color) {
  const R = Rng(seed);
  for (let i = 0; i < count; i++) {
    const a = (i * Math.PI * 2) / count + R.range(-0.2, 0.2);
    const nx = Math.cos(a);
    const ny = Math.sin(a);
    ps.spawn("spark", nx * radius, ny * radius, -ny * R.range(40, 120), nx * R.range(40, 120), R.range(life * 0.6, life), color);
  }
}
