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

import { createFrame, clearFrame, composite } from "./frame.js";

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

import { painter } from "./painter.js";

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
  p.line(2, 2, 10, 2, [255, 255, 255]);
  assert.equal(f.color[2 * 20 + 2], 0xffffffff);
  assert.equal(f.color[2 * 20 + 10], 0xffffffff);
});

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

import { createFx } from "./index.js";
import { hitSpark } from "./effects/hit-spark.js";

test("createFx runs an effect to completion", () => {
  const fx = createFx(hitSpark, { palette: ["#000", "#fff", "#fff", "#fff", "#fff", "#fff", "#fff", "#fff"] });
  const f = createFrame(64, 64);
  let frames = 0;
  while (!fx.done() && frames < 100) { fx.update(1 / 30); fx.draw(painter(f)); frames++; }
  assert.ok(frames > 0);
  assert.ok(fx.done());
});
