// Two-buffer pixel frame. `color` holds opaque / dithered / translucent pixels; `light` holds
// additive glow layered on top. Pixel format is 0xAABBGGRR (alpha in the top byte).

export function createFrame(w, h) {
  return { w, h, color: new Uint32Array(w * h), light: new Uint32Array(w * h) };
}

export function clearFrame(f) {
  f.color.fill(0);
  f.light.fill(0);
}

// Composite into a transparent RGBA buffer: colour pixels keep their alpha, light pixels turn
// into semi-transparent glow, empty pixels stay clear. The ink theme needs the wash background
// to show through, so the canvas cannot paint an opaque rectangle over the whole stage.
export function compositeTransparent(f, out) {
  for (let i = 0; i < f.color.length; i++) {
    const c = f.color[i];
    const l = f.light[i];
    if (!c && !l) {
      out[i * 4 + 3] = 0;
      continue;
    }
    let r = 0, g = 0, b = 0, a = 0;
    if (c) {
      a = (c >>> 24) & 0xff;
      b = (c >>> 16) & 0xff;
      g = (c >>> 8) & 0xff;
      r = c & 0xff;
    }
    if (l) {
      const k = ((l >>> 24) & 0xff) / 255;
      r = Math.min(255, r + (l & 0xff) * k);
      g = Math.min(255, g + ((l >>> 8) & 0xff) * k);
      b = Math.min(255, b + ((l >>> 16) & 0xff) * k);
      a = Math.max(a, Math.round(255 * k));
    }
    out[i * 4] = r;
    out[i * 4 + 1] = g;
    out[i * 4 + 2] = b;
    out[i * 4 + 3] = a;
  }
}
// Composite `color` over an opaque background, then add `light`, into an RGBA Uint8ClampedArray
// (ImageData.data). Light pixels store the light color in RGB and intensity in alpha.
export function composite(f, out, bg) {
  const [br, bgc, bb] = bg;
  for (let i = 0; i < f.color.length; i++) {
    let r = br, g = bgc, b = bb;
    const c = f.color[i];
    if (c) {
      const ca = (c >>> 24) & 0xff, cb = (c >>> 16) & 0xff, cg = (c >>> 8) & 0xff, cr = c & 0xff;
      const inv = 1 - ca / 255;
      r = cr + (br - cr) * inv;
      g = cg + (bgc - cg) * inv;
      b = cb + (bb - cb) * inv;
    }
    const l = f.light[i];
    if (l) {
      const la = (l >>> 24) & 0xff, lb = (l >>> 16) & 0xff, lg = (l >>> 8) & 0xff, lr = l & 0xff;
      const k = la / 255;
      r = Math.min(255, r + lr * k);
      g = Math.min(255, g + lg * k);
      b = Math.min(255, b + lb * k);
    }
    out[i * 4] = r;
    out[i * 4 + 1] = g;
    out[i * 4 + 2] = b;
    out[i * 4 + 3] = 255;
  }
}
