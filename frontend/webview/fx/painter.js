import { rgba } from "./color.js";

// A painter draws primitives into a frame's color and light buffers in local coordinates
// (y down, 1 unit = 1 px). setOffset(x, y) shifts everything for the current effect, so several
// effects can share one frame. `c` args are [r, g, b] triples; `a` is 0..1 (dithered).
export function painter(frame) {
  const { w, h } = frame;
  let ox = 0, oy = 0;

  const put = (buf, x, y, v) => {
    const px = (x + ox) | 0, py = (y + oy) | 0;
    if (px < 0 || py < 0 || px >= w || py >= h) return;
    if (!v) return;
    buf[py * w + px] = v;
  };

  const dot = (x, y, c, a) =>
    put(frame.color, x | 0, y | 0, rgba(c[0], c[1], c[2], Math.round((a ?? 1) * 255)));

  const p = {
    setOffset(x, y) { ox = x | 0; oy = y | 0; },
    px(x, y, v) { put(frame.color, x | 0, y | 0, v); },
    dot,
    disc(x, y, r, c, a) {
      // translucent soft disc (smoke, vapour): fall off with distance
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          const d = Math.sqrt(dx * dx + dy * dy);
          if (d > r) continue;
          dot(x + dx, y + dy, c, a * Math.max(0, 1 - d / r));
        }
      }
    },
    circle(x, y, r, c, a) {
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          if (dx * dx + dy * dy <= r * r) dot(x + dx, y + dy, c, a);
        }
      }
    },
    ring(x, y, r, c, a, thickness = 1) {
      const r2 = Math.max(0, r - thickness);
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          const d = dx * dx + dy * dy;
          if (d <= r * r && d >= r2 * r2) dot(x + dx, y + dy, c, a);
        }
      }
    },
    line(x0, y0, x1, y1, c, a) {
      // Bresenham; both endpoints are drawn.
      let x = Math.round(x0), y = Math.round(y0);
      const ex = Math.round(x1), ey = Math.round(y1);
      const dx = Math.abs(ex - x), dy = -Math.abs(ey - y);
      const sx = x < ex ? 1 : -1, sy = y < ey ? 1 : -1;
      let err = dx + dy;
      for (let i = 0; i < 100000; i++) {
        dot(x, y, c, a);
        if (x === ex && y === ey) break;
        const e2 = 2 * err;
        if (e2 >= dy) { err += dy; x += sx; }
        if (e2 <= dx) { err += dx; y += sy; }
      }
    },
    glow(x, y, r, c, k) {
      // additive light, falling off with distance. Overlapping lights keep the brighter value
      // instead of the last one written: plain overwrite made a dim second light punch a dark hole
      // through a bright one, which read as a grey blob in the middle of a heal.
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          const d = Math.sqrt(dx * dx + dy * dy);
          if (d > r) continue;
          const fall = 1 - d / r;
          const a = Math.round(k * fall * 255);
          if (a <= 0) continue;
          const px = (x + dx + ox) | 0, py = (y + dy + oy) | 0;
          if (px < 0 || py < 0 || px >= w || py >= h) continue;
          const i = py * w + px;
          if (((frame.light[i] >>> 24) & 0xff) >= a) continue;
          frame.light[i] = rgba(c[0], c[1], c[2], a);
        }
      }
    },
  };
  return p;
}
