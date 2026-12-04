# Web FX Pack（格挡 / 治疗 / 中毒 + 暴击变体）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在既有像素 VFX runtime 之上再加 3 个战斗特效（格挡护盾、治疗光点、中毒气泡）、1 个暴击变体，并把「减少动效」偏好真正接到 canvas 层；附一个无头渲染器用于视觉自检。

**Architecture:** 复用 `frontend/webview/fx/` 已有的两缓冲帧（`color` + `light`）、种子化 `Particles`/`Lights` 与 `createFx` 运行时。新增的每个特效是一个 30~40 行的 `effects/*.js` 模块；事件→特效的映射抽成纯函数 `fx/plan.js`（可单测，不依赖 DOM/Vue）；`store.js` 只负责把映射结果塞进 `state.fx` 队列。验证靠三层：`node --test`（纯逻辑）、`tools/fx_render.mjs` 导出的 PNG 联系表（视觉）、`http://127.0.0.1:8090/fx/preview.html`（真浏览器）。

**Tech Stack:** 原生 ESM（无构建）、Vue 3（`vendor/vue.global.prod.js`）、`node:test`、`node:zlib`（PNG 编码，零依赖）。

---

## 文件结构

| 文件 | 职责 |
|---|---|
| `tools/fx_render.mjs`（新建） | 无头渲染器：跑每个特效的若干时间点，拼成 PNG 联系表。视觉自检用，不进运行时。 |
| `frontend/webview/fx/effects/block-shield.js`（新建） | 格挡：双层扩散环 + 上升光点（蓝色系）。 |
| `frontend/webview/fx/effects/heal-aura.js`（新建） | 治疗：脚底升起绿色光点 + 柔和脉冲圈。 |
| `frontend/webview/fx/effects/poison-bubble.js`（新建） | 中毒：慢速上浮气泡，到胸口破裂。 |
| `frontend/webview/fx/plan.js`（新建） | 纯函数 `effectsFor(event, kindOf, reduceMotion)`：后端事件 → 特效请求。含暴击阈值与「减少动效」开关。 |
| `frontend/webview/fx/fx.test.mjs`（修改） | 追加新特效与 `plan.js` 的测试。 |
| `frontend/webview/views/fx-layer.js`（修改） | `EFFECTS` 表登记新特效。 |
| `frontend/webview/store.js`（修改） | `spawnEffects` 改为消费 `effectsFor`，删掉内联分支。 |

所有命令都在仓库根目录（`mvp-game/`）执行。

---

### Task 1: 无头联系表渲染器

**Files:**
- Create: `tools/fx_render.mjs`

- [ ] **Step 1: 写渲染器**

`tools/fx_render.mjs`：

```js
// Headless contact sheet for the pixel FX: runs each effect to a few timestamps, composites
// through the same frame/painter/composite path the browser uses, and writes one PNG.
// Zero dependencies (node:zlib) so it runs in CI and in a sandbox without npm install.
import { deflateSync } from "node:zlib";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";

import { createFrame, clearFrame, composite } from "../frontend/webview/fx/frame.js";
import { painter } from "../frontend/webview/fx/painter.js";
import { createFx } from "../frontend/webview/fx/index.js";
import { hitSpark } from "../frontend/webview/fx/effects/hit-spark.js";
import { deathBurst } from "../frontend/webview/fx/effects/death-burst.js";
import { cardBurst } from "../frontend/webview/fx/effects/card-burst.js";
import { blockShield } from "../frontend/webview/fx/effects/block-shield.js";
import { healAura } from "../frontend/webview/fx/effects/heal-aura.js";
import { poisonBubble } from "../frontend/webview/fx/effects/poison-bubble.js";

export const EFFECTS = {
  "hit-spark": hitSpark,
  "death-burst": deathBurst,
  "card-burst": cardBurst,
  "block-shield": blockShield,
  "heal-aura": healAura,
  "poison-bubble": poisonBubble,
};

const BG = [16, 16, 24];
const SAMPLES = [0.08, 0.22, 0.4, 0.6];
const CELL = 80;

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body), 0);
  return Buffer.concat([len, body, crc]);
}

export function encodePng(w, h, rgba) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  const stride = w * 4 + 1;
  const raw = Buffer.alloc(stride * h);
  for (let y = 0; y < h; y++) {
    raw[y * stride] = 0; // filter: none
    for (let i = 0; i < w * 4; i++) raw[y * stride + 1 + i] = rgba[y * w * 4 + i];
  }
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

function blit(sheet, sheetW, src, srcW, srcH, dstX, dstY, scale) {
  for (let y = 0; y < srcH * scale; y++) {
    for (let x = 0; x < srcW * scale; x++) {
      const sx = (x / scale) | 0;
      const sy = (y / scale) | 0;
      const si = (sy * srcW + sx) * 4;
      const di = ((dstY + y) * sheetW + dstX + x) * 4;
      sheet[di] = src[si];
      sheet[di + 1] = src[si + 1];
      sheet[di + 2] = src[si + 2];
      sheet[di + 3] = 255;
    }
  }
}

function renderSamples(effect, scale) {
  const [w, h] = effect.meta.size;
  const frames = [];
  const out = new Uint8ClampedArray(w * h * 4);
  for (const frac of SAMPLES) {
    const { meta } = effect;
    const fx = createFx(effect, {});
    const frame = createFrame(w, h);
    clearFrame(frame);
    const target = meta.duration * frac;
    let t = 0;
    while (t < target && !fx.done()) {
      fx.update(1 / 60);
      t += 1 / 60;
    }
    fx.draw(painter(frame));
    composite(frame, out, BG);
    frames.push(new Uint8ClampedArray(out));
  }
  return frames;
}

export function contactSheet(names, scale = 4) {
  const cols = SAMPLES.length;
  const cellPx = CELL * scale;
  const width = cols * cellPx;
  const height = names.length * cellPx;
  const sheet = new Uint8ClampedArray(width * height * 4);
  for (let i = 0; i < sheet.length; i += 4) {
    sheet[i] = BG[0];
    sheet[i + 1] = BG[1];
    sheet[i + 2] = BG[2];
    sheet[i + 3] = 255;
  }
  names.forEach((name, row) => {
    const effect = EFFECTS[name];
    if (!effect) throw new Error(`unknown effect: ${name}`);
    const [w, h] = effect.meta.size;
    renderSamples(effect, scale).forEach((img, col) => {
      const dstX = col * cellPx + ((CELL - w) / 2) * scale;
      const dstY = row * cellPx + ((CELL - h) / 2) * scale;
      blit(sheet, width, img, w, h, Math.round(dstX), Math.round(dstY), scale);
    });
  });
  return { width, height, sheet };
}

function main(argv) {
  let out = "var/fx/contact-sheet.png";
  let scale = 4;
  let names = Object.keys(EFFECTS);
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--out") out = argv[++i];
    else if (argv[i] === "--scale") scale = Number(argv[++i]) || 4;
    else if (argv[i] === "--only") names = argv[++i].split(",").map((s) => s.trim());
  }
  const { width, height, sheet } = contactSheet(names, scale);
  const file = resolve(out);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, encodePng(width, height, sheet));
  console.log(`${names.length} effects -> ${file} (${width}x${height})`);
}

if (import.meta.url === `file://${process.argv[1].replace(/\\/g, "/")}`) main(process.argv.slice(2));
```

- [ ] **Step 2: 确认它会因为特效文件还不存在而失败**

Run: `node tools/fx_render.mjs --only hit-spark --out var/fx/probe.png`
Expected: FAIL，`Cannot find module .../effects/block-shield.js`（Task 2~4 会补上）

- [ ] **Step 3: 提交**

```bash
git add tools/fx_render.mjs
git commit -m "feat(fx): headless contact-sheet renderer"
```

---

### Task 2: 格挡护盾特效

**Files:**
- Create: `frontend/webview/fx/effects/block-shield.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: 写失败测试**

追加到 `frontend/webview/fx/fx.test.mjs` 末尾：

```js
import { blockShield } from "./effects/block-shield.js";

function litCount(frame) {
  let n = 0;
  for (let i = 0; i < frame.color.length; i++) if (frame.color[i] || frame.light[i]) n++;
  return n;
}

function runEffect(effect, seconds = 2) {
  const [w, h] = effect.meta.size;
  const f = createFrame(w, h);
  const fx = createFx(effect, {});
  let paintedFrames = 0;
  let guard = 0;
  while (!fx.done() && guard++ < 600) {
    fx.update(1 / 60);
    const before = litCount(f);
    fx.draw(painter(f));
    if (litCount(f) > before) paintedFrames++;
  }
  assert.ok(fx.done(), `${effect.meta.name} never finished`);
  assert.equal(litCount(f) > 0, true, `${effect.meta.name} drew nothing`);
  assert.ok(paintedFrames > 0, `${effect.meta.name} painted no new pixels`);
}

test("block-shield declares a sane meta", () => {
  assert.ok(blockShield.meta.duration > 0);
  assert.equal(blockShield.meta.size.length, 2);
  assert.ok(blockShield.meta.size[0] >= 48);
  assert.ok(Array.isArray(blockShield.meta.options.palette) && blockShield.meta.options.palette.length >= 4);
});

test("block-shield runs to completion and paints pixels", () => {
  runEffect(blockShield);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL，`Cannot find module .../block-shield.js`

- [ ] **Step 3: 写实现**

`frontend/webview/fx/effects/block-shield.js`：

```js
// Blocking reads as a shield, not as an impact: two expanding rings in front of the target plus
// a few motes drifting up from the rim. Cool palette, no white flash (that is for damage).
import { Particles, Lights } from "../sim.js";

export const blockShield = {
  meta: {
    name: "Block shield",
    size: [56, 56],
    origin: [28, 28],
    duration: 0.55,
    options: {
      palette: ["#061a2a", "#0b3050", "#124c7a", "#1f6fa8", "#3fa0d8", "#8fd0f0"],
      seed: 3,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    for (let i = 0; i < 9; i++) {
      const x = -16 + (32 * i) / 8;
      ps.spawn("smoke", x, 6, x * 0.35, -12 - (i % 3) * 4, 0.3 + (i % 4) * 0.05, C[4 + (i % 2)], 1);
    }
    const lights = Lights();
    lights.add(0, 0, 26, C[4], 0.45, 0.4);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        const k = 1 - Math.min(1, t / 0.55);
        p.ring(0, 0, 8 + 16 * (1 - k), C[5], 0.85 * k, 1);
        p.ring(0, 0, 6 + 24 * (1 - k), C[3], 0.4 * k, 1);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
```

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS，`# pass` 数量比改动前 +2

- [ ] **Step 5: 提交**

```bash
git add frontend/webview/fx/effects/block-shield.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): block-shield effect"
```

---

### Task 3: 治疗光点特效

**Files:**
- Create: `frontend/webview/fx/effects/heal-aura.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: 写失败测试**

追加到 `frontend/webview/fx/fx.test.mjs` 末尾：

```js
import { healAura } from "./effects/heal-aura.js";

test("heal-aura declares a sane meta", () => {
  assert.ok(healAura.meta.duration > 0.5);
  assert.ok(healAura.meta.size[0] >= 48);
  assert.ok(healAura.meta.options.palette.length >= 4);
});

test("heal-aura runs to completion and paints pixels", () => {
  runEffect(healAura);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL，`Cannot find module .../heal-aura.js`

- [ ] **Step 3: 写实现**

`frontend/webview/fx/effects/heal-aura.js`：

```js
// Healing climbs: motes rise from the feet past the head, under a soft pulse. Slow and calm on
// purpose, so a heal never reads as a hit.
import { Particles, Lights } from "../sim.js";

export const healAura = {
  meta: {
    name: "Heal aura",
    size: [64, 64],
    origin: [32, 32],
    duration: 0.85,
    options: {
      palette: ["#04140a", "#0a2a14", "#12601f", "#1f9a34", "#3fd070", "#a8ffc4"],
      seed: 5,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    for (let i = 0; i < 14; i++) {
      const x = -20 + (40 * i) / 13;
      ps.spawn("smoke", x, 22, x * 0.2, -18 - (i % 5) * 5, 0.45 + (i % 4) * 0.08, C[4 + (i % 2)], 1);
    }
    const lights = Lights();
    lights.add(0, 4, 30, C[4], 0.6, 0.75);
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
        lights.update(dt);
      },
      draw(p) {
        const k = 1 - Math.min(1, t / 0.85);
        p.circle(0, 10, 5 + 9 * (1 - k), C[5], 0.22 * k);
        ps.draw(p);
        lights.draw(p);
      },
    };
  },
};
```

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add frontend/webview/fx/effects/heal-aura.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): heal-aura effect"
```

---

### Task 4: 中毒气泡特效

**Files:**
- Create: `frontend/webview/fx/effects/poison-bubble.js`
- Modify: `frontend/webview/fx/fx.test.mjs`

- [ ] **Step 1: 写失败测试**

追加到 `frontend/webview/fx/fx.test.mjs` 末尾：

```js
import { poisonBubble } from "./effects/poison-bubble.js";

test("poison-bubble declares a sane meta", () => {
  assert.ok(poisonBubble.meta.duration > 0.5);
  assert.ok(poisonBubble.meta.size[0] >= 48);
  assert.ok(poisonBubble.meta.options.palette.length >= 4);
});

test("poison-bubble runs to completion and paints pixels", () => {
  runEffect(poisonBubble);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL，`Cannot find module .../poison-bubble.js`

- [ ] **Step 3: 写实现**

`frontend/webview/fx/effects/poison-bubble.js`：

```js
// Poison bubbles up: a few slow puffs that drift upward and spread. Sickly yellow-green, muted -
// it must stay clearly weaker than an impact so it does not compete with damage feedback.
import { Particles } from "../sim.js";

export const poisonBubble = {
  meta: {
    name: "Poison bubbles",
    size: [56, 56],
    origin: [28, 28],
    duration: 0.9,
    options: {
      palette: ["#0a1408", "#1a2a10", "#33501a", "#557a24", "#8aa83c", "#c9dc7a"],
      seed: 11,
    },
  },

  create(o) {
    const C = o.palette;
    const ps = Particles(o.seed);
    for (let i = 0; i < 12; i++) {
      const x = ((i % 4) - 1.5) * 9;
      ps.spawn("smoke", x, 12, ((i % 3) - 1) * 7, -14 - (i % 4) * 6, 0.55 + (i % 3) * 0.12, C[3 + (i % 2)], 1 + (i % 2));
    }
    let t = 0;
    return {
      update(dt) {
        t += dt;
        ps.update(dt);
      },
      draw(p) {
        ps.draw(p);
      },
    };
  },
};
```

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add frontend/webview/fx/effects/poison-bubble.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): poison-bubble effect"
```

---

### Task 5: 事件映射纯函数（暴击 + 减少动效）

**Files:**
- Create: `frontend/webview/fx/plan.js`
- Modify: `frontend/webview/fx/fx.test.mjs`, `frontend/webview/store.js`, `frontend/webview/views/fx-layer.js`

- [ ] **Step 1: 写失败测试**

追加到 `frontend/webview/fx/fx.test.mjs` 末尾：

```js
import { effectsFor, CRIT_DAMAGE } from "./plan.js";

const kindOf = (cardId) => ({ strike: "attack", defend: "skill", bash: "power" })[cardId] || "attack";

test("effectsFor maps enemy damage to a hit-spark", () => {
  const out = effectsFor({ kind: "damage", target: "e1", hp_loss: 6 }, kindOf, false);
  assert.equal(out.length, 1);
  assert.equal(out[0].effect, "hit-spark");
  assert.equal(out[0].target, "e1");
  assert.equal(out[0].palette, undefined);
});

test("effectsFor upgrades a big hit to the fire palette", () => {
  const out = effectsFor({ kind: "damage", target: "e1", hp_loss: CRIT_DAMAGE }, kindOf, false);
  assert.equal(out[0].effect, "hit-spark");
  assert.ok(Array.isArray(out[0].palette) && out[0].palette.length >= 4);
});

test("effectsFor ignores damage taken by the player", () => {
  assert.deepEqual(effectsFor({ kind: "damage", target: "player", hp_loss: 9 }, kindOf, false), []);
});

test("effectsFor maps a card play to a kind-coloured card-burst", () => {
  const out = effectsFor({ kind: "card_played", card: "bash" }, kindOf, false);
  assert.equal(out[0].effect, "card-burst");
  assert.equal(out[0].target, "player");
  assert.ok(Array.isArray(out[0].palette));
});

test("effectsFor maps block, heal and poison", () => {
  assert.equal(effectsFor({ kind: "block_gain", target: "player", amount: 5 }, kindOf, false)[0].effect, "block-shield");
  assert.equal(effectsFor({ kind: "heal", target: "player", amount: 6 }, kindOf, false)[0].effect, "heal-aura");
  assert.equal(effectsFor({ kind: "status", target: "e1", status: "poison", amount: 3 }, kindOf, false)[0].effect, "poison-bubble");
  assert.deepEqual(effectsFor({ kind: "status", target: "e1", status: "weak", amount: 3 }, kindOf, false), []);
});

test("effectsFor yields nothing when reduced motion is on", () => {
  assert.deepEqual(effectsFor({ kind: "damage", target: "e1", hp_loss: 20 }, kindOf, true), []);
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: FAIL，`Cannot find module .../plan.js`

- [ ] **Step 3: 写实现**

`frontend/webview/fx/plan.js`：

```js
// Backend event -> fx requests. Pure and DOM-free on purpose: this is the only place that knows
// which event deserves which effect, so it is the only place the mapping tests have to cover.
import { PAL } from "./color.js";

export const CRIT_DAMAGE = 15;

const KIND_PALETTE = { attack: PAL.attack, skill: PAL.skill, power: PAL.power };

const asTarget = (target) => (target === "player" ? "player" : target);

export function effectsFor(event, kindOf = () => "attack", reduceMotion = false) {
  if (!event || reduceMotion) return [];
  switch (event.kind) {
    case "damage": {
      if (event.target === "player") return [];
      const hit = event.hp_loss ?? event.amount ?? 0;
      return hit >= CRIT_DAMAGE
        ? [{ effect: "hit-spark", target: event.target, palette: PAL.fire }]
        : [{ effect: "hit-spark", target: event.target }];
    }
    case "enemy_died":
      return [{ effect: "death-burst", target: event.target }];
    case "card_played": {
      const cardId = event.card;
      const kind = kindOf(cardId) || "attack";
      return [{ effect: "card-burst", target: "player", palette: KIND_PALETTE[kind] || PAL.attack }];
    }
    case "block_gain":
      return event.target === "player" ? [{ effect: "block-shield", target: "player" }] : [];
    case "heal":
      return [{ effect: "heal-aura", target: asTarget(event.target) }];
    case "poison":
      return [{ effect: "poison-bubble", target: asTarget(event.target) }];
    case "status":
      return event.status === "poison"
        ? [{ effect: "poison-bubble", target: asTarget(event.target) }]
        : [];
    default:
      return [];
  }
}
```

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: PASS（新增 6 个用例）

- [ ] **Step 5: 接进 store.js**

`frontend/webview/store.js`：把 `import { PAL } from "./fx/color.js";` 换成

```js
import { effectsFor } from "./fx/plan.js";
```

删除 `KIND_PALETTE`、`spawnFx`、旧的 `spawnEffects`，替换为：

```js
  // The event -> effect table lives in fx/plan.js (pure, unit-tested); this only drains it into
  // the queue the fx-layer pulls from each frame.
  function spawnEffects(events) {
    const kindOf = (cardId) => (hand.value.find((c) => c.card_id === cardId) || {}).kind || "attack";
    const reduce = Boolean(state.settings.reducedMotion);
    for (const event of events) {
      for (const req of effectsFor(event, kindOf, reduce)) state.fx.push(req);
    }
  }
```

- [ ] **Step 6: 登记新特效**

`frontend/webview/views/fx-layer.js`：在 import 块追加

```js
import { blockShield } from "../fx/effects/block-shield.js";
import { healAura } from "../fx/effects/heal-aura.js";
import { poisonBubble } from "../fx/effects/poison-bubble.js";
```

并把 `EFFECTS` 常量换成

```js
const EFFECTS = {
  "hit-spark": hitSpark,
  "death-burst": deathBurst,
  "card-burst": cardBurst,
  "block-shield": blockShield,
  "heal-aura": healAura,
  "poison-bubble": poisonBubble,
};
```

- [ ] **Step 7: 视觉自检**

Run: `node tools/fx_render.mjs --out var/fx/contact-sheet.png --scale 4`
Expected: 打印 `6 effects -> ...(1280x1920)`，打开 PNG 能看到 6 行 × 4 帧。若某个特效在某帧是空白的，调它的 `duration`/粒子数后重跑。

- [ ] **Step 8: 真浏览器验证**

Run: `python -m frontend.web_gui --port 8090 --api-port 8765 --store memory`（后台）
然后打开 `http://127.0.0.1:8090/fx/preview.html`，逐个点 play。
Expected: 6 个特效都能播放；格挡是蓝环、治疗是绿光点、中毒是黄绿气泡，互不混淆。

- [ ] **Step 9: 提交**

```bash
git add frontend/webview/fx/plan.js frontend/webview/store.js frontend/webview/views/fx-layer.js frontend/webview/fx/fx.test.mjs
git commit -m "feat(fx): event-to-effect plan, crit variant and reduced-motion gate"
```

---

### Task 6: 回归与收尾

**Files:**
- Modify: `docs/ART.md`（若其中列出特效清单，需同步）

- [ ] **Step 1: JS 单测全绿**

Run: `node --test frontend/webview/fx/fx.test.mjs`
Expected: 全 PASS，0 fail

- [ ] **Step 2: 全量 Python 测试**

Run: `python -m unittest discover -s tests -t .`
Expected: 全绿（本次改动不碰 Python，应无变化）

- [ ] **Step 3: 冒烟一局**

Run: `python -m frontend.web_gui --port 8090 --api-port 8765 --store memory`（后台），浏览器打完第 1 层。
Expected: 出牌有牌特效、命中红色、受击格挡有蓝环、吃治疗有绿光、中毒有气泡；开「减少动效」后全部消失且游戏照常可玩。

- [ ] **Step 4: 提交**

```bash
git add docs/ART.md
git commit -m "docs(fx): note the new combat effects"
```

---

## Self-Review

- **覆盖**：3 个新特效（Task 2/3/4）、暴击变体与「减少动效」开关（Task 5）、视觉自检工具（Task 1）、回归（Task 6）。用户诉求「增加特效」有对应任务。
- **占位符**：无 TBD / 「适当处理」；每个代码步骤都给了完整实现。
- **类型一致性**：`effectsFor(event, kindOf, reduceMotion)` 在 Task 5 的测试、`plan.js`、`store.js` 三处签名一致；`EFFECTS` 的键（`hit-spark`/`death-burst`/`card-burst`/`block-shield`/`heal-aura`/`poison-bubble`）与 `plan.js` 返回的 `effect` 字段逐一对应；`meta.options.palette` 均为 hex 字符串数组，满足 `fit()` 的输入约定。
- **已知边界**：`fx-layer.js` 的 `anchorRect` 只认 `"player"` 与 `.enemy[data-id]`；事件里若 `target` 是名字而非 id，`anchorRect` 返回 null，特效被静默跳过（既有行为，不在本次范围）。
