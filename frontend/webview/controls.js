// Composition root for input modalities. Only the store submits game commands.
import { input } from './input.js';
import { createTargets } from './interaction/targets.js';
import { createFocus } from './interaction/focus.js';
import { createRemote } from './interaction/remote.js';
import { createPointer } from './interaction/pointer.js';

export function createControls(store) {
  let generation = 0, restoreFocus = null, destroyed = false;
  const doc = () => document;
  const targets = createTargets();
  const {scope, enabled, items} = targets;
  const {focus, navigate, findBy, scrollable, scrollPage} = createFocus(targets, {screen: () => store.screen.value});
  const pointer = createPointer(store, {targets, focus, scrollable, activateElement, getGeneration: () => generation});
  const {pointerFrame, cancelPointer} = pointer;
  const remote = createRemote(store, {targets, focus, scrollPage, activateElement, suspendPointer: pointer.suspend});
  const {remoteNavigate, remoteDigit, remoteConfirm, remoteReset, remoteRefresh, remoteInfo} = remote;

  function cancel() {
    cancelPointer();
    if (store.state.helpOpen) store.closeHelp();
    else if (store.state.confirmEndTurn) store.state.confirmEndTurn = false;
    else if (store.state.deckOpen) store.closeDeck();
    else if (store.state.selection) store.cancelSelection();
    else if (store.state.pauseOpen) store.closePause();
    else store.openPause();
  }

  function activateElement(element) {
    if (!element || !scope().contains(element) || !enabled(element) || store.state.busy) return false;
    const card = element.dataset.cardUid;
    const potion = element.dataset.potionIndex;
    const enemy = element.dataset.enemyId;
    if (card !== undefined) {
      if (store.state.selection?.kind === 'card' && store.state.selection.id === card) return store.commitSelection();
      return store.selectCard(card);
    }
    if (potion !== undefined) {
      if (store.state.selection?.kind === 'potion' && store.state.selection.index === Number(potion)) return store.commitSelection();
      return store.selectPotion(Number(potion));
    }
    if (enemy !== undefined) {
      store.handleIntent(input.selectTarget(enemy));
      if (store.state.selection?.kind === 'card' || store.state.selection?.kind === 'potion') return store.commitSelection(enemy);
      return true;
    }
    if (element.dataset.scrollDirection) {
      scrollPage(element.dataset.scrollDirection === 'up' ? -1 : 1, element);
      return true;
    }
    element.click();
    return true;
  }

  function handleKey(event) {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey || destroyed) return false;
    const key = event.key.toLowerCase();
    const active = doc().activeElement;
    const target = event.target?.tagName ? event.target : active;
    if (pointer.hasPress()) cancelPointer('已切换键盘操作');
    const editing = /^(input|textarea|select)$/i.test(target?.tagName || '') || target?.isContentEditable;
    if (editing && !['escape', 'tab'].includes(key)) return false;
    const recognized = ['tab', 'arrowleft', 'arrowright', 'arrowup', 'arrowdown', 'enter', ' ',
      'escape', 'pageup', 'pagedown', 'e', 't', 'p', 'b', 'h', 'q', 'y', 'c'].includes(key) || /^[1-9]$/.test(key);
    if (!recognized) return false;
    remoteReset();
    remote.adoptFocus();
    event.preventDefault();
    // Consume repeated discrete keys, including the browser's native button activation.
    if (event.repeat && !['tab', 'arrowleft', 'arrowright', 'arrowup', 'arrowdown', 'pageup', 'pagedown'].includes(key)) return true;
    if (key === 'escape' || key === 'c') { cancel(); return true; }
    if (key === 'tab') { navigate(event.shiftKey ? -1 : 1, true); return true; }
    if (key.startsWith('arrow')) { navigate(['arrowleft', 'arrowup'].includes(key) ? -1 : 1); return true; }
    if (key === 'pageup' || key === 'pagedown') { scrollPage(key === 'pageup' ? -1 : 1); return true; }
    if (key === 'enter' || key === ' ' || key === 'y') {
      if (scope().getAttribute('role') !== 'dialog' && store.state.selection) {
        const selection = store.state.selection;
        const focusedCard = active?.dataset.cardUid;
        const focusedChoice = active?.dataset.choiceIndex;
        const focusedPotion = active?.dataset.potionIndex;
        if (!active || active === doc().body ||
          (selection.kind === 'card' && focusedCard === selection.id) ||
          (selection.kind === 'potion' && Number(focusedPotion) === selection.index) ||
          (selection.kind === 'choice' && Number(focusedChoice) === selection.index)) {
          store.commitSelection();
          return true;
        }
      }
      activateElement(scope().contains(active) ? active : items()[0]);
      return true;
    }
    if (key === 'h') { store.state.helpOpen ? store.closeHelp() : store.openHelp(); return true; }
    if (scope().getAttribute('role') === 'dialog') return true;
    if (store.state.busy) return true;
    if (key === 'q') { store.openPause(); return true; }
    if (key === 'b') { store.openDeck(); return true; }
    if (key === 'e') { store.requestEndTurn(); return true; }
    if (key === 't') { store.cycleTarget(event.shiftKey ? -1 : 1); return true; }
    if (key === 'p') { focus(items().find((element) => element.dataset.potionIndex !== undefined)); return true; }
    if (/^[1-9]$/.test(key)) {
      const position = Number(key) - 1;
      if (store.screen.value === 'combat') {
        const card = store.hand.value[position];
        if (card && store.selectCard(card.uid)) focus(findBy('data-card-uid', card.uid));
      } else {
        const choice = store.choices.value[position];
        if (choice && store.selectChoice(choice.index)) focus(findBy('data-choice-index', choice.index));
        else if (store.screen.value === 'menu') focus(items().filter(element => element.matches('[data-game-mode], .mode-card'))[position]);
      }
    }
    return true;
  }

  const stopWatching = Vue.watch(() => [store.state.sessionId, store.screen.value,
    store.combat.value?.turn, store.session.value.floor, store.state.pauseOpen, store.state.deckOpen,
    store.state.helpOpen, store.state.confirmEndTurn, store.state.busy], (current, previous) => {
    generation += 1;
    targets.invalidate();
    const changedScene=current[0]!==previous[0] || current[1]!==previous[1];
    remoteReset({preserveFocus:!changedScene});
    const previousElement = doc().activeElement;
    if (scope().getAttribute('role') !== 'dialog') restoreFocus = previousElement;
    Vue.nextTick(() => {
      if (destroyed) return;
      const root = scope();
      if (root.getAttribute('role') === 'dialog') {
        focus(root.querySelector('[data-confirm-end-turn]') || items(root)[0]);
      } else if (!root.contains(doc().activeElement) || doc().activeElement === doc().body) {
        focus(enabled(restoreFocus) && root.contains(restoreFocus) ? restoreFocus : items(root)[0]);
      }
    });
  }, { flush: 'sync' });

  function onScrollClick(event) {
    const element = event.target.closest?.('[data-scroll-direction]');
    if (element && scope().contains(element)) {
      event.preventDefault();
      scrollPage(element.dataset.scrollDirection === 'up' ? -1 : 1, element);
    }
  }
  doc().addEventListener('click', onScrollClick);
  function blur() { remoteReset(); cancelPointer('页面失去焦点'); }
  function physicalPointer(event) { if (event.isTrusted) { remoteReset(); remote.adoptFocus(); cancelPointer('已切换鼠标操作'); } }
  window.addEventListener('blur', blur);
  window.addEventListener('pointerdown', physicalPointer);
  return {handleKey, pointerFrame, cancelPointer, activateElement, navigate, scrollPage,
    remoteNavigate, remoteDigit, remoteConfirm, remoteReset, remoteRefresh, remoteInfo,
    destroy() {
      if (destroyed) return;
      destroyed=true;
      stopWatching();
      remote.destroy();
      pointer.destroy();
      targets.destroy();
      doc().removeEventListener('click', onScrollClick);
      window.removeEventListener('blur', blur);
      window.removeEventListener('pointerdown', physicalPointer);
    }};
}
