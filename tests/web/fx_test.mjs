import test from "node:test";
import assert from "node:assert/strict";
import { Rng } from "../../frontend/webview/fx/rng.js";
import { fit, hex, rgba, mix, PAL } from "../../frontend/webview/fx/color.js";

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

import { createFrame, clearFrame, composite, compositeTransparent } from "../../frontend/webview/fx/frame.js";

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

test("transparent composite preserves the stage and clears expired pixels", () => {
  const frame = createFrame(2, 1);
  const out = new Uint8ClampedArray(8);
  frame.color[0] = rgba(80, 40, 20, 128);
  frame.light[1] = rgba(0, 255, 0, 128);
  compositeTransparent(frame, out);
  assert.deepEqual([...out.slice(0, 4)], [80, 40, 20, 128]);
  assert.deepEqual([...out.slice(4, 8)], [0, 128, 0, 128]);
  clearFrame(frame);
  compositeTransparent(frame, out);
  assert.equal(out[3], 0);
  assert.equal(out[7], 0);
});

import { painter } from "../../frontend/webview/fx/painter.js";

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

test("painter glow keeps the brighter of two overlapping lights", () => {
  const f = createFrame(16, 16);
  const p = painter(f);
  p.setOffset(8, 8);
  p.glow(0, 0, 6, [255, 255, 255], 1);
  const bright = f.light[8 * 16 + 8];
  p.glow(0, 0, 6, [255, 0, 0], 0.2); // dimmer: must not punch a hole in the bright one
  assert.equal(f.light[8 * 16 + 8], bright);
});

import { Particles, Lights } from "../../frontend/webview/fx/sim.js";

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

import { createFx } from "../../frontend/webview/fx/index.js";
import { hitSpark } from "../../frontend/webview/fx/effects/hit-spark.js";

test("createFx runs an effect to completion", () => {
  const fx = createFx(hitSpark, { palette: ["#000", "#fff", "#fff", "#fff", "#fff", "#fff", "#fff", "#fff"] });
  const f = createFrame(64, 64);
  let frames = 0;
  while (!fx.done() && frames < 100) { fx.update(1 / 30); fx.draw(painter(f)); frames++; }
  assert.ok(frames > 0);
  assert.ok(fx.done());
});

// --- shared helpers for the effect-pack tests -------------------------------------------------

function litCount(frame) {
  let n = 0;
  for (let i = 0; i < frame.color.length; i++) if (frame.color[i] || frame.light[i]) n++;
  return n;
}

function runEffect(effect) {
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

import { blockShield } from "../../frontend/webview/fx/effects/block-shield.js";

test("block-shield declares a sane meta", () => {
  assert.ok(blockShield.meta.duration > 0);
  assert.equal(blockShield.meta.size.length, 2);
  assert.ok(blockShield.meta.size[0] >= 48);
  assert.ok(Array.isArray(blockShield.meta.options.palette) && blockShield.meta.options.palette.length >= 4);
});

test("block-shield runs to completion and paints pixels", () => {
  runEffect(blockShield);
});

import { healAura } from "../../frontend/webview/fx/effects/heal-aura.js";

test("heal-aura declares a sane meta", () => {
  assert.ok(healAura.meta.duration > 0.5);
  assert.ok(healAura.meta.size[0] >= 48);
  assert.ok(healAura.meta.options.palette.length >= 4);
});

test("heal-aura runs to completion and paints pixels", () => {
  runEffect(healAura);
});

import { poisonBubble } from "../../frontend/webview/fx/effects/poison-bubble.js";

test("poison-bubble declares a sane meta", () => {
  assert.ok(poisonBubble.meta.duration > 0.5);
  assert.ok(poisonBubble.meta.size[0] >= 48);
  assert.ok(poisonBubble.meta.options.palette.length >= 4);
});

test("poison-bubble runs to completion and paints pixels", () => {
  runEffect(poisonBubble);
});

import { critBurst } from "../../frontend/webview/fx/effects/crit-burst.js";

test("crit-burst declares a sane meta", () => {
  assert.ok(critBurst.meta.duration > 0.5);
  assert.ok(critBurst.meta.size[0] >= 80);
  assert.ok(critBurst.meta.options.palette.length >= 6);
});

test("crit-burst runs to completion and paints pixels", () => {
  runEffect(critBurst);
});

import { rays, shock, cross, hexRing, orbitSparks } from "../../frontend/webview/fx/effects/flash.js";

test("flash helpers stay inside the frame and draw something", () => {
  const f = createFrame(40, 40);
  const p = painter(f);
  p.setOffset(20, 20);
  rays(p, 8, 2, 16, [255, 255, 255], 1);
  shock(p, 12, [255, 255, 255], 1, 2);
  cross(p, 0, 0, 5, [255, 255, 255], 1);
  hexRing(p, 10, [255, 255, 255], 1, 0.3, 2);
  assert.ok(litCount(f) > 0);
});

test("orbitSparks spawns the requested number of particles", () => {
  const ps = Particles(5);
  orbitSparks(ps, 5, 10, 14, 0.4, [255, 255, 255]);
  assert.equal(ps.count, 14);
});

import { effectsFor, CRIT_DAMAGE } from "../../frontend/webview/fx/plan.js";

const kindOf = (cardId) => ({ strike: "attack", defend: "skill", bash: "power" })[cardId] || "attack";

test("effectsFor maps enemy damage to a hit-spark", () => {
  const out = effectsFor({ kind: "damage", target: "e1", hp_loss: 6 }, kindOf, false);
  assert.equal(out.length, 1);
  assert.equal(out[0].effect, "hit-spark");
  assert.equal(out[0].target, "e1");
  assert.equal(out[0].palette, undefined);
});

test("effectsFor upgrades a big hit to crit-burst", () => {
  const out = effectsFor({ kind: "damage", target: "e1", hp_loss: CRIT_DAMAGE }, kindOf, false);
  assert.equal(out[0].effect, "crit-burst");
  assert.equal(out[0].target, "e1");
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

// --- character rig maths (fx/pose.js) ---------------------------------------------------------

import { idlePose, makeIdle, reactionPose, combinePose, seedOf, DEAD_POSE, REACTIONS, cssTransform } from "../../frontend/webview/fx/pose.js";

test("idle pose is deterministic per seed and stays subtle", () => {
  const a = makeIdle(seedOf("e0"));
  const b = makeIdle(seedOf("e0"));
  for (const t of [0, 0.7, 3.2]) assert.deepEqual(idlePose(t, a), idlePose(t, b));
  for (let t = 0; t < 6; t += 0.25) {
    const p = idlePose(t, a);
    assert.ok(Math.abs(p.dx) <= 1.1, "dx " + p.dx);
    assert.ok(p.dy <= 0.01 && p.dy >= -2.8, "dy " + p.dy);
    assert.ok(Math.abs(p.rot) <= 1.2, "rot " + p.rot);
    assert.ok(p.sx > 0.98 && p.sx < 1.02, "sx " + p.sx);
    assert.equal(p.flash, 0);
  }
});

test("different characters breathe out of phase", () => {
  assert.notDeepEqual(idlePose(1.3, makeIdle(seedOf("e0"))), idlePose(1.3, makeIdle(seedOf("e1"))));
});

test("hurt recoils backwards, flashes and squashes", () => {
  const mid = reactionPose("hurt", REACTIONS.hurt * 0.35);
  assert.ok(mid.dx < -1, "must be knocked away from the attacker");
  assert.ok(mid.flash > 0.3);
  assert.ok(mid.sy < 1);
  assert.deepEqual(reactionPose("hurt", REACTIONS.hurt + 0.01), { dx: 0, dy: 0, rot: 0, sx: 1, sy: 1, flash: 0 });
});

test("attack winds up, then lunges forward", () => {
  const wind = reactionPose("attack", REACTIONS.attack * 0.2);
  const lunge = reactionPose("attack", REACTIONS.attack * 0.7);
  assert.ok(wind.dx < 0);
  assert.ok(lunge.dx > 2);
  assert.ok(lunge.rot > 0);
});

test("dead pose topples away from the player instead of shrinking", () => {
  assert.ok(DEAD_POSE.rot >= 40 && DEAD_POSE.rot <= 70, "falls to the right, not flat across a neighbour");
  assert.ok(DEAD_POSE.dy > 0 && DEAD_POSE.dx > 0);
});

test("combinePose clamps and keeps the stronger flash", () => {
  const p = combinePose(
    { dx: 20, dy: 0, rot: 0, sx: 1, sy: 1, flash: 0.2 },
    { dx: 20, dy: 0, rot: -90, sx: 1, sy: 1, flash: 0.8 },
  );
  assert.equal(p.dx, 26);
  assert.equal(p.rot, -80);
  assert.equal(p.flash, 0.8);
});

test("cssTransform emits one transform string", () => {
  const s = cssTransform({ dx: 1.234, dy: -2, rot: 3, sx: 1.01, sy: 0.99, flash: 0 });
  assert.equal(s, "translate3d(1.23px, -2.00px, 0) rotate(3.00deg) scale(1.010, 0.990)");
});

// --- ambient motes around characters (fx/ambient.js) ------------------------------------------

import { createField, pickPreset, PRESETS } from "../../frontend/webview/fx/ambient.js";

test("ambient field reaches a bounded steady state and is deterministic", () => {
  const a = createField("hero", 7, 120);
  const b = createField("hero", 7, 120);
  for (let i = 0; i < 180; i++) {
    a.update(1 / 60);
    b.update(1 / 60);
  }
  assert.equal(a.count, b.count);
  assert.ok(a.count > 0, "field must fill up");
  assert.ok(a.count <= a.capacity, "count " + a.count + " > " + a.capacity);
});

test("ambient motes are recycled instead of piling up", () => {
  const f = createField("enemy", 3, 60); // a short body: motes leave the field quickly
  for (let i = 0; i < 600; i++) f.update(1 / 60);
  assert.ok(f.count <= f.capacity, "count " + f.count + " > " + f.capacity);
});

test("ambient draws pixels inside the frame", () => {
  const f = createField("poison", 11, 100);
  for (let i = 0; i < 90; i++) f.update(1 / 60);
  const frame = createFrame(80, 120);
  const p = painter(frame);
  p.setOffset(40, 110);
  f.draw(p);
  assert.ok(litCount(frame) > 0);
});

test("each preset keeps its own tint", () => {
  assert.notDeepEqual(PRESETS.hero.tint, PRESETS.poison.tint);
  assert.notDeepEqual(PRESETS.enemy.tint, PRESETS.dead.tint);
});

test("pickPreset follows life and poison", () => {
  assert.equal(pickPreset(null), "hero");
  assert.equal(pickPreset({ alive: true, statuses: [] }), "enemy");
  assert.equal(pickPreset({ alive: true, statuses: [{ key: "poison" }] }), "poison");
  assert.equal(pickPreset({ alive: false, statuses: [] }), "dead");
});
