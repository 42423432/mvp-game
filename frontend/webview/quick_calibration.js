// Short, continuous observations replace the four-point calibration wizard.
// This module measures readiness only; it never emits game input.
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
const distance = (a, b) => Math.hypot(a[0]-b[0], a[1]-b[1]);
const quantile = (values, fraction) => {
  const sorted = [...values].sort((a,b) => a-b);
  const index = (sorted.length-1)*fraction, lower = Math.floor(index), upper = Math.ceil(index);
  return sorted[lower]+(sorted[upper]-sorted[lower])*(index-lower);
};
const median = values => quantile(values, .5);
const summary = values => ({ count:values.length, p10:quantile(values,.1),
  p50:median(values), p90:quantile(values,.9) });
const centerOf = samples => [0,1].map(axis => median(samples.map(sample => sample.center[axis])));
const rounded = value => Math.round(value*1e12)/1e12;

function operatingRect(center) {
  // Move the entire rectangle at image boundaries; never increase sensitivity by shrinking it.
  const left = clamp(center[0]-.275,0,.45), top = clamp(center[1]-.225,0,.55);
  return [left,top,left+.55,top+.45].map(rounded);
}

function validObservation(value) {
  return value && Array.isArray(value.center) && value.center.length === 2 &&
    value.center.every(axis => Number.isFinite(axis) && axis >= 0 && axis <= 1) &&
    Number.isFinite(value.ratio) && value.ratio >= 0 && value.ratio <= 8 &&
    Number.isFinite(value.scale) && value.scale >= .035 && value.scale <= 2 &&
    Number.isInteger(value.open_fingers) && value.open_fingers > 0 && value.open_fingers <= 3;
}

export class QuickCalibration {
  constructor({mode='center'}={}) {
    if (!['center','tune'].includes(mode)) throw new RangeError('Calibration mode must be center or tune');
    this.mode = mode;
    this.reset();
  }

  reset() {
    this.stage = this.mode === 'center' ? 'center' : 'open';
    this.samples = [];
    this.opened = null;
    this.lastTimestamp = null;
    this.result = null;
    this.ready = null;
  }

  _state(progress=0, prompt=null) {
    const phase = this.stage === 'center' ? (this.samples.length ? 'collecting' : 'waiting') : this.stage;
    const message = this.stage === 'pinch'
      ? '接下来让拇指和食指指尖接触，停稳一下。'
      : this.mode === 'center' ? '自然张开手指，停稳约一秒即可开始。' : '先自然张开拇指和食指，停稳一下。';
    this.result = {phase,progress:clamp(progress,0,100),prompt:prompt || message};
    return this.result;
  }

  _append(observed, timestamp) {
    if (this.samples.length) {
      const center = centerOf(this.samples);
      const scale = median(this.samples.map(sample => sample.scale));
      const ratio = median(this.samples.map(sample => sample.ratio));
      const ratioTolerance = this.stage === 'pinch' ? Math.max(.055,ratio*.30) : Math.max(.12,ratio*.22);
      if (distance(observed.center,center) > .035 ||
          distance(observed.center,this.samples[0].center) > .045 ||
          Math.abs(observed.scale-scale) > Math.max(.02,scale*.20) ||
          Math.abs(observed.ratio-ratio) > ratioTolerance) this.samples = [];
    }
    this.samples.push({center:[...observed.center],ratio:observed.ratio,scale:observed.scale,timestamp});
  }

  _profile() {
    const opened = this.stage === 'pinch' ? this.opened : {
      measurements:summary(this.samples.map(sample => sample.ratio)),
      center:centerOf(this.samples), count:this.samples.length,
      duration_ms:this.samples.at(-1).timestamp-this.samples[0].timestamp,
    };
    let close, release, pinched = null;
    if (this.mode === 'tune') {
      pinched = summary(this.samples.map(sample => sample.ratio));
      const gap = opened.measurements.p10-pinched.p90;
      const required = Math.max(.08,.15*opened.measurements.p50);
      if (gap < required) throw new RangeError('捏合还不够明确，请让两指指尖接触后保持。');
      // Same robust boundaries as buildCalibration, with a shorter validated sample window.
      // A very wide open pose must not require fully spreading fingers after every click.
      close = Math.min(pinched.p90+.30*gap, Math.max(.36,pinched.p90+.06));
      release = Math.min(pinched.p90+.70*gap, Math.max(.60,close+.16));
    } else {
      close = clamp(opened.measurements.p50*.36,.22,.36);
      release = clamp(Math.max(close+.14,opened.measurements.p10*.62),close+.14,.65);
    }
    return {
      pointer:{close_ratio:close,release_ratio:release,debounce_ms:70,smoothing_ms:65,
        active_rect:operatingRect(opened.center)},
      summary:{kind:this.mode === 'tune' ? 'quick-tune' : 'auto-center',
        range_calibrated:true,center:opened.center,samples:opened.count,
        duration_ms:opened.duration_ms,open:opened.measurements,
        ...(pinched ? {pinch:pinched,pinch_duration_ms:this.samples.at(-1).timestamp-this.samples[0].timestamp} : {})},
    };
  }

  feed(observed,timestamp) {
    if (!Number.isFinite(timestamp) || timestamp < 0 ||
        (this.lastTimestamp !== null && timestamp < this.lastTimestamp))
      throw new RangeError('Calibration timestamps must be finite and monotonic');
    if (this.ready) return this.ready;
    // Losing observation is an interruption even if it shares the last video timestamp.
    if (!validObservation(observed)) {
      this.lastTimestamp = timestamp;
      this.samples = [];
      return this._state(0,'请把完整的手掌放入画面，保持自然伸展。');
    }
    if (timestamp === this.lastTimestamp) return this.result || this._state();
    const gap = this.lastTimestamp !== null && timestamp-this.lastTimestamp > 250;
    this.lastTimestamp = timestamp;
    if (gap) this.samples = [];
    const pinchLimit = this.opened ? Math.min(.42,this.opened.measurements.p10*.50) : 0;
    const correctPose = this.stage === 'pinch' ? observed.ratio <= pinchLimit : observed.ratio >= .45;
    if (!correctPose) {
      this.samples = [];
      return this._state();
    }
    this._append(observed,timestamp);
    const elapsed = timestamp-this.samples[0].timestamp;
    const duration = this.mode === 'center' ? 900 : 700;
    const minSamples = this.mode === 'center' ? 12 : 10;
    const progress = Math.min(elapsed/duration,this.samples.length/minSamples)*100;
    if (elapsed < duration || this.samples.length < minSamples) return this._state(progress);
    if (this.stage === 'open') {
      this.opened = {measurements:summary(this.samples.map(sample => sample.ratio)),center:centerOf(this.samples),
        count:this.samples.length,duration_ms:elapsed};
      this.stage = 'pinch';
      this.samples = [];
      return this._state();
    }
    try {
      const profile = this._profile();
      this.ready = {phase:'ready',progress:100,prompt:this.mode === 'center' ? '准备完成，可以用手势操作了。' : '捏合已调整完成，可以继续操作了。',profile};
      this.result = this.ready;
      return this.ready;
    } catch (error) {
      // Preserve a useful open baseline when only the pinch needs another attempt.
      this.samples = [];
      return this._state(0,String(error.message));
    }
  }
}
