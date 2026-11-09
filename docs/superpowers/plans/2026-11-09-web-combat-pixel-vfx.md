# Web Combat Pixel-VFX Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a canvas-based pixel-VFX layer to the web combat view, porting pixelfx's two-buffer + seeded-RNG + particle approach, with three concrete combat effects (hit spark, death burst, card burst).

**Architecture:** A low-res `<canvas>` overlays the combat stage (`image-rendering: pixelated`). Effects are ES modules that draw into two buffers (color + additive light) in local coordinates via a small painter; a seeded PRNG makes every frame deterministic. The store maps backend combat events to effect spawns; an `FxLayer` Vue component drives the effects with `requestAnimationFrame` and composites color-over-background + light into the canvas.

**Tech Stack:** Vue 3 (global build, already vendored), plain JS ES modules (no deps), Node 24 built-in `node --test` runner, existing same-origin dev server.

---

## Scope

This plan delivers the **runtime only** — one coherent, testable vertical slice. Deferred to follow-up plans (see "Future plans" at the bottom):

- A Node contact-sheet authoring tool (the full "draft → render → look → refine" CLI loop).
- The pixelfx acting system (wind-up / hit-stop / recovery choreography).
- Sprite-sheet export for the legacy pygame/tk/text views.
- Pure (function-of-time) loop effects.

---

## File Structure

| File | Responsibility |
|---|---|
| `frontend/webview/fx/rng.js` | Seeded deterministic PRNG (mulberry32). |
| `frontend/webview/fx/color.js` | Palette ramps, `hex`/`fit`/`mix`/`rgba` color helpers. |
| `frontend/webview/fx/frame.js` | Two-buffer frame (`color` + `light`), `clearFrame`, `composite`. |
| `frontend/webview/fx/painter.js` | Draws primitives into a frame in local coords, with an offset. |
| `frontend/webview/fx/sim.js` | Minimal seeded particles (spark/smoke/debris) + additive lights. |
| `frontend/webview/fx/index.js` | `createFx` runtime (update/draw/done) + shared constants. |
| `frontend/webview/fx/effects/hit-spark.js` | Impact effect (sparks + flash + light). |
| `frontend/webview/fx/effects/death-burst.js` | Enemy-death effect (debris + smoke + light). |
| `frontend/webview/fx/effects/card-burst.js` | Card-play effect, palette keyed by card kind. |
| `frontend/webview/fx/preview.html` | Dev-only contact-sheet preview for the "render → look" loop. |
| `frontend/webview/fx/fx.test.mjs` | Node unit tests for rng/color/frame/painter/sim. |
| `frontend/webview/views/fx-layer.js` | Vue component: canvas overlay + effect stepping. |
| `frontend/webview/views/combat.js` | Mount `FxLayer` and pass it the store. |
| `frontend/webview/store.js` | `state.fx` queue + `spawnEffects(events)` mapping events → effects. |
| `frontend/webview/styles.css` | Position + pixelate the fx canvas. |
| `package.json` | Root `{"type": "module"}` so Node loads the `.js` fx modules as ESM. |

Conventions: pixel format is `0xAABBGGRR` (little-endian RGBA — the top byte is alpha). `light` pixels store the light color in RGB and intensity in the alpha byte. Effects are **simulated** (`create(o) → { update(dt), draw(p) }`) and one-shot; they draw **nothing** once `t >= meta.duration`.

---

### Task 1: Seeded RNG + color helpers

**Files:**
- Create: `frontend/webview/fx/rng.js`
- Create: `frontend/webview/fx/color.js`
- Create: `frontend/webview/fx/fx.test.mjs`
- Create: `package.json`

- [ ] **Step 1: Write the failing test**

Create `frontend/webview/fx/fx.test.mjs`:

```js
import test from "node:test";
import assert from "node:assert/strict";
import { Rng } from "./rng.js";
import { fit, hex, rgba, mix, PAL } from "./color.js";

test("Rng is deterministic for a seed", () => {
  const a = new Rng(42);
  const b = new Rng(42);
  const s1 = [a.next(), a.next(), a.next()];
  const s2 = [b.next(), b.next(), b.next()];
  assert.deepEqual(s1, s2);
});

test("Rng different seeds differ", () => {
  assert.notEqual(new Rng(1).next(), new Rng(2).next());
});

test("Rng.range and Rng.int stay in bounds", () => {
  const r = new Rng(7);
  for (let i = 0; i < 100; i++) {
    const v = r.range(3, 8);
    assert.ok(v >= 3 && v < 8);
    const n = r.int(2, 4);
    assert.ok(n >= 2 && n <= 4);
  }
});

test("fit resamples any ramp to exactly n colors, keeping endpoints", () => {
  const ramp = ["#000000", "#888888", "#ffffff"];
  const three = fit(ramp, 3);
  assert.equal(three.length, 3);
  assert.deepEqual(three[0], hex("#000000"));
  assert.deepEqual(three[2], hex("#ffffff"));
  const five = fit(ramp, 5);
  assert.equal(five.length, 5);
});

test("rgba packs to 0xAABBGGRR", () => {
  assert.equal(rgba(0xff, 0x80, 0x00, 0xff), 0xff0080ff >>> 0);
});

test("mix interpolates", () => {
  assert.deepEqual(mix([0, 0, 0], [10, 20, 30], 0.5).map(Math.round), [5, 10, 15]);
});

test("PAL has the ramps effects need", () => {
  for (const key of ["hit", "death", "attack", "skill", "power"]) {
    assert.ok(Array.isArray(PAL[key]) && PAL[key].length >= 4, key);
  }
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL — `Cannot find module './rng.js'` (module not created yet).

- [ ] **Step 3: Write the implementation**

Create `package.json` (root — Node needs this to treat `.js` as ES modules):

```json
{
  "name": "card-depths",
  "private": true,
  "type": "module"
}
```

Create `frontend/webview/fx/rng.js`:

```js
// Seeded deterministic PRNG (mulberry32). Every effect draws randomness from this so frame N
// is identical on every replay. Effects must never call Math.random() or Date.
export function Rng(seed) {
  let a = (seed >>> 0) || 1;
  return {
    next() {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    },
    range(min, max) {
      return min + this.next() * (max - min);
    },
    int(min, max) {
      return Math.floor(this.range(min, max + 1));
    },
    chance(p) {
      return this.next() < p;
    },
  };
}
```

Create `frontend/webview/fx/color.js`:

```js
// Palette ramps (dark -> bright) and color helpers. Ramps are hex strings; painter code works
// with [r, g, b] triples produced by hex() / fit().
export const PAL = {
  hit: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a", "#fff6d6", "#ffffff"],
  death: ["#160a14", "#3a0e24", "#6b1230", "#a81f3a", "#e2533a", "#ffa24a", "#ffe08a", "#fff6e0"],
  fire: ["#4a1712", "#8a1f17", "#c9281f", "#f2561d", "#ff8a2a", "#ffc23d", "#ffe26b", "#fff3a6", "#ffffff"],
  attack: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a"],
  skill: ["#061a2a", "#0b3050", "#124c7a", "#1f6fa8", "#3fa0d8", "#8fd0f0"],
  power: ["#16061f", "#2a0e3e", "#4a1a6b", "#7a2ba0", "#b04ad8", "#e0a0ff"],
  smoke: ["#0b0b0e", "#1a1a20", "#2a2a33", "#3c3c46", "#565662", "#777783"],
};

export function hex(hex) {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

// Pack RGBA into 0xAABBGGRR (little-endian RGBA: matches ImageData byte order on LE platforms).
export function rgba(r, g, b, a = 255) {
  return (((a << 24) | (b << 16) | (g << 8) | r) >>> 0);
}

export function mix(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

// Resample a ramp to exactly n colors (dark -> bright), returning [r, g, b] triples.
export function fit(palette, n) {
  const ramp = palette.map(hex);
  const out = [];
  for (let i = 0; i < n; i++) {
    out.push(ramp[Math.min(ramp.length - 1, Math.round((i * (ramp.length - 1)) / (n - 1)))]);
  }
  return out;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (7 tests).

- [ ] **Step 5: Commit**

```bash
git add package.json frontend/webview/fx/rng.js frontend/webview/fx/color.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): seeded RNG and color/palette helpers"
```

---

### Task 2: Two-buffer frame + composite

**Files:**
- Create: `frontend/webview/fx/frame.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: Write the failing test**

Append to `frontend/webview/fx/fx.test.mjs`:

```js
import { createFrame, clearFrame, composite } from "./frame.js";
import { rgba } from "./color.js";

test("createFrame allocates color and light buffers", () => {
  const f = createFrame(4, 3);
  assert.equal(f.w, 4);
  assert.equal(f.h, 3);
  assert.equal(f.color.length, 12);
  assert.equal(f.light.length, 12);
});

test("composite layers color over background then adds light", () => {
  const f = createFrame(1, 1);
  // opaque red color over a dark background
  f.color[0] = rgba(255, 0, 0, 255);
  f.light[0] = 0;
  const out = new Uint8ClampedArray(4);
  composite(f, out, [10, 10, 10]);
  assert.deepEqual([out[0], out[1], out[2]], [255, 0, 0]);

  // additive light: blue light of full intensity raises the channel
  f.color[0] = 0;
  f.light[0] = rgba(0, 0, 255, 255);
  composite(f, out, [0, 0, 0]);
  assert.equal(out[2], 255);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL — `Cannot find module './frame.js'`.

- [ ] **Step 3: Write the implementation**

Create `frontend/webview/fx/frame.js`:

```js
// Two-buffer pixel frame. `color` holds opaque / dithered / translucent pixels; `light` holds
// additive glow layered on top. Pixel format is 0xAABBGGRR (alpha in the top byte).

export function createFrame(w, h) {
  return { w, h, color: new Uint32Array(w * h), light: new Uint32Array(w * h) };
}

export function clearFrame(f) {
  f.color.fill(0);
  f.light.fill(0);
}

// Composite `color` over an opaque background, then add `light`, into an RGBA Uint8ClampedArray
// (ImageData.data). Light pixels store the light color in RGB and intensity in alpha.
export function composite(f, out, bg) {
  const [br, bgc, bb] = bg;
  for (let i = 0; i < f.color.length; i++) {
    let r = br, g = bgc, b = bb;
    const c = f.color[i];
    if (c) {
      const ca = (c >>> 24) & 0xff, cb = (c >>> 16) & 0xff, cg = (c >>> 8) & 0xff, cr = c & 0xff;
      const inv = 1 - ca / 255;
      r = cr + (br - cr) * inv;
      g = cg + (bgc - cg) * inv;
      b = cb + (bb - cb) * inv;
    }
    const l = f.light[i];
    if (l) {
      const la = (l >>> 24) & 0xff, lb = (l >>> 16) & 0xff, lg = (l >>> 8) & 0xff, lr = l & 0xff;
      const k = la / 255;
      r = Math.min(255, r + lr * k);
      g = Math.min(255, g + lg * k);
      b = Math.min(255, b + lb * k);
    }
    out[i * 4] = r;
    out[i * 4 + 1] = g;
    out[i * 4 + 2] = b;
    out[i * 4 + 3] = 255;
  }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (9 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/webview/fx/frame.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): two-buffer frame with composite"
```

---

### Task 3: Painter

**Files:**
- Create: `frontend/webview/fx/painter.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: Write the failing test**

Append to `frontend/webview/fx/fx.test.mjs`:

```js
import { painter } from "./painter.js";
import { rgba } from "./color.js";

test("painter clips outside the frame", () => {
  const f = createFrame(8, 8);
  const p = painter(f);
  p.px(-1, 0, 0xffffffff);
  p.px(0, 99, 0xffffffff);
  p.px(3, 3, 0xffffffff);
  assert.equal(f.color[3 * 8 + 3], 0xffffffff);
});

test("painter offset shifts drawing", () => {
  const f = createFrame(16, 16);
  const p = painter(f);
  p.setOffset(5, 6);
  p.px(0, 0, 0xffffffff);
  assert.equal(f.color[6 * 16 + 5], 0xffffffff);
  p.setOffset(0, 0);
  p.px(0, 0, 0xffffffff);
  assert.equal(f.color[0], 0xffffffff);
});

test("painter line covers both endpoints", () => {
  const f = createFrame(20, 20);
  const p = painter(f);
  p.line(2, 2, 10, 2, 0xffffffff);
  assert.equal(f.color[2 * 20 + 2], 0xffffffff);
  assert.equal(f.color[2 * 20 + 10], 0xffffffff);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL — `Cannot find module './painter.js'`.

- [ ] **Step 3: Write the implementation**

Create `frontend/webview/fx/painter.js`:

```js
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
      // additive light, falling off with distance
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          const d = Math.sqrt(dx * dx + dy * dy);
          if (d > r) continue;
          const fall = 1 - d / r;
          put(frame.light, x + dx, y + dy, rgba(c[0], c[1], c[2], Math.round(k * fall * 255)));
        }
      }
    },
  };
  return p;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (12 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/webview/fx/painter.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): offset-aware painter (px/line/disc/ring/glow)"
```

---

### Task 4: Particles + lights

**Files:**
- Create: `frontend/webview/fx/sim.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: Write the failing test**

Append to `frontend/webview/fx/fx.test.mjs`:

```js
import { Particles, Lights } from "./sim.js";

test("Particles step and expire deterministically", () => {
  const ps = Particles(3, 50);
  ps.burst(0, 0, 8, [[255, 255, 255]], 100, 0.5);
  const before = ps.count;
  for (let i = 0; i < 120; i++) ps.update(1 / 60);
  assert.ok(ps.count < before);
});

test("Particles burst with the same seed produces the same spawn", () => {
  const a = Particles(9, 50), b = Particles(9, 50);
  a.burst(0, 0, 5, [[255, 255, 255]]);
  b.burst(0, 0, 5, [[255, 255, 255]]);
  assert.equal(a.count, b.count);
});

test("Lights fade to nothing after their life", () => {
  const ls = Lights();
  ls.add(0, 0, 10, [255, 255, 255], 1, 0.1);
  for (let i = 0; i < 60; i++) ls.update(1 / 60);
  assert.equal(ls.count, 0);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL — `Cannot find module './sim.js'`.

- [ ] **Step 3: Write the implementation**

Create `frontend/webview/fx/sim.js`:

```js
import { Rng } from "./rng.js";
import { rgba } from "./color.js";

// Minimal seeded particle system: sparks (streaks), smoke (translucent puffs) and debris
// (tumbling pixels), plus additive lights. Stepped in fixed dt so physics is deterministic.
export function Particles(seed, groundY = Infinity) {
  const R = Rng(seed);
  const ps = [];

  function spawn(kind, x, y, vx, vy, life, color, size = 1) {
    ps.push({ kind, x, y, vx, vy, life, age: 0, color, size, rot: R.range(0, 6.28), vr: R.range(-6, 6) });
  }

  return {
    spawn,
    burst(x, y, n, ramp, speed = 200, life = 0.5) {
      for (let i = 0; i < n; i++) {
        const a = R.range(0, Math.PI * 2), sp = R.range(speed * 0.3, speed);
        spawn("spark", x, y, Math.cos(a) * sp, Math.sin(a) * sp - 40,
          R.range(life * 0.5, life), ramp[R.int(0, ramp.length - 1)]);
      }
      for (let i = 0; i < Math.floor(n / 2); i++) {
        spawn("smoke", x, y, R.range(-30, 30), R.range(-50, -10),
          R.range(0.4, 0.9), ramp[0], R.range(2, 4));
      }
    },
    debris(x, y, n, ramp) {
      for (let i = 0; i < n; i++) {
        const a = R.range(-Math.PI, 0), sp = R.range(60, 260);
        spawn("debris", x, y, Math.cos(a) * sp, Math.sin(a) * sp,
          R.range(0.5, 1.1), ramp[R.int(0, ramp.length - 1)]);
      }
    },
    update(dt) {
      const next = [];
      for (const p of ps) {
        p.age += dt;
        if (p.age >= p.life) continue;
        if (p.kind === "spark") p.vy += 500 * dt;
        else if (p.kind === "smoke") { p.vy -= 20 * dt; p.vx *= Math.max(0, 1 - 2 * dt); }
        else if (p.kind === "debris") { p.vy += 900 * dt; p.rot += p.vr * dt; }
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        if (p.y > groundY) { p.y = groundY; p.vy *= -0.4; }
        next.push(p);
      }
      ps.length = 0;
      ps.push(...next);
    },
    draw(p) {
      for (const s of ps) {
        const k = 1 - s.age / s.life;
        if (s.kind === "spark") p.line(s.x, s.y, s.x - s.vx * 0.03, s.y - s.vy * 0.03, s.color, k);
        else if (s.kind === "smoke") p.disc(s.x, s.y, s.size * (1 + s.age * 1.5), s.color, 0.3 * k);
        else p.dot(s.x, s.y, s.color, k);
      }
    },
    get count() { return ps.length; },
  };
}

export function Lights() {
  const ls = [];
  return {
    add(x, y, r, color, k, life) { ls.push({ x, y, r, color, k, life, age: 0 }); },
    update(dt) {
      for (const l of ls) l.age += dt;
      for (let i = ls.length - 1; i >= 0; i--) if (ls[i].age >= ls[i].life) ls.splice(i, 1);
    },
    draw(p) {
      for (const l of ls) {
        const k = l.k * Math.pow(1 - l.age / l.life, 2);
        if (k > 0.01) p.glow(l.x, l.y, l.r, l.color, k);
      }
    },
    get count() { return ls.length; },
  };
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (15 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/webview/fx/sim.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): seeded particles and additive lights"
```

---

### Task 5: Runtime + first effect (hit spark)

**Files:**
- Create: `frontend/webview/fx/index.js`
- Create: `frontend/webview/fx/effects/hit-spark.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: Write the failing test**

Append to `frontend/webview/fx/fx.test.mjs`:

```js
import { createFx } from "./index.js";
import { hitSpark } from "./effects/hit-spark.js";

test("createFx runs an effect to completion", () => {
  const fx = createFx(hitSpark, { palette: ["#000", "#fff", "#fff", "#fff", "#fff"] });
  const f = createFrame(64, 64);
  let frames = 0;
  while (!fx.done() && frames < 100) { fx.update(1 / 30); fx.draw(painter(f)); frames++; }
  assert.ok(frames > 0);
  assert.ok(fx.done());
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL — `Cannot find module './index.js'`.

- [ ] **Step 3: Write the implementation**

Create `frontend/webview/fx/index.js`:

```js
import { fit } from "./color.js";

// Play a simulated one-shot effect: create(o) -> { update(dt), draw(p) }. The runtime owns the
// clock; done() turns true once t >= meta.duration.
export function createFx(effect, options = {}) {
  const o = { ...(effect.meta.options || {}), ...options };
  o.palette = fit(o.palette, o.palette.length);
  const inst = effect.create(o);
  let t = 0;
  return {
    update(dt) { t += dt; inst.update(dt); },
    draw(p) { if (t < effect.meta.duration) inst.draw(p, t, o); },
    done() { return t >= effect.meta.duration; },
    get meta() { return effect.meta; },
  };
}
```

Create `frontend/webview/fx/effects/hit-spark.js`:

```js
// A small impact: a white flash, a light flare and a radial burst of sparks.
import { Particles, Lights } from "../sim.js";
import { mix } from "../color.js";

export const hitSpark = {
  meta: {
    name: "Hit spark",
    size: [48, 48],
    origin: [24, 24],
    duration: 0.45,
    options: { palette: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a", "#fff6d6", "#ffffff"], seed: 1 },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    const lights = Lights();
    ps.burst(0, 0, 22, C.slice(2), 240, 0.4);
    lights.add(0, 0, 26, C[4], 0.9, 0.3);
    let t = 0;
    return {
      update(dt) { t += dt; ps.update(dt); lights.update(dt); },
      draw(p) {
        if (t < 0.06) {
          const k = 1 - t / 0.06;
          p.circle(0, 0, 4 * k, C[6], 0.9 * k);
          p.glow(0, 0, 16 * k + 4, C[6], 0.9 * k);
        }
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (16 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/webview/fx/index.js frontend/webview/fx/effects/hit-spark.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): createFx runtime and hit-spark effect"
```

---

### Task 6: Death burst + card burst effects

**Files:**
- Create: `frontend/webview/fx/effects/death-burst.js`
- Create: `frontend/webview/fx/effects/card-burst.js`

- [ ] **Step 1: Write the implementation** (no new test — the runtime is already covered; these are data-driven effects)

Create `frontend/webview/fx/effects/death-burst.js`:

```js
// An enemy shattering: tumbling debris, a big smoke puff and a fading light.
import { Particles, Lights } from "../sim.js";

export const deathBurst = {
  meta: {
    name: "Death burst",
    size: [64, 64],
    origin: [32, 32],
    duration: 0.9,
    options: { palette: ["#160a14", "#3a0e24", "#6b1230", "#a81f3a", "#e2533a", "#ffa24a", "#ffe08a"], seed: 1 },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed, 40);
    const lights = Lights();
    ps.debris(0, 0, 26, C.slice(1, 5));
    for (let i = 0; i < 10; i++) ps.spawn("smoke", 0, 0, (i - 5) * 6, -30 - i * 4, 0.6 + i * 0.05, C[0], 3 + (i % 3));
    lights.add(0, 0, 34, C[4], 0.9, 0.5);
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
```

Create `frontend/webview/fx/effects/card-burst.js`:

```js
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
```

- [ ] **Step 2: Run tests to verify nothing broke**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (16 tests).

- [ ] **Step 3: Commit**

```bash
git add frontend/webview/fx/effects/death-burst.js frontend/webview/fx/effects/card-burst.js
git commit -m "feat(fx): death-burst and card-burst effects"
```

---

### Task 7: FxLayer canvas component

**Files:**
- Create: `frontend/webview/views/fx-layer.js`
- Modify: `frontend/webview/views/combat.js`
- Modify: `frontend/webview/styles.css`

- [ ] **Step 1: Write the component**

Create `frontend/webview/views/fx-layer.js`:

```js
// A low-res pixel canvas overlaying the combat stage. It reads store.state.fx (a list of spawn
// requests), resolves each target's DOM position into canvas coordinates, and steps the active
// effects with requestAnimationFrame. The canvas is upscaled with image-rendering: pixelated.
import { createFrame, clearFrame, composite } from "../fx/frame.js";
import { painter } from "../fx/painter.js";
import { createFx } from "../fx/index.js";
import { hitSpark } from "../fx/effects/hit-spark.js";
import { deathBurst } from "../fx/effects/death-burst.js";
import { cardBurst } from "../fx/effects/card-burst.js";

const EFFECTS = { "hit-spark": hitSpark, "death-burst": deathBurst, "card-burst": cardBurst };
const FX_W = 480, FX_H = 270;
const BG = [16, 16, 24];

export const FxLayer = {
  props: ["store"],
  data() {
    return { active: [], seq: 0 };
  },
  methods: {
    el() {
      return this.$refs.canvas;
    },
    anchorRect(target) {
      // The store keeps a {target} that is either an enemy id or "player"; find that element.
      const sel = target === "player" ? ".hero-wrap" : `.enemy[data-id="${target}"]`;
      const el = document.querySelector(sel);
      if (!el || !this.el()) return null;
      const stage = this.el().getBoundingClientRect();
      const r = el.getBoundingClientRect();
      return { x: r.left + r.width / 2 - stage.left, y: r.top + r.height / 2 - stage.top, w: r.width, h: r.height };
    },
    spawn(req) {
      const effect = EFFECTS[req.effect];
      if (!effect) return;
      const rect = this.anchorRect(req.target);
      if (!rect) return;
      const fx = createFx(effect, { palette: req.palette || effect.meta.options.palette, seed: (req.seed ?? 0) + this.seq++ });
      fx.x = rect.x * (FX_W / this.el().clientWidth);
      fx.y = rect.y * (FX_H / this.el().clientHeight);
      fx.target = req.target;
      this.active.push(fx);
    },
    tick(now) {
      const dt = Math.min(0.05, (now - (this._last || now)) / 1000);
      this._last = now;
      // Drain pending spawns each frame (no $watch: mutating the queue inside a watcher
      // would re-trigger it).
      const pending = this.store.state.fx;
      if (pending && pending.length) {
        for (const req of pending) this.spawn(req);
        pending.splice(0, pending.length);
      }
      const canvas = this.el();
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      clearFrame(this._frame);
      const p = painter(this._frame);
      const keep = [];
      for (const fx of this.active) {
        // follow the target so hits land even if the layout settles a frame later
        const rect = this.anchorRect(fx.target);
        if (rect) {
          fx.x = rect.x * (FX_W / canvas.clientWidth);
          fx.y = rect.y * (FX_H / canvas.clientHeight);
        }
        fx.update(dt);
        if (!fx.done()) {
          p.setOffset(fx.x - fx.meta.origin[0], fx.y - fx.meta.origin[1]);
          fx.draw(p);
          keep.push(fx);
        }
      }
      this.active = keep;
      composite(this._frame, this._img.data, BG);
      ctx.putImageData(this._img, 0, 0);
      this._raf = requestAnimationFrame(this.tick);
    },
  },
  mounted() {
    this._frame = createFrame(FX_W, FX_H);
    this._img = new ImageData(FX_W, FX_H);
    this._raf = requestAnimationFrame(this.tick);
  },
  beforeUnmount() {
    cancelAnimationFrame(this._raf);
  },
  template: `
  <canvas ref="canvas" class="fx-canvas" :width="480" :height="270" aria-hidden="true"></canvas>
  `,
};
```

- [ ] **Step 2: Mount it in the combat view**

Modify `frontend/webview/views/combat.js`:

- Change the import block to add `import { FxLayer } from "./fx-layer.js";`
- Change `components: { FloatLayer, LogRibbon, DeckPanel }` to `components: { FloatLayer, LogRibbon, DeckPanel, FxLayer }`.
- Add `<fx-layer :store="store" />` as the first child of the stage root, and add `data-id` to each enemy so the fx-layer can find it.

In the template, the enemy `<article>` currently reads `:key="enemy.id"` — add `:data-id="enemy.id"`.

- [ ] **Step 3: Position the canvas**

Append to `frontend/webview/styles.css`:

```css
.fx-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  image-rendering: pixelated;
  pointer-events: none;
  z-index: 5;
}
```

Ensure the combat `.stage` has `position: relative` (add it if it does not already — search for `.stage` and add the property).

- [ ] **Step 4: Run the flow test to verify it mounts**

Run: `python -m frontend.web_gui --port 8095 --api-port 8766 --store memory` (background), then `node tools/web_flow_test.mjs http://127.0.0.1:8095`.
Expected: the flow test reaches combat without a new console error (the canvas mounts cleanly).

- [ ] **Step 5: Commit**

```bash
git add frontend/webview/views/fx-layer.js frontend/webview/views/combat.js frontend/webview/styles.css
git commit -m "feat(fx): canvas fx-layer in combat view"
```

---

### Task 8: Store integration — map events to effects

**Files:**
- Modify: `frontend/webview/store.js`

- [ ] **Step 1: Add the fx queue and spawner**

In `createStore()`, add to the reactive `state` object (after `shuffling: false,`):

```js
    fx: [],
```

Add `import { PAL } from "./fx/color.js";` to the imports at the top of `store.js`. Then add a palette-by-kind map and the spawner functions next to `showFloats`:

```js
  const KIND_PALETTE = { attack: PAL.attack, skill: PAL.skill, power: PAL.power };

  function spawnFx(effect, target, opts = {}) {
    state.fx.push({ effect, target, ...opts });
  }

  function spawnEffects(events) {
    for (const event of events) {
      if (event.kind === "damage" && event.target !== "player") {
        spawnFx("hit-spark", event.target);
      } else if (event.kind === "enemy_died") {
        spawnFx("death-burst", event.target);
      } else if (event.kind === "card_played") {
        // event.card is the card_id (e.g. "elbow"); hand cards carry both uid and card_id.
        const card = hand.value.find((c) => c.card_id === event.card);
        const kind = card ? card.kind : "attack";
        spawnFx("card-burst", "player", { palette: KIND_PALETTE[kind] });
      }
    }
  }
```

Call `spawnEffects(events)` inside `send()` right after `showFloats(events)`.

- [ ] **Step 2: Wire the fx state through the store return**

The fx-layer reads `store.state.fx` directly, so no change to the return object is required. Verify `spawnEffects` is invoked by the existing jsdom flow test (a card play must now enqueue a `card-burst` without erroring).

- [ ] **Step 3: Run the flow test**

Run the same commands as Task 7 Step 4.
Expected: flow reaches combat; playing a card logs no new error.

- [ ] **Step 4: Commit**

```bash
git add frontend/webview/store.js
git commit -m "feat(fx): map combat events to effect spawns"
```

---

### Task 9: In-browser preview (the "render → look" loop)

**Files:**
- Create: `frontend/webview/fx/preview.html`

- [ ] **Step 1: Write the preview page**

Create `frontend/webview/fx/preview.html` (a dev-only page, loaded as a module):

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>fx preview</title>
  <style>
    body { background: #101018; color: #ccc; font: 14px/1.5 monospace; margin: 20px; }
    canvas { image-rendering: pixelated; background: #101018; border: 1px solid #333; }
    .row { margin: 8px 0; }
    button { margin-right: 8px; }
  </style>
</head>
<body>
  <h1>fx preview</h1>
  <div class="row">
    <select id="effect">
      <option value="hit-spark">hit-spark</option>
      <option value="death-burst">death-burst</option>
      <option value="card-burst">card-burst</option>
    </select>
    <button id="play">play</button>
    <button id="sheet">contact sheet</button>
  </div>
  <canvas id="out" width="480" height="270"></canvas>
  <script type="module">
    import { createFrame, clearFrame, composite } from "./frame.js";
    import { painter } from "./painter.js";
    import { createFx } from "./index.js";
    import { hitSpark } from "./effects/hit-spark.js";
    import { deathBurst } from "./effects/death-burst.js";
    import { cardBurst } from "./effects/card-burst.js";

    const EFFECTS = { "hit-spark": hitSpark, "death-burst": deathBurst, "card-burst": cardBurst };
    const W = 480, H = 270, BG = [16, 16, 24];
    const canvas = document.getElementById("out");
    const ctx = canvas.getContext("2d");
    const frame = createFrame(W, H);
    const img = new ImageData(W, H);

    function drawFx(effect, t) {
      const fx = createFx(effect, {});
      const p = painter(frame);
      clearFrame(frame);
      p.setOffset(W / 2 - fx.meta.origin[0], H / 2 - fx.meta.origin[1]);
      let dt = 1 / 60;
      while (fx.t < t) { fx.update(dt); }
      fx.draw(p);
      composite(frame, img.data, BG);
      ctx.putImageData(img, 0, 0);
    }

    document.getElementById("play").onclick = () => {
      const fx = createFx(EFFECTS[document.getElementById("effect").value], {});
      const p = painter(frame);
      let last = performance.now();
      const loop = (now) => {
        const dt = Math.min(0.05, (now - last) / 1000); last = now;
        clearFrame(frame);
        p.setOffset(W / 2 - fx.meta.origin[0], H / 2 - fx.meta.origin[1]);
        fx.update(dt); fx.draw(p);
        composite(frame, img.data, BG);
        ctx.putImageData(img, 0, 0);
        if (!fx.done()) requestAnimationFrame(loop);
      };
      requestAnimationFrame(loop);
    };

    document.getElementById("sheet").onclick = () => {
      const effect = EFFECTS[document.getElementById("effect").value];
      const cols = 6, rows = 6;
      const [mw, mh] = effect.meta.size;
      const cw = mw + 8, ch = mh + 8;
      canvas.width = cols * cw; canvas.height = rows * ch;
      ctx.fillStyle = "#101018"; ctx.fillRect(0, 0, canvas.width, canvas.height);
      // Each cell gets its own small frame, so composite never overruns the ImageData.
      const cellFrame = createFrame(cw, ch);
      const cellImg = new ImageData(cw, ch);
      const cellPainter = painter(cellFrame);
      for (let i = 0; i < cols * rows; i++) {
        const t = (i / (cols * rows)) * effect.meta.duration;
        const step = createFx(effect, {});
        for (let s = 0; s < t * 60; s++) step.update(1 / 60);
        clearFrame(cellFrame);
        cellPainter.setOffset(4, 4);
        step.draw(cellPainter);
        composite(cellFrame, cellImg.data, BG);
        ctx.putImageData(cellImg, (i % cols) * cw, Math.floor(i / cols) * ch);
      }
    };
  </script>
</body>
</html>
```

Note: each cell renders a fresh effect instance into its own `cw`×`ch` frame, so `composite` never writes past the `ImageData` it is given. A production CLI contact-sheet tool (PNG output via `node:zlib`) is deferred to the follow-up plan.

- [ ] **Step 2: Serve and check**

Run: `python -m frontend.web_gui --port 8096 --api-port 8767 --store memory` (background), open `http://127.0.0.1:8096/fx/preview.html`, click **play** and **contact sheet**.
Expected: an effect animates, and the sheet shows a grid of frames.

- [ ] **Step 3: Commit**

```bash
git add frontend/webview/fx/preview.html
git commit -m "docs(fx): in-browser effect preview"
```

---

### Task 10: Full verification

- [ ] **Step 1: Run the fx unit tests**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS (16 tests).

- [ ] **Step 2: Run the Python test suite (unchanged contracts)**

Run: `python -m unittest tests.architecture.test_assets tests.architecture.test_web_event_text -v`
Expected: all pass (no Python contracts touched).

- [ ] **Step 3: Play in the real app**

Run: `python -m frontend.web_gui` (or the existing dev server), open the game, start a run, enter combat, play an attack card and kill an enemy.
Expected: a hit spark appears on the struck enemy, a card burst on the hero, and a death burst on the killing blow. `Ctrl+F5` to bypass cache.

- [ ] **Step 4: Confirm no stray files**

Run: `git status --short`
Expected: only the intended `frontend/webview/fx/`, `frontend/webview/views/`, `store.js`, `styles.css`, `package.json` changes.

---

## Future plans (out of scope here)

1. **Node authoring tool** — a `tools/fx_render.mjs` that rasterizes an effect to a contact sheet PNG (via a minimal PNG encoder using `node:zlib`) plus `--gif`/`--mp4` via ffmpeg, replacing the in-browser preview for CI and batch review.
2. **Acting system** — port `act`/`poses`/`hits` so effects carry wind-up, hit-stop (freeze frames) and target reaction, wired into the store's event timing.
3. **Sprite-sheet export** — `--sheet` output (Aseprite-style JSON) so the legacy pygame/tk/text views can play the same effects.
4. **Pure loop effects** — `draw(p, t, o)` effects for ambient loops (torch fire, poison cloud, status auras) that tile seamlessly.
5. **Pygame port** — port the two-buffer painter to the existing `legacy/pygameview/animate.py` so the pygame view shares effects.
