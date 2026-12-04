// Browser hand pointer. Image landmarks are already mirrored 21 arrays of [x, y, z].
// World coordinates can improve pinch depth; stabilization is opt-in for legacy callers.
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const distance3d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const clamp = (value, low = 0, high = 1) => Math.max(low, Math.min(high, value));
let streamSequence = 0;

export function measureHand(hand, { worldHand = null } = {}) {
  if (!Array.isArray(hand) || hand.length !== 21 || hand.some(point =>
    !Array.isArray(point) || point.length < 3 || point.slice(0, 3).some(value =>
      typeof value !== 'number' || !Number.isFinite(value)))) return null;
  const scale = Math.max(distance(hand[5], hand[17]), distance(hand[0], hand[9]));
  if (!Number.isFinite(scale) || scale < .015) return null;
  const center = [0, 1].map(axis => [0, 5, 9, 13, 17].reduce((sum, index) => sum + hand[index][axis], 0) / 5);
  if (!center.every(Number.isFinite)) return null;
  const open_fingers = [[12, 10], [16, 14], [20, 18]].filter(([tip, pip]) =>
    distance(hand[tip], hand[0]) > 1.10 * distance(hand[pip], hand[0])).length;
  let ratio = distance(hand[4], hand[8]) / scale, ratio_source = 'image';
  if (Array.isArray(worldHand) && worldHand.length === 21) {
    const points = worldHand.map(point => Array.isArray(point) ? point : [point?.x, point?.y, point?.z]);
    if (points.every(point => point.length >= 3 && point.slice(0,3).every(value => typeof value === 'number' && Number.isFinite(value)))) {
      const worldScale = Math.max(distance3d(points[5], points[17]), distance3d(points[0], points[9]));
      const worldRatio = distance3d(points[4], points[8]) / worldScale;
      if (Number.isFinite(worldScale) && worldScale > 1e-5 && Number.isFinite(worldRatio)) { ratio = worldRatio; ratio_source = 'world'; }
    }
  }
  return Number.isFinite(ratio) ? { ratio, ratio_source, center, scale, open_fingers } : null;
}

export class HandPointer {
  constructor({ close_ratio = .25, release_ratio = .42, debounce_ms = 80,
    active_rect = [.15, .15, .85, .85], smoothing_ms = 45,
    stabilize = false, tolerate_unknown = false } = {}) {
    if (![close_ratio, release_ratio].every(Number.isFinite) || !(0 < close_ratio && close_ratio < release_ratio))
      throw new RangeError('close ratio must be positive and less than release ratio');
    if (!Array.isArray(active_rect) || active_rect.length !== 4 || !active_rect.every(Number.isFinite))
      throw new RangeError('active rectangle must contain four finite image coordinates');
    const [left, top, right, bottom] = active_rect;
    if (!(0 <= left && left < right && right <= 1 && 0 <= top && top < bottom && bottom <= 1))
      throw new RangeError('active rectangle must be inside the image');
    if (![debounce_ms, smoothing_ms].every(value => Number.isFinite(value) && value >= 0))
      throw new RangeError('timings must be finite and non-negative');
    if (typeof stabilize !== 'boolean' || typeof tolerate_unknown !== 'boolean')
      throw new TypeError('stabilize and tolerate_unknown must be booleans');
    Object.assign(this, { close_ratio, release_ratio, debounce_ms, smoothing_ms, stabilize, tolerate_unknown });
    this.active_rect = [...active_rect];
    this.stream_id = globalThis.crypto?.randomUUID?.() || `browser-hand-${Date.now()}-${++streamSequence}`;
    this.sequence = 0;
    this.position = [.5, .5];
    this.last_wrist = this.last_time = this.last_seen = this.primary_id = this.observation = null;
    this.last_known_identity_time = this.last_trusted_scale = this.ratio_source = null;
    this.last_reason = 'waiting';
    this.reset();
  }

  reset() {
    this.armed = this.closed = false;
    this.candidate = this.candidate_since = null;
    this.filtered_position = this.last_target = null;
    this.clearPress();
  }

  clearPress() {
    this.press_anchor = this.release_anchor = this.drag_candidate_since = null;
    this.dragging = false;
  }

  smooth(target, dt) {
    const previous = this.filtered_position || this.position;
    let duration = this.smoothing_ms;
    if (this.stabilize && duration) {
      const seconds = Math.max(1, dt) / 1000;
      const speed = Math.max(distance(target, this.last_target || target), distance(target, previous)) / seconds;
      duration = clamp(duration + 70 - speed * 70, 18, 130);
    }
    const alpha = !duration ? 1 : 1 - Math.exp(-Math.max(1, dt) / duration);
    const next = this.stabilize && distance(target, previous) <= .0025 ? previous.slice() :
      previous.map((old, axis) => old + (target[axis] - old) * alpha);
    this.filtered_position = next;
    this.last_target = target;
    return next.slice();
  }

  packet(now, phase, tracking, pinched) {
    return { type: 'pointer', stream_id: this.stream_id, seq: ++this.sequence,
      timestamp_ms: Number(now), x: this.position[0], y: this.position[1],
      phase, tracking: Boolean(tracking), pinched: Boolean(pinched) };
  }

  step(hands, timestampMs = null, handIds = null, worldHands = null) {
    const now = timestampMs == null ? globalThis.performance.now() : Number(timestampMs);
    if (!Number.isFinite(now) || (this.last_time !== null && now < this.last_time))
      throw new RangeError('timestamps must be finite and monotonic');
    const gap = this.last_time !== null && now - this.last_time > 250;
    const dt = this.last_time === null ? 50 : now - this.last_time;
    this.last_time = now;
    this.observation = null;
    if (gap) {
      this.reset();
      this.last_reason = 'gap';
      return this.packet(now, 'cancel', false, false);
    }
    if (!Array.isArray(hands)) throw new TypeError('hands must be an array');
    const ids = handIds == null ? hands.map(() => null) : Array.from(handIds, id => id ?? null);
    if (ids.length !== hands.length) throw new RangeError('hand identity count must match landmarks');
    if (worldHands != null && (!Array.isArray(worldHands) || worldHands.length !== hands.length))
      throw new RangeError('world hand count must match image landmarks');
    const valid = hands.map((hand, index) => ({ hand, identity: ids[index], measured: measureHand(hand, {worldHand:worldHands?.[index]}) }))
      .filter(item => item.measured !== null);
    let selected = null;
    if (valid.length) {
      if (this.last_wrist !== null && this.last_seen !== null && now - this.last_seen < 350) {
        const candidates = valid.filter(item => this.primary_id === null || handIds == null || item.identity === this.primary_id);
        if (candidates.length) {
          const closest = candidates.reduce((best, item) => distance(item.hand[0], this.last_wrist) < distance(best.hand[0], this.last_wrist) ? item : best);
          if (distance(closest.hand[0], this.last_wrist) <= .28) selected = closest;
        }
        // Low handedness confidence is not itself a different hand. Bridge only a short,
        // unambiguous observation near the last trusted body; never accept an opposite label.
        if (selected === null && this.tolerate_unknown && this.primary_id !== null && valid.length === 1 &&
            valid[0].identity === null && this.last_known_identity_time !== null && now-this.last_known_identity_time <= 200 &&
            distance(valid[0].hand[0], this.last_wrist) <= .10 && this.last_trusted_scale > 0 &&
            valid[0].measured.scale/this.last_trusted_scale >= .75 && valid[0].measured.scale/this.last_trusted_scale <= 1.33) {
          selected = { ...valid[0], tolerated_unknown:true };
        }
      } else {
        selected = valid.reduce((best, item) => item.measured.scale > best.measured.scale ? item : best);
        this.reset();
      }
    }
    if (selected === null) {
      this.reset();
      this.last_reason = 'missing_or_changed_hand';
      return this.packet(now, 'cancel', false, false);
    }
    const { hand, identity, measured } = selected;
    this.observation = measured;
    if (!selected.tolerated_unknown) {
      this.primary_id = identity;
      this.last_known_identity_time = identity === null ? null : now;
      this.last_trusted_scale = measured.scale;
    }
    this.last_wrist = hand[0].slice(0, 2);
    this.last_seen = now;
    const changedMetric = this.ratio_source !== null && this.ratio_source !== measured.ratio_source;
    this.ratio_source = measured.ratio_source;
    if (changedMetric && (this.armed || this.closed || this.candidate === true)) {
      this.reset();
      this.last_reason = 'metric_changed';
      return this.packet(now, 'cancel', false, false);
    }
    const [left, top, right, bottom] = this.active_rect;
    const target = [clamp((measured.center[0] - left) / (right - left)), clamp((measured.center[1] - top) / (bottom - top))];
    const beforeMotion = this.position.slice();
    this.position = this.smooth(target, dt);
    if (!measured.open_fingers) {
      this.reset();
      this.last_reason = 'closed_fingers';
      return this.packet(now, 'cancel', false, false);
    }
    this.last_reason = 'tracking';
    if (!this.armed) {
      if (measured.ratio >= this.release_ratio) {
        if (this.candidate !== 'ready') {
          this.candidate = 'ready';
          this.candidate_since = now;
        }
        if (now - this.candidate_since >= this.debounce_ms) {
          this.armed = true;
          this.closed = false;
          this.candidate = null;
        }
      } else this.candidate = null;
      return this.packet(now, 'move', true, !this.armed);
    }
    let desired = this.closed;
    if (!this.closed && measured.ratio <= this.close_ratio) desired = true;
    else if (this.closed && measured.ratio >= this.release_ratio) desired = false;
    let phase = 'move';
    if (desired !== this.closed) {
      if (this.candidate !== desired) {
        if (this.stabilize && desired) {
          this.press_anchor = beforeMotion;
          this.release_anchor = null;
          this.drag_candidate_since = null;
          this.dragging = false;
        } else if (this.stabilize && this.closed) {
          // Opening the fingers can move the palm even after a deliberate drag.
          // Keep the last held aim until this release is confirmed or withdrawn.
          this.release_anchor = beforeMotion;
        }
        this.candidate = desired;
        this.candidate_since = now;
      }
      if (now - this.candidate_since >= this.debounce_ms) {
        this.closed = desired;
        this.candidate = null;
        phase = desired ? 'down' : 'up';
      }
    } else {
      this.candidate = null;
      if (this.stabilize && this.closed) this.release_anchor = null;
    }
    if (this.stabilize && this.press_anchor) {
      const pressing = this.closed || this.candidate === true || phase === 'up';
      if (!pressing) this.clearPress();
      else {
        if (!this.dragging && this.closed && desired && phase !== 'down') {
          if (distance(this.filtered_position, this.press_anchor) >= .035) {
            if (this.drag_candidate_since === null) this.drag_candidate_since = now;
            if (now-this.drag_candidate_since >= 60) this.dragging = true;
          } else this.drag_candidate_since = null;
        } else if (!this.dragging) this.drag_candidate_since = null;
        if (this.release_anchor) this.position = this.release_anchor.slice();
        else if (!this.dragging) this.position = this.press_anchor.slice();
      }
    }
    const packet = this.packet(now, phase, true, this.closed);
    if (phase === 'up') this.clearPress();
    return packet;
  }
}

const quantile = (values, fraction) => {
  const position = (values.length - 1) * fraction;
  const lower = Math.floor(position), upper = Math.ceil(position);
  return values[lower] + (values[upper] - values[lower]) * (position - lower);
};

function summarize(samples, label) {
  if (!Array.isArray(samples)) throw new TypeError(`${label}样本必须是一组距离比例`);
  const valid = samples.filter(value => typeof value === 'number' && Number.isFinite(value) && value >= 0).sort((a, b) => a - b);
  if (valid.length < 20) throw new RangeError(`${label}有效样本不足：需要至少 20 帧，目前只有 ${valid.length} 帧，请保持手型重新采集`);
  return { count: valid.length, total_count: samples.length, discarded_count: samples.length - valid.length,
    min: valid[0], p10: quantile(valid, .1), p50: quantile(valid, .5), p90: quantile(valid, .9), max: valid.at(-1) };
}

// Returns the same pointer parameter bag as Python build_profile, for local browser storage.
export function buildCalibration(openRatios, pinchRatios, { top_left = null, bottom_right = null } = {}) {
  const opened = summarize(openRatios, '张开手指');
  const pinched = summarize(pinchRatios, '捏合手指');
  const gap = opened.p10 - pinched.p90;
  const required_gap = Math.max(.08, .15 * opened.p50);
  if (gap < required_gap) throw new RangeError('张开与捏合样本分离不足：请张开拇指和食指，再让两指指尖接触；保持相似距离和手掌方向后重新校准');
  if ((top_left === null) !== (bottom_right === null)) throw new RangeError('活动范围需要同时记录左上和右下两个位置');
  let active_rect = [.15, .15, .85, .85];
  if (top_left !== null) {
    if (![top_left, bottom_right].every(point => Array.isArray(point) && point.length === 2 &&
      point.every(value => typeof value === 'number' && Number.isFinite(value) && 0 <= value && value <= 1)))
      throw new RangeError('活动范围需要有效的图像坐标');
    active_rect = [...top_left, ...bottom_right];
    if (active_rect[2] - active_rect[0] < .15 || active_rect[3] - active_rect[1] < .15)
      throw new RangeError('活动范围太小或顺序不正确，请将手掌向左上和右下移动，宽和高至少覆盖画面的 15%');
  }
  const pointer = { close_ratio: pinched.p90 + .30 * gap, release_ratio: pinched.p90 + .70 * gap,
    debounce_ms: 80, smoothing_ms: 45, active_rect };
  new HandPointer(pointer); // Reject unsafe generated settings before they can be persisted.
  return { pointer, summary: { open: opened, pinch: pinched, gap, required_gap, range_calibrated: top_left !== null } };
}
