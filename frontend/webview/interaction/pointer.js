import { ACTIONABLE, clamp } from './targets.js';

// Continuous pointer safety: capture, sequence/timestamp checks, cancellation and release belong together.
export function createPointer(store, {targets, focus, scrollable, activateElement, getGeneration}) {
  const {scope, enabled} = targets;
  const doc = () => document;
  let pressed = null, hover = null, cursor = null, armed = false, destroyed = false;
  let stream = null, lastSequence = -1, lastTimestamp = -Infinity, clockOffset = Infinity;
  let watchdog = 0, pointerHint = '';

  function setHover(element) {
    if (hover !== element) {
      hover?.classList.remove('hand-hover');
      hover = element;
      hover?.classList.add('hand-hover');
    }
  }

  function at(x, y) {
    const root = scope();
    const raw = doc().elementFromPoint?.(x, y);
    const actionable = raw?.closest(ACTIONABLE);
    return { raw: raw && root.contains(raw) ? raw : null,
      element: actionable && root.contains(actionable) && enabled(actionable) ? actionable : null };
  }

  function showCursor(x, y, tracking) {
    if (!cursor) {
      cursor = doc().createElement('div');
      cursor.className = 'hand-cursor';
      cursor.setAttribute('aria-hidden', 'true');
      cursor.setAttribute('data-input-decoration', '');
      doc().body.appendChild(cursor);
    }
    cursor.style.left = `${x}px`;
    cursor.style.top = `${y}px`;
    cursor.hidden = !tracking;
    cursor.classList.toggle('is-down', !!pressed);
    cursor.classList.toggle('is-dragging', !!pressed?.dragging);
    cursor.textContent = pressed?.dragging ? '拖动' : '';
    cursor.classList.toggle('near-right', x > window.innerWidth * .7);
    cursor.classList.toggle('near-bottom', y > window.innerHeight * .7);
    if (tracking && pointerHint && !pressed?.dragging) {
      const hint = doc().createElement('span');
      hint.className = 'hand-tooltip';
      hint.textContent = pointerHint;
      cursor.appendChild(hint);
    }
  }

  function setRange(element, x) {
    const rect = element.getBoundingClientRect();
    if (rect.width <= 0) return;
    const min = Number(element.min || 0), max = Number(element.max || 100);
    const step = element.step === 'any' ? 0 : Number(element.step || 1);
    let value = min + clamp((x - rect.left) / rect.width, 0, 1) * (max - min);
    if (step) value = min + Math.round((value - min) / step) * step;
    element.value = String(clamp(value, min, max));
    element.dispatchEvent(new window.Event('input', { bubbles: true }));
  }

  function cancelPointer(reason = '') {
    if (pressed?.range && pressed.element?.isConnected) {
      pressed.element.value = pressed.originalValue;
      pressed.element.dispatchEvent(new window.Event('input', { bubbles: true }));
    }
    if (pressed?.dragging) store.cancelSelection();
    pressed = null;
    armed = false;
    setHover(null);
    store.state.pointerPinched = false;
    if (reason) store.state.pointerReason = reason;
    cursor?.classList.remove('is-down', 'is-dragging');
  }

  function pointerFrame(frame) {
    if (destroyed || !frame || !['move', 'down', 'up', 'cancel'].includes(frame.phase) ||
        !Number.isSafeInteger(frame.seq) || !Number.isFinite(frame.timestamp_ms) ||
        typeof frame.stream_id !== 'string' || !Number.isFinite(frame.x) || !Number.isFinite(frame.y) ||
        typeof frame.tracking !== 'boolean' || typeof frame.pinched !== 'boolean') return false;
    if (doc().visibilityState === 'hidden') {
      cancelPointer('页面未显示');
      store.state.pointerTracking = false;
      return false;
    }
    if (stream !== frame.stream_id) {
      cancelPointer('新指针连接，请先松开手指');
      stream = frame.stream_id;
      lastSequence = -1;
      lastTimestamp = -Infinity;
      clockOffset = Infinity;
    }
    if (frame.seq <= lastSequence || frame.timestamp_ms < lastTimestamp) return false;
    lastSequence = frame.seq;
    lastTimestamp = frame.timestamp_ms;
    const now = window.performance.now();
    clockOffset = Math.min(clockOffset, now - frame.timestamp_ms);
    if (now - (frame.timestamp_ms + clockOffset) > 250) {
      cancelPointer('忽略延迟的指针动作');
      return false;
    }
    window.clearTimeout(watchdog);
    watchdog = window.setTimeout(() => {
      cancelPointer('摄像头指针已中断');
      store.state.pointerTracking = false;
      if (cursor) cursor.hidden = true;
    }, 350);
    store.state.pointerConnected = true;
    store.state.pointerTracking = frame.tracking;
    const x = clamp(frame.x, 0, 1) * Math.max(1, window.innerWidth - 1);
    const y = clamp(frame.y, 0, 1) * Math.max(1, window.innerHeight - 1);
    if (!frame.tracking || frame.phase === 'cancel') {
      cancelPointer('手部未就绪，请自然展开手指后再操作');
      showCursor(x, y, false);
      return true;
    }
    store.state.pointerReason = frame.pinched ? '捏合中' : '移动手掌定位，捏合后松开点击';
    store.state.pointerPinched = frame.pinched;
    const hit = at(x, y);
    pointerHint = (hit.raw?.closest('[title]')?.getAttribute('title') || hit.element?.getAttribute('aria-label') || '').slice(0, 180);
    setHover(hit.element);
    if (frame.phase === 'move' && !frame.pinched && !pressed) armed = true;
    if (frame.phase === 'down') {
      if (!armed || !frame.pinched || store.state.busy) return false;
      armed = false;
      const scroll = !hit.element && hit.raw ? scrollable(hit.raw, false) : null;
      pressed = { element: hit.element, raw: hit.raw, x, y, generation:getGeneration(), dragging: false,
        range: hit.element?.matches('input[type="range"]'), originalValue: hit.element?.value,
        scroll, originalScroll: scroll?.scrollTop || 0, originalScrollLeft: scroll?.scrollLeft || 0 };
      focus(hit.element);
    } else if (frame.phase === 'move' && pressed && frame.pinched) {
      if (pressed.generation !== getGeneration()) { cancelPointer(); return false; }
      if (pressed.element && (!enabled(pressed.element) || !scope().contains(pressed.element))) {
        cancelPointer();
        return false;
      }
      const dragDistance = Math.max(24, Math.min(window.innerWidth, window.innerHeight)*.025);
      if (Math.hypot(x - pressed.x, y - pressed.y) > dragDistance) {
        if (pressed.element?.dataset.cardUid !== undefined && !pressed.dragging) {
          if (!store.selectCard(pressed.element.dataset.cardUid)) { cancelPointer(); return false; }
        }
        // Ordinary buttons are captured clicks; small hand motion must not turn them into drags.
        pressed.dragging = !!(pressed.element?.dataset.cardUid !== undefined || pressed.range || pressed.scroll);
      }
      if (pressed.range) setRange(pressed.element, x);
      if (pressed.scroll && pressed.dragging) {
        pressed.scroll.scrollTop = pressed.originalScroll - (y - pressed.y);
        pressed.scroll.scrollLeft = pressed.originalScrollLeft - (x - pressed.x);
      }
    } else if (frame.phase === 'up') {
      const release = pressed;
      pressed = null;
      armed = !frame.pinched;
      if (frame.pinched || !release || release.generation !== getGeneration() || store.state.busy) return false;
      if (release.element && (!enabled(release.element) || !scope().contains(release.element))) {
        if (release.dragging && release.element.dataset.cardUid !== undefined) store.cancelSelection();
        return false;
      }
      if (release.range && enabled(release.element) && scope().contains(release.element)) {
        setRange(release.element, x);
      } else if (release.dragging && release.element?.dataset.cardUid !== undefined) {
        const card = store.hand.value.find((item) => item.uid === release.element.dataset.cardUid);
        const enemyId = hit.element?.dataset.enemyId;
        if (card?.targeted && enemyId) store.commitSelection(enemyId);
        else if (card && !card.targeted && hit.raw?.closest('.field') && scope().getAttribute('role') !== 'dialog') store.commitSelection();
        else store.cancelSelection();
      } else if (!release.dragging && release.element && release.element === hit.element) {
        activateElement(release.element);
      }
    }
    showCursor(x, y, true);
    return true;
  }

  return {pointerFrame, cancelPointer,
    hasPress: () => !!pressed,
    suspend() { cancelPointer(); if (cursor) cursor.hidden=true; },
    destroy() {
      destroyed=true;
      cancelPointer();
      window.clearTimeout(watchdog);
      cursor?.remove();
    }};
}
