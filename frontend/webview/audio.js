// Procedurally synthesised sound effects, cue for cue with legacy/pygameview/sfx.py.
//
// No asset files and no sample licensing: every cue is a couple of oscillators plus an envelope.
// Browsers refuse audio until a user gesture, so unlock() is called from the first click/keydown;
// after that a missing AudioContext, a suspended context or an exception simply means silence.

let context = null;
let master = null;
let volume = 0.6;
let muted = false;
const lastPlayed = new Map();

// One-shot samples (the meme cues cannot be synthesised). Missing or undecodable files stay
// silent, so a fresh clone without the audio assets still runs.
const SAMPLES = {
  elbow: "/assets/audio/elbow_man.wav",
  quote: "/assets/audio/what_can_i_say.wav",
  chicken: "/assets/audio/chicken_quote.wav",
  guts: "/assets/audio/guts_quote.wav",
};
const sampleBuffers = new Map();
let samplesRequested = false;

async function loadSamples() {
  if (!context) return;
  for (const [name, url] of Object.entries(SAMPLES)) {
    try {
      const response = await fetch(url);
      if (!response.ok) continue;
      const data = await response.arrayBuffer();
      sampleBuffers.set(name, await context.decodeAudioData(data));
    } catch (err) {
      // no asset / no decoder: this cue simply never plays
    }
  }
}

function tone(at, { freq, seconds, wave = "sine", gain = 0.2, sweep = 0 }) {
  const osc = context.createOscillator();
  const amp = context.createGain();
  osc.type = wave;
  osc.frequency.setValueAtTime(freq, at);
  if (sweep) osc.frequency.linearRampToValueAtTime(Math.max(40, freq + sweep), at + seconds);
  const attack = Math.max(0.005, seconds * 0.12);
  amp.gain.setValueAtTime(0.0001, at);
  amp.gain.exponentialRampToValueAtTime(Math.max(0.0002, gain), at + attack);
  amp.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
  osc.connect(amp).connect(master);
  osc.start(at);
  osc.stop(at + seconds + 0.03);
}

function noise(at, seconds, gain = 0.2) {
  const frames = Math.max(1, Math.floor(context.sampleRate * seconds));
  const buffer = context.createBuffer(1, frames, context.sampleRate);
  const data = buffer.getChannelData(0);
  for (let index = 0; index < frames; index += 1) {
    data[index] = (Math.random() * 2 - 1) * (1 - index / frames);
  }
  const source = context.createBufferSource();
  const amp = context.createGain();
  source.buffer = buffer;
  amp.gain.value = gain;
  source.connect(amp).connect(master);
  source.start(at);
}

const CUES = {
  play_card: (at) => {
    tone(at, { freq: 520, seconds: 0.09, wave: "square", gain: 0.16, sweep: 420 });
    tone(at, { freq: 780, seconds: 0.12, gain: 0.1 });
  },
  hit: (at) => {
    noise(at, 0.13, 0.3);
    tone(at, { freq: 150, seconds: 0.12, wave: "sawtooth", gain: 0.16, sweep: -90 });
  },
  block: (at) => {
    tone(at, { freq: 220, seconds: 0.14, gain: 0.24, sweep: -60 });
    noise(at, 0.06, 0.07);
  },
  energy: (at) => tone(at, { freq: 880, seconds: 0.1, gain: 0.18, sweep: 520 }),
  coin: (at) => {
    tone(at, { freq: 1046, seconds: 0.07, wave: "square", gain: 0.14 });
    tone(at, { freq: 1568, seconds: 0.1, gain: 0.12 });
  },
  victory: (at) => {
    tone(at, { freq: 523, seconds: 0.16, gain: 0.2 });
    tone(at + 0.13, { freq: 659, seconds: 0.16, gain: 0.18 });
    tone(at + 0.26, { freq: 784, seconds: 0.22, gain: 0.2 });
  },
  defeat: (at) => {
    tone(at, { freq: 330, seconds: 0.3, wave: "sawtooth", gain: 0.18, sweep: -160 });
    tone(at, { freq: 196, seconds: 0.36, gain: 0.16 });
  },
  heal: (at) => {
    tone(at, { freq: 660, seconds: 0.12, gain: 0.16 });
    tone(at + 0.06, { freq: 990, seconds: 0.16, gain: 0.12 });
  },
  // a stack of cards being riffled: noise burst plus a few paper ticks
  shuffle: (at) => {
    noise(at, 0.16, 0.12);
    tone(at + 0.02, { freq: 1240, seconds: 0.05, wave: "square", gain: 0.05 });
    tone(at + 0.07, { freq: 880, seconds: 0.05, wave: "square", gain: 0.05 });
    tone(at + 0.12, { freq: 1420, seconds: 0.06, wave: "square", gain: 0.045 });
  },
};

export function configure(next) {
  if (typeof next.volume === "number") volume = Math.min(1, Math.max(0, next.volume));
  if (typeof next.muted === "boolean") muted = next.muted;
  if (master) master.gain.value = muted ? 0 : volume;
}

export function unlock() {
  if (context) {
    if (context.state === "suspended") context.resume().catch(() => {});
    return;
  }
  const Ctor = window.AudioContext || window.webkitAudioContext;
  if (!Ctor) return;
  try {
    context = new Ctor();
    master = context.createGain();
    master.gain.value = muted ? 0 : volume;
    master.connect(context.destination);
    if (!samplesRequested) {
      samplesRequested = true;
      loadSamples();
    }
  } catch (err) {
    context = null;
    master = null;
  }
}

export function play(name) {
  if (!context || muted || volume <= 0) return;
  const cue = CUES[name];
  if (!cue) return;
  const at = context.currentTime + 0.005;
  const previous = lastPlayed.get(name) || 0;
  if (at - previous < 0.03) return; // multi-hit swings must not stack into one buzz
  lastPlayed.set(name, at);
  try {
    cue(at);
  } catch (err) {
    // a broken cue must never break combat
  }
}

export function isAvailable() {
  return Boolean(context);
}

export function sampleDuration(name) {
  const buffer = sampleBuffers.get(name);
  return buffer ? buffer.duration : 0;
}

export function playSample(name) {
  if (!context || muted || volume <= 0) return;
  const buffer = sampleBuffers.get(name);
  if (!buffer) return;
  try {
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(master);
    source.start();
  } catch (err) {
    // playback failures stay silent
  }
}
