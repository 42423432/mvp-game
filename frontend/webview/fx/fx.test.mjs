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
