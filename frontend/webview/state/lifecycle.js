// A store owns its timers and request generation; leaving it invalidates both.
export function createLifecycle(clock = globalThis) {
  let active = true, generation = 0;
  const timers = new Map();
  const isActive = () => active;
  const capture = () => generation;
  const isCurrent = token => active && token === generation;
  function clear(name) {
    if (!timers.has(name)) return;
    clock.clearTimeout(timers.get(name));
    timers.delete(name);
  }
  function clearTimers() {
    for (const name of timers.keys()) clear(name);
  }
  function after(name, milliseconds, callback) {
    if (!active) return;
    clear(name);
    const token = capture();
    const timer = clock.setTimeout(() => {
      if (timers.get(name) !== timer) return;
      timers.delete(name);
      if (isCurrent(token)) callback();
    }, milliseconds);
    timers.set(name, timer);
  }
  function invalidate() {
    generation += 1;
    clearTimers();
  }
  function destroy() {
    active = false;
    invalidate();
  }
  return { isActive, capture, isCurrent, after, clear, clearTimers, invalidate, destroy,
    now: () => typeof clock.now === 'function' ? clock.now() : Date.now() };
}
