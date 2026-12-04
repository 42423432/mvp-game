import {createFrameLoop} from '../app/frame-loop.js';
import {portraitSource} from '../portraits.js';
// A character on the stage: one flat portrait driven by the rig maths in fx/pose.js.
//
// The component owns a rAF loop and writes style.transform directly instead of going through
// reactive state: a per-frame reactive write would re-render the whole combat view 60x/second.
// Reduced motion (setting or OS preference) leaves the portrait completely still.
import { combinePose, cssFlash, cssTransform, DEAD_POSE, idlePose, makeIdle, reactionPose, seedOf } from "../fx/pose.js";

export const CharacterRig = {
  mixins:[portraitSource],
  props: {
    store: { type: Object, required: true },
    target: { type: String, required: true },
    alt: { type: String, default: "" },
    dead: { type: Boolean, default: false },
    width: { type: Number, default: 118 },
  },
  template: `
  <div class="rig" ref="box" :style="{ width: width + 'px' }">
    <img v-if="!missing" ref="img" class="rig-img" :src="portraitSrc" :alt="alt" draggable="false" @error="portraitError">
    <div v-else class="rig-glyph" :title="alt" aria-hidden="true">{{ (alt || '？').slice(0, 1) }}</div>
    <div class="rig-shadow" aria-hidden="true"></div>
  </div>
  `,
  mounted() {
    this.idle = makeIdle(seedOf(this.target));
    this.clock = 0;
    this.last = 0;
    this.seq = -1;
    this.kind = "";
    this.age = 0;
    // jsdom (the flow test) has no animation frames unless it is created with pretendToBeVisual;
    // the rig must not throw there, it simply stays in the rest pose.
    if (typeof globalThis.requestAnimationFrame !== "function") return;
    this.motionQuery=window.matchMedia?.('(prefers-reduced-motion: reduce)');
    this._loop=createFrameLoop({frame:this.tick,active:()=>!this.still()});
    this._motionChanged=()=>{if(this.still())this.settle();this._loop.refresh();};
    this._unwatchMotion=Vue.watch(()=>this.store.state.settings.reducedMotion,this._motionChanged);
    this.motionQuery?.addEventListener('change',this._motionChanged);
    this._motionChanged();
  },
  beforeUnmount() {
    this._loop?.destroy();this._unwatchMotion?.();
    this.motionQuery?.removeEventListener('change',this._motionChanged);
  },
  methods: {
    still() {
      const motionOff = this.store?.state?.settings?.reducedMotion;
      const osOff = this.motionQuery ? this.motionQuery.matches : typeof window !== "undefined" && window.matchMedia
        ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
        : false;
      return Boolean(motionOff || osOff);
    },
    settle() {
      const box = this.$refs.box;
      const img = this.$refs.img;
      if (box) {
        box.style.transform = this.dead ? cssTransform(DEAD_POSE) : "";
        box.style.opacity = "";
      }
      if (img) img.style.filter = "";
      const shadow = this.$refs.box && this.$refs.box.querySelector(".rig-shadow");
      if (shadow) {
        shadow.style.opacity = "";
        shadow.style.transform = "";
      }
    },
    tick(now) {
      const dt = this.last ? Math.min(0.05, (now - this.last) / 1000) : 0;
      this.last = now;
      this.clock += dt;
      if (this.still()) {
        this.settle();
        return;
      }
      const box = this.$refs.box;
      if (!box) return;
      const impulse = this.store?.state?.charImpulse?.[this.target];
      if (impulse && impulse.seq !== this.seq) {
        this.seq = impulse.seq;
        this.kind = impulse.kind;
        this.age = 0;
      } else {
        this.age += dt;
      }
      let pose = idlePose(this.clock, this.idle);
      if (this.dead) pose = { ...DEAD_POSE };
      else if (this.kind) pose = combinePose(pose, reactionPose(this.kind, this.age));
      box.style.transform = cssTransform(pose);
      const img = box.querySelector(".rig-img");
      if (img) img.style.filter = cssFlash(pose);
      const shadow = box.querySelector(".rig-shadow");
      if (shadow) {
        // the shadow squashes as the character sinks: the cheapest depth cue that reads as weight
        shadow.style.opacity = (0.55 - Math.min(0.3, Math.abs(pose.dy) * 0.04)).toFixed(2);
        shadow.style.transform = `scaleX(${(1 + Math.abs(pose.dx) * 0.02).toFixed(2)})`;
      }
    },
  },
};
