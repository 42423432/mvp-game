// A single DOM snapshot serves keyboard, remote and pointer input. Commands still go through the store.
export const ACTIONABLE = 'button, input, select, textarea, summary, a[href], [role="button"], [tabindex]:not([tabindex="-1"])';
export const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

const PRESENTATION_CLASSES = new Set(['remote-focus', 'hand-hover', 'is-down', 'is-dragging', 'near-right', 'near-bottom']);
const VISIBILITY_STYLES = ['display', 'visibility', 'content-visibility'];
const ATTRIBUTES = ['class', 'style', 'disabled', 'hidden', 'inert', 'aria-hidden', 'aria-disabled',
  'role', 'tabindex', 'href', 'id', 'type', 'data-input-group', 'data-card-uid', 'data-enemy-id',
  'data-potion-index', 'data-choice-index', 'data-camera-toggle', 'data-game-mode'];

export function createTargets() {
  let dirty = true, revision = 0, snapshot = null, destroyed = false;
  const doc = document, env = window;

  function visible(element, memo = new WeakMap()) {
    if (!element?.isConnected) return false;
    if (memo.has(element)) return memo.get(element);
    let result = !element.hasAttribute('hidden') && !element.hasAttribute('inert') &&
      element.getAttribute('aria-hidden') !== 'true';
    if (result && element.parentElement) result = visible(element.parentElement, memo);
    if (result) {
      const style = env.getComputedStyle(element);
      result = style.display !== 'none' && !['hidden', 'collapse'].includes(style.visibility) &&
        style.contentVisibility !== 'hidden';
    }
    memo.set(element, result);
    return result;
  }

  function enabled(element, memo) {
    return visible(element, memo) && !element.disabled && !element.matches(':disabled') &&
      element.getAttribute('aria-disabled') !== 'true' && !element.closest('.dead');
  }

  function decoration(node) {
    return node?.nodeType === 1 && !!node.closest('[data-input-decoration]');
  }

  function classChanged(record) {
    const meaningful = value => new Set((value || '').split(/\s+/).filter(name => name && !PRESENTATION_CLASSES.has(name)));
    const before = meaningful(record.oldValue), after = meaningful(record.target.getAttribute('class'));
    return before.size !== after.size || [...before].some(name => !after.has(name));
  }

  function styleChanged(record) {
    const before = doc.createElement('i').style;
    before.cssText = record.oldValue || '';
    const after = record.target.style;
    const properties = new Set([...VISIBILITY_STYLES,
      ...Array.from(before).filter(name => name.startsWith('--')),
      ...Array.from(after).filter(name => name.startsWith('--'))]);
    return [...properties].some(name => before.getPropertyValue(name) !== after.getPropertyValue(name) ||
      before.getPropertyPriority(name) !== after.getPropertyPriority(name));
  }

  function changed(records) {
    for (const record of records) {
      if (decoration(record.target)) continue;
      if (record.type === 'childList') {
        const elements = [...record.addedNodes, ...record.removedNodes].filter(node => node.nodeType === 1);
        if (elements.some(node => !decoration(node)) || record.target.nodeName === 'STYLE') dirty = true;
      } else if (record.attributeName === 'class') {
        if (classChanged(record)) dirty = true;
      } else if (record.attributeName === 'style') {
        if (styleChanged(record)) dirty = true;
      } else dirty = true;
    }
  }

  const observer = new env.MutationObserver(changed);
  observer.observe(doc.documentElement, {subtree: true, childList: true, attributes: true,
    attributeOldValue: true, attributeFilter: ATTRIBUTES});
  function invalidate() { dirty = true; }
  function stylesheetLoaded(event) {
    if (event.target?.matches?.('link[rel="stylesheet"]')) invalidate();
  }
  env.addEventListener('resize', invalidate);
  doc.addEventListener('load', stylesheetLoaded, true);

  function read() {
    // Read queued mutations synchronously too: a click can follow disabled=true before the observer microtask.
    changed(observer.takeRecords());
    if (!dirty && snapshot) return snapshot;
    const memo = new WeakMap();
    const dialogs = [...doc.querySelectorAll('[role="dialog"]')].filter(element => visible(element, memo));
    const root = dialogs.at(-1) || doc.getElementById('app') || doc.body;
    snapshot = {root, revision: ++revision,
      items: [...root.querySelectorAll(ACTIONABLE)].filter(element =>
        !element.matches('[data-skip-link], .skip-link') && enabled(element, memo)),
      menu: [...root.querySelectorAll('[data-game-mode], .mode-card')]};
    dirty = false;
    return snapshot;
  }

  return {read, invalidate, visible, enabled,
    scope: () => read().root,
    items(root = read().root) {
      const current = read();
      return root === current.root ? current.items : current.items.filter(element => root.contains(element));
    },
    destroy() {
      if (destroyed) return;
      destroyed = true;
      observer.disconnect();
      env.removeEventListener('resize', invalidate);
      doc.removeEventListener('load', stylesheetLoaded, true);
      snapshot = null;
    }};
}
