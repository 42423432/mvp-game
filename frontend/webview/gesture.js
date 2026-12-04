// Legacy discrete labels are optional shortcuts into the same keyboard actions.
export function startGestureBridge(store, controls) {
  if (typeof window.EventSource !== 'function') return null;
  const source = new window.EventSource('/gesture/stream');
  source.onopen = () => { store.state.gestureConnected = true; };
  source.onerror = () => { store.state.gestureConnected = false; };
  function handle(data) {
    if (store.state.browserGestureActive) return;
    if (document.visibilityState === 'hidden') return;
    if (!data || !Number.isFinite(Number(data.confidence)) || Number(data.confidence) < .65) return;
    const gesture = data.gesture;
    store.state.gestureLast = gesture;
    let key = /^fingers_[1-5]$/.test(gesture) ? gesture.slice(-1) : null;
    if (gesture === 'thumb_up' || gesture === 'pinch') key = 'Enter';
    if (gesture === 'thumb_down') key = 'Escape';
    if (gesture === 'fist') key = 'q';
    if (gesture === 'open_palm') key = 'p';
    if (gesture === 'swipe_left' || gesture === 'swipe_right') {
      key = store.screen.value === 'combat' ? 't' : (gesture === 'swipe_left' ? 'ArrowLeft' : 'ArrowRight');
    }
    if (gesture === 'wave_off' || gesture === 'palm_push') {
      if (store.screen.value !== 'combat') return;
      key = 'e';
    }
    if (!key) return;
    controls.handleKey({ key, shiftKey: gesture === 'swipe_left' && key === 't',
      preventDefault() {}, defaultPrevented: false });
  }
  source.onmessage = (event) => { try { handle(JSON.parse(event.data)); } catch (_) {} };
  return { handle, close: () => source.close() };
}
