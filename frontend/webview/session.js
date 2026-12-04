// Where this browser remembers which run it was playing.
//
// The server already persists the run on every command, so resuming is one GET: the pointer is
// the only thing the page has to keep. Losing it (private mode, cleared storage) is not an error.

const KEY = "carddepths.run";

const MODE_LABELS = { classic: "经典", daily: "日挑战", endless: "无尽" };

export function rememberRun(pointer) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(pointer));
  } catch (err) {
    // no storage: the run still works, it just cannot be resumed after a refresh
  }
}

export function loadRunPointer() {
  try {
    const pointer = JSON.parse(window.localStorage.getItem(KEY) || "null");
    if (!pointer || typeof pointer.sessionId !== "string" || !pointer.sessionId) return null;
    return pointer;
  } catch (err) {
    return null;
  }
}

export function forgetRun() {
  try {
    window.localStorage.removeItem(KEY);
  } catch (err) {
    // nothing to do
  }
}

export function describeRun(pointer) {
  if (!pointer) return "";
  const mode = MODE_LABELS[pointer.mode] || pointer.mode || "";
  const floor = pointer.floor ? `第 ${pointer.floor} 层` : "";
  return [mode, floor].filter(Boolean).join(" · ");
}

export function watchOtherTabs(onChange, environment=window) {
  const handle=(event) => {
    if (event.key === KEY) onChange();
  };
  environment.addEventListener("storage", handle);
  return ()=>environment.removeEventListener('storage',handle);
}
