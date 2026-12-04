import {createFrameLoop} from '../app/frame-loop.js';
// A low-res pixel canvas overlaying the combat stage. It reads store.state.fx (a list of spawn
// requests), resolves each target's DOM position into canvas coordinates, and steps the active
// effects with requestAnimationFrame. The canvas is upscaled with image-rendering: pixelated.
import { createFrame, clearFrame, compositeTransparent } from "../fx/frame.js";
import { painter } from "../fx/painter.js";
import { createFx } from "../fx/index.js";
import { hitSpark } from "../fx/effects/hit-spark.js";
import { deathBurst } from "../fx/effects/death-burst.js";
import { cardBurst } from "../fx/effects/card-burst.js";
import { blockShield } from "../fx/effects/block-shield.js";
import { healAura } from "../fx/effects/heal-aura.js";
import { poisonBubble } from "../fx/effects/poison-bubble.js";
import { critBurst } from "../fx/effects/crit-burst.js";
import { createField, pickPreset } from "../fx/ambient.js";
import { seedOf } from "../fx/pose.js";

const EFFECTS = {
  "hit-spark": hitSpark,
  "death-burst": deathBurst,
  "card-burst": cardBurst,
  "block-shield": blockShield,
  "heal-aura": healAura,
  "poison-bubble": poisonBubble,
  "crit-burst": critBurst,
};
const FX_W = 480, FX_H = 270;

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
      const el = target === "player"
        ? document.querySelector(".hero-side")
        : [...document.querySelectorAll(".foe[data-enemy-id]")].find(node => node.dataset.enemyId === String(target));
      if (!el || !this.el()) return null;
      const stage = this.el().getBoundingClientRect();
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height || !stage.width || !stage.height) return null;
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
    // Every character idles a small column of motes. One field per body, created on demand and
    // dropped when the body leaves the stage, so a fight with three enemies stays at ~40 specks.
    ambientTargets() {
      const combat = (this.store.state.view && this.store.state.view.combat) || null;
      const list = [{ key: "player", preset: "hero" }];
      for (const enemy of (combat && combat.enemies) || []) {
        if (enemy && enemy.id) list.push({ key: enemy.id, preset: pickPreset(enemy) });
      }
      return list;
    },
    drawAmbient(p, dt) {
      const canvas = this.el();
      if (!canvas || this.store.state.settings.reducedMotion) return;
      if (!this._fields) this._fields = new Map();
      const sx = FX_W / canvas.clientWidth;
      const sy = FX_H / canvas.clientHeight;
      const seen = new Set();
      for (const { key, preset } of this.ambientTargets()) {
        const rect = this.anchorRect(key);
        if (!rect) continue;
        seen.add(key);
        let field = this._fields.get(key);
        if (!field || field.preset !== preset) {
          field = createField(preset, seedOf(key), Math.max(24, rect.h * sy));
          this._fields.set(key, field);
        }
        field.update(dt);
        // anchor at the feet: motes rise through the body, never out of the floor
        p.setOffset(rect.x * sx, (rect.y + rect.h / 2) * sy);
        field.draw(p);
      }
      for (const key of [...this._fields.keys()]) {
        if (!seen.has(key)) this._fields.delete(key);
      }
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
      if (!ctx) return;
      clearFrame(this._frame);
      const p = painter(this._frame);
      this.drawAmbient(p, dt);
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
      compositeTransparent(this._frame, this._img.data);
      ctx.putImageData(this._img, 0, 0);

    },
  },
  mounted() {
    this._frame = createFrame(FX_W, FX_H);
    // jsdom (the flow test) has no ImageData or canvas 2D context; skip the RAF loop there.
    if (typeof ImageData === "undefined") return;
    this._img = new ImageData(FX_W, FX_H);
    this.motionQuery=window.matchMedia?.('(prefers-reduced-motion: reduce)');
    const still=()=>Boolean(this.store.state.settings.reducedMotion||this.motionQuery?.matches);
    this._loop=createFrameLoop({frame:this.tick,active:()=>!still()});
    this._motionChanged=()=>{
      if(still()){this.active=[];this._fields?.clear();this.store.state.fx.splice(0);this.el()?.getContext('2d')?.clearRect(0,0,FX_W,FX_H);}
      this._loop.refresh();
    };
    this._unwatchMotion=Vue.watch(()=>[this.store.state.settings.reducedMotion,this.store.state.fx.length],this._motionChanged);
    this.motionQuery?.addEventListener('change',this._motionChanged);
    this._motionChanged();
  },
  beforeUnmount() {
    this._loop?.destroy();this._unwatchMotion?.();
    this.motionQuery?.removeEventListener('change',this._motionChanged);
  },
  template: `
  <canvas ref="canvas" class="fx-canvas" :width="480" :height="270" aria-hidden="true"></canvas>
  `,
};
