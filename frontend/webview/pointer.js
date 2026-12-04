// Continuous pointer packets bypass the discrete gesture classifier and its frame window.
export function startPointerBridge(store, controls) {
  if (typeof window.EventSource !== 'function') return null;
  const source = new window.EventSource('/pointer/stream');
  source.onopen = () => { store.state.pointerConnected = true; };
  source.onerror = () => {
    if (store.state.browserGestureActive) return;
    store.state.pointerConnected = false;
    store.state.pointerTracking = false;
    controls.cancelPointer('指针连接中断');
  };
  source.onmessage = (event) => {
    if (store.state.browserGestureActive) return;
    try { controls.pointerFrame(JSON.parse(event.data)); } catch (_) { controls.cancelPointer('忽略无效指针数据'); }
  };
  return { close: () => { source.close(); controls.cancelPointer(); } };
}
