import { ACTIONABLE } from './targets.js';

// Focus movement and scrolling are shared affordances; neither submits a game command.
export function createFocus(targets, {screen = () => ''} = {}) {
  const {scope, items, enabled} = targets;
  const doc = () => document;
  function focus(element) {
    if (!element || !enabled(element)) return;
    element.focus({preventScroll: true});
    element.scrollIntoView?.({block: 'nearest', inline: 'nearest'});
  }
  const groupOf = element => element?.closest('[data-input-group]') || element;

  function navigate(direction, acrossGroups = false) {
    const root = scope(), all = items(root);
    if (!all.length) return;
    const active = doc().activeElement, currentGroup = groupOf(active);
    if (!all.includes(active)) {
      const mainGroup = screen() === 'combat' ? 'hand' : screen() === 'menu' ? 'menu' : 'choices';
      const primary = all.filter(element => element.closest(`[data-input-group="${mainGroup}"]`));
      if (primary.length) {
        focus(direction > 0 ? primary[0] : primary.at(-1));
        return;
      }
    }
    if (acrossGroups) {
      const groups = [...new Set(all.map(groupOf))];
      const position = groups.indexOf(currentGroup);
      const next = groups[position < 0 ? (direction > 0 ? 0 : groups.length - 1) :
        (position + direction + groups.length) % groups.length];
      focus(all.find(element => groupOf(element) === next));
      return;
    }
    const group = currentGroup && root.contains(currentGroup) ? currentGroup : root;
    let candidates = group.matches?.(ACTIONABLE) ? all : items(group);
    if (!candidates.length) candidates = all;
    const position = candidates.indexOf(active);
    focus(candidates[position < 0 ? (direction > 0 ? 0 : candidates.length - 1) :
      (position + direction + candidates.length) % candidates.length]);
  }

  function findBy(attribute, value) {
    return items().find(element => element.getAttribute(attribute) === String(value));
  }

  function scrollable(element, fallback = true) {
    const root = scope();
    const scrolls = node => {
      const style = window.getComputedStyle(node);
      return (node.scrollHeight > node.clientHeight + 2 && /(auto|scroll)/.test(style.overflowY)) ||
        (node.scrollWidth > node.clientWidth + 2 && /(auto|scroll)/.test(style.overflowX));
    };
    for (let node = element; node && root.contains(node); node = node.parentElement) {
      if (scrolls(node)) return node;
      if (node === root) break;
    }
    if (fallback) return [root, ...root.querySelectorAll('*')].find(scrolls);
    return null;
  }

  function scrollPage(direction, origin = doc().activeElement) {
    const container = scrollable(origin);
    if (container) {
      if (container.scrollWidth > container.clientWidth + 2 && container.scrollHeight <= container.clientHeight + 2)
        container.scrollLeft += direction * Math.max(100, container.clientWidth * .75);
      else container.scrollTop += direction * Math.max(100, container.clientHeight * .75);
    } else navigate(direction);
  }
  return {focus, navigate, findBy, scrollable, scrollPage};
}
