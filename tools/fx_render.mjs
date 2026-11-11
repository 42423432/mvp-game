// Headless contact sheet for the pixel FX: runs each effect to a few timestamps, composites
// through the same frame/painter/composite path the browser uses, and writes one PNG.
// Zero dependencies (node:zlib) so it runs in CI and in a sandbox without npm install.
import { deflateSync } from "node:zlib";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { createFrame, clearFrame, composite } from "../frontend/webview/fx/frame.js";
import { painter } from "../frontend/webview/fx/painter.js";
import { createFx } from "../frontend/webview/fx/index.js";
import { hitSpark } from "../frontend/webview/fx/effects/hit-spark.js";
import { deathBurst } from "../frontend/webview/fx/effects/death-burst.js";
import { cardBurst } from "../frontend/webview/fx/effects/card-burst.js";
import { blockShield } from "../frontend/webview/fx/effects/block-shield.js";
import { healAura } from "../frontend/webview/fx/effects/heal-aura.js";
import { poisonBubble } from "../frontend/webview/fx/effects/poison-bubble.js";
import { critBurst } from "../frontend/webview/fx/effects/crit-burst.js";

export const EFFECTS = {
  "hit-spark": hitSpark,
  "death-burst": deathBurst,
  "card-burst": cardBurst,
  "block-shield": blockShield,
  "heal-aura": healAura,
  "poison-bubble": poisonBubble,
  "crit-burst": critBurst,
};

const BG = [16, 16, 24];
const SAMPLES = [0.08, 0.22, 0.4, 0.6];
const CELL = 80;
// Effects draw a halo wider than their own meta.size (the browser paints them into one 480x270
// canvas, so nothing is clipped there). Rendering into a padded frame keeps the glow round instead
// of letting it end on the effect's bounding box and showing a hard square edge.
const MARGIN = 26;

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
  ihdr[9] = 6; // colour type RGBA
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

function renderSamples(effect) {
  const [mw, mh] = effect.meta.size;
  const w = mw + MARGIN * 2;
  const h = mh + MARGIN * 2;
  const frames = [];
  const out = new Uint8ClampedArray(w * h * 4);
  for (const frac of SAMPLES) {
    const fx = createFx(effect, {});
    const frame = createFrame(w, h);
    clearFrame(frame);
    const target = effect.meta.duration * frac;
    let t = 0;
    while (t < target && !fx.done()) {
      fx.update(1 / 60);
      t += 1 / 60;
    }
    // The browser places each effect by its anchor (setOffset), so the renderer has to do the same
    // or every effect is drawn clipped into the top-left corner.
    const p = painter(frame);
    p.setOffset(effect.meta.origin[0] + MARGIN, effect.meta.origin[1] + MARGIN);
    fx.draw(p);
    composite(frame, out, BG);
    frames.push(new Uint8ClampedArray(out));
  }
  return { frames, w, h };
}

export function contactSheet(names, scale = 4) {
  const cols = SAMPLES.length;
  // The cell has to fit the largest effect in the sheet: a cell smaller than an effect spills its
  // bottom rows into the next row's tile and looks like a clipped arc.
  const biggest = Math.max(...names.map((name) => {
    const effect = EFFECTS[name];
    if (!effect) throw new Error(`unknown effect: ${name}`);
    return Math.max(...effect.meta.size);
  }));
  const cell = Math.max(CELL, biggest + 8 + MARGIN * 2);
  const cellPx = cell * scale;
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
    const { frames, w, h } = renderSamples(effect);
    frames.forEach((img, col) => {
      const dstX = col * cellPx + ((cell - w) / 2) * scale;
      const dstY = row * cellPx + ((cell - h) / 2) * scale;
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

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  main(process.argv.slice(2));
}
