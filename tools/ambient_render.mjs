// Headless preview of the ambient mote fields: one row per preset, a few seconds apart, over a
// dim body silhouette. Run it to judge density and spread without opening a browser.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";

import { createFrame, composite, clearFrame } from "../frontend/webview/fx/frame.js";
import { painter } from "../frontend/webview/fx/painter.js";
import { createField, PRESETS } from "../frontend/webview/fx/ambient.js";
import { hex } from "../frontend/webview/fx/color.js";
import { encodePng } from "./fx_render.mjs";

const CELL_W = 150;
const CELL_H = 220;
const SCALE = 3;
const FEET_X = CELL_W / 2;
const FEET_Y = CELL_H - 30;
const BODY_H = 150;
const BG = [12, 14, 20];
const BODY = [40, 44, 56];
const FLOOR = [40, 46, 60];
const TIMES = [0.7, 1.4, 2.1, 2.8, 3.5];

function drawBody(p) {
  const body = hex("#2c3040");
  p.dot(0, -BODY_H + 18, body, 1);
  p.circle(0, -BODY_H + 16, 11, BODY, 1);
  p.circle(0, -BODY_H + 16, 11, body, 0.9);
  for (let y = -BODY_H + 30; y < 0; y++) for (let x = -13; x <= 13; x++) p.dot(x, y, body, 0.85);
}

function main() {
  const names = Object.keys(PRESETS);
  const cols = TIMES.length;
  const width = cols * CELL_W * SCALE;
  const height = names.length * CELL_H * SCALE;
  const sheet = new Uint8ClampedArray(width * height * 4);

  names.forEach((name, row) => {
    const field = createField(name, 21, BODY_H);
    const frame = createFrame(CELL_W, CELL_H);
    const out = new Uint8ClampedArray(CELL_W * CELL_H * 4);
    let clock = 0;
    TIMES.forEach((target, col) => {
      while (clock < target) {
        field.update(1 / 60);
        clock += 1 / 60;
      }
      clearFrame(frame);
      const p = painter(frame);
      p.setOffset(FEET_X, FEET_Y);
      drawBody(p);
      field.draw(p);
      composite(frame, out, BG);
      // scale into the sheet
      const ox = col * CELL_W * SCALE;
      const oy = row * CELL_H * SCALE;
      for (let y = 0; y < CELL_H * SCALE; y++) {
        for (let x = 0; x < CELL_W * SCALE; x++) {
          const si = (((y / SCALE) | 0) * CELL_W + ((x / SCALE) | 0)) * 4;
          const di = ((oy + y) * width + ox + x) * 4;
          sheet[di] = out[si];
          sheet[di + 1] = out[si + 1];
          sheet[di + 2] = out[si + 2];
          sheet[di + 3] = 255;
        }
      }
      // floor line
      const fy = oy + FEET_Y * SCALE;
      for (let x = 0; x < CELL_W * SCALE; x++) {
        const i = (fy * width + ox + x) * 4;
        sheet[i] = FLOOR[0];
        sheet[i + 1] = FLOOR[1];
        sheet[i + 2] = FLOOR[2];
      }
    });
  });

  const out = resolve(process.argv[2] || "var/fx/ambient-sheet.png");
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, encodePng(width, height, sheet));
  console.log(`ambient sheet -> ${out} (${width}x${height}, rows: ${names.join(", ")})`);
}

main();
