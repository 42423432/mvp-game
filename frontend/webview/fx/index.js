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
