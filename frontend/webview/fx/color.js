// Palette ramps (dark -> bright) and color helpers. Ramps are hex strings; painter code works
// with [r, g, b] triples produced by hex() / fit().
export const PAL = {
  hit: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a", "#fff6d6", "#ffffff"],
  death: ["#160a14", "#3a0e24", "#6b1230", "#a81f3a", "#e2533a", "#ffa24a", "#ffe08a", "#fff6e0"],
  fire: ["#4a1712", "#8a1f17", "#c9281f", "#f2561d", "#ff8a2a", "#ffc23d", "#ffe26b", "#fff3a6", "#ffffff"],
  attack: ["#2a0508", "#5c0d10", "#a3161a", "#e23a22", "#ff8a3c", "#ffd27a"],
  skill: ["#061a2a", "#0b3050", "#124c7a", "#1f6fa8", "#3fa0d8", "#8fd0f0"],
  power: ["#16061f", "#2a0e3e", "#4a1a6b", "#7a2ba0", "#b04ad8", "#e0a0ff"],
  smoke: ["#0b0b0e", "#1a1a20", "#2a2a33", "#3c3c46", "#565662", "#777783"],
};

export function hex(hex) {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

// Pack RGBA into 0xAABBGGRR (little-endian RGBA: matches ImageData byte order on LE platforms).
export function rgba(r, g, b, a = 255) {
  return (((a << 24) | (b << 16) | (g << 8) | r) >>> 0);
}

export function mix(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

// Resample a ramp to exactly n colors (dark -> bright), returning [r, g, b] triples.
export function fit(palette, n) {
  const ramp = palette.map(hex);
  const out = [];
  for (let i = 0; i < n; i++) {
    out.push(ramp[Math.min(ramp.length - 1, Math.round((i * (ramp.length - 1)) / (n - 1)))]);
  }
  return out;
}
