// Headless rig preview: applies the pose maths from frontend/webview/fx/pose.js to a stick
// silhouette and writes one PNG, so the curves can be checked without a browser. It is a maths
// check, not an art check: the real characters are PNG portraits driven by the same pose.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";

import { combinePose, DEAD_POSE, idlePose, makeIdle, reactionPose, REACTIONS, seedOf } from "../frontend/webview/fx/pose.js";
import { encodePng } from "./fx_render.mjs";

const CELL_W = 170; // matches a real .enemy column (164px) so the death pose is judged honestly
const CELL_H = 150;
const SCALE = 2;
const FEET_X = Math.round(CELL_W / 2);
const FEET_Y = CELL_H - 18;
const BG = [14, 16, 22];
const FLOOR = [42, 48, 62];

// Silhouette parts in local space (origin at the feet, y grows downward).
const PARTS = [
  { type: "circle", cx: 0, cy: -78, r: 11 }, // head
  { type: "rect", x0: -13, x1: 13, y0: -66, y1: -30 }, // torso
  { type: "rect", x0: -20, x1: -13, y0: -64, y1: -34 }, // left arm
  { type: "rect", x0: 13, x1: 20, y0: -64, y1: -34 }, // right arm
  { type: "rect", x0: -11, x1: -2, y0: -32, y1: -1 }, // left leg
  { type: "rect", x0: 2, x1: 11, y0: -32, y1: -1 }, // right leg
  { type: "segment", x0: 14, y0: -58, x1: 30, y1: -74, w: 2.4 }, // weapon
];

function localHit(x, y) {
  for (const p of PARTS) {
    if (p.type === "circle") {
      const dx = x - p.cx, dy = y - p.cy;
      if (dx * dx + dy * dy <= p.r * p.r) return true;
    } else if (p.type === "rect") {
      if (x >= p.x0 && x <= p.x1 && y >= p.y0 && y <= p.y1) return true;
    } else {
      const vx = p.x1 - p.x0, vy = p.y1 - p.y0;
      const wx = x - p.x0, wy = y - p.y0;
      const t = Math.max(0, Math.min(1, (wx * vx + wy * vy) / (vx * vx + vy * vy)));
      const dx = wx - vx * t, dy = wy - vy * t;
      if (dx * dx + dy * dy <= p.w * p.w) return true;
    }
  }
  return false;
}

function drawPose(sheet, sheetW, colX, colY, pose, tint) {
  const rad = (pose.rot * Math.PI) / 180;
  const cos = Math.cos(-rad);
  const sin = Math.sin(-rad);
  for (let py = 0; py < CELL_H; py++) {
    for (let px = 0; px < CELL_W; px++) {
      // inverse of: scale -> rotate -> translate (about the feet)
      let x = px - FEET_X - pose.dx;
      let y = py - FEET_Y - pose.dy;
      const rx = (x * cos - y * sin) / pose.sx;
      const ry = (x * sin + y * cos) / pose.sy;
      if (!localHit(rx, ry)) continue;
      const shade = Math.max(0, Math.min(1, 1 - (ry + 78) / 160));
      const r = Math.round(tint[0] * (0.55 + 0.45 * shade) + 255 * pose.flash * 0.5);
      const g = Math.round(tint[1] * (0.55 + 0.45 * shade) + 90 * pose.flash * 0.5);
      const b = Math.round(tint[2] * (0.55 + 0.45 * shade) + 70 * pose.flash * 0.5);
      const i = ((colY + py) * sheetW + (colX + px)) * 4;
      sheet[i] = Math.min(255, r);
      sheet[i + 1] = Math.min(255, g);
      sheet[i + 2] = Math.min(255, b);
      sheet[i + 3] = 255;
    }
  }
}

function fillCell(sheet, sheetW, x0, y0) {
  for (let y = 0; y < CELL_H * SCALE; y++) {
    for (let x = 0; x < CELL_W * SCALE; x++) {
      const sx = x0 + x, sy = y0 + y;
      const i = (sy * sheetW + sx) * 4;
      const floor = Math.abs(y / SCALE - FEET_Y) < 1;
      sheet[i] = floor ? FLOOR[0] : BG[0];
      sheet[i + 1] = floor ? FLOOR[1] : BG[1];
      sheet[i + 2] = floor ? FLOOR[2] : BG[2];
      sheet[i + 3] = 255;
    }
  }
}

function main() {
  const idle = makeIdle(seedOf("e0"));
  const rows = [
    { label: "idle", tint: [126, 176, 226], frames: Array.from({ length: 8 }, (_, i) => idlePose(i * 0.55, idle)) },
    { label: "hurt", tint: [226, 128, 110], frames: Array.from({ length: 8 }, (_, i) => combinePose({ dx: 0, dy: 0, rot: 0, sx: 1, sy: 1, flash: 0 }, reactionPose("hurt", (REACTIONS.hurt * i) / 7))) },
    { label: "attack", tint: [240, 176, 96], frames: Array.from({ length: 8 }, (_, i) => reactionPose("attack", (REACTIONS.attack * i) / 7)) },
    { label: "block", tint: [120, 200, 240], frames: Array.from({ length: 8 }, (_, i) => reactionPose("block", (REACTIONS.block * i) / 7)) },
    { label: "dead", tint: [150, 150, 160], frames: Array.from({ length: 8 }, () => ({ ...DEAD_POSE })) },
  ];
  const cols = 8;
  const width = cols * CELL_W * SCALE;
  const height = rows.length * CELL_H * SCALE;
  const sheet = new Uint8ClampedArray(width * height * 4).fill(255);

  rows.forEach((row, r) => {
    row.frames.forEach((pose, c) => {
      const x0 = c * CELL_W * SCALE;
      const y0 = r * CELL_H * SCALE;
      fillCell(sheet, width, x0, y0);
      // 1x silhouette, then nearest-neighbour upscale into the cell
      const scratch = new Uint8ClampedArray(CELL_W * CELL_H * 4);
      drawPose(scratch, CELL_W, 0, 0, pose, row.tint);
      for (let y = 0; y < CELL_H * SCALE; y++) {
        for (let x = 0; x < CELL_W * SCALE; x++) {
          const si = (((y / SCALE) | 0) * CELL_W + ((x / SCALE) | 0)) * 4;
          if (!scratch[si + 3]) continue;
          const di = ((y0 + y) * width + (x0 + x)) * 4;
          sheet[di] = scratch[si];
          sheet[di + 1] = scratch[si + 1];
          sheet[di + 2] = scratch[si + 2];
        }
      }
    });
  });

  const out = resolve(process.argv[2] || "var/fx/rig-sheet.png");
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, encodePng(width, height, sheet));
  console.log(`rig sheet -> ${out} (${width}x${height}, rows: ${rows.map((r) => r.label).join(", ")})`);
}

main();

