import { input } from '../input.js';
import { clamp } from './targets.js';

// Discrete remote navigation remembers targets by game identity, independently of hand tracking.
export function createRemote(store, {targets, focus, scrollPage, activateElement, suspendPointer}) {
  const {scope, enabled} = targets;
  const doc = () => document;
  let remoteElement = null, remoteRoot = null, remoteAnchor = null, destroyed = false;
  let adoptRemoteFocus = false, remotePositions = new Map();
  const remoteScopes = new Map();
  let groupsRevision = -1, cachedGroups = [], groupByElement = new Map();

  function remoteReset({ preserveFocus = false } = {}) {
    remoteElement?.classList.remove('remote-focus');
    remoteElement=null;
    if (!preserveFocus) {
      adoptRemoteFocus=false;
      remoteRoot=null;
      remoteAnchor=null;
      remoteScopes.clear();
      remotePositions=new Map();
    }
    suspendPointer();
  }

  function remoteIdentity(element) {
    for (const name of ['cardUid','enemyId','potionIndex','choiceIndex']) {
      if (element.dataset[name]!==undefined) return `${name}:${element.dataset[name]}`;
    }
    return element.id ? `id:${element.id}` : null;
  }

  function remoteScope(root) {
    if (remoteRoot===root) return;
    remoteElement?.classList.remove('remote-focus');
    remoteElement=null;
    for (const savedRoot of remoteScopes.keys()) {
      if (!savedRoot.isConnected) remoteScopes.delete(savedRoot);
    }
    remoteRoot=root;
    let memory=remoteScopes.get(root);
    if (!memory) {
      memory={anchor:null,positions:new Map()};
      remoteScopes.set(root,memory);
    }
    remoteAnchor=memory.anchor;
    remotePositions=memory.positions;
  }

  function rememberedRemoteItem(group, memory=remotePositions.get(group.name)) {
    if (!memory) return group.items[0];
    // Card UIDs survive reordering and Vue replacing the DOM after a command.
    return group.items.find(element => memory.key && remoteIdentity(element)===memory.key) ||
      group.items.find(element => element===memory.element) ||
      group.items[clamp(memory.index,0,group.items.length-1)];
  }

  function remoteGroups() {
    const snapshot=targets.read();
    if (snapshot.revision===groupsRevision) return cachedGroups;
    groupsRevision=snapshot.revision;
    const {root,items:all}=snapshot;
    if (root.getAttribute('role')==='dialog') {
      cachedGroups=all.length ? [{name:'dialog',label:'当前窗口',items:all}] : [];
      groupByElement=new Map(all.map(element => [element,cachedGroups[0]]));
      return cachedGroups;
    }
    const combat=store.screen.value==='combat';
    const definitions=combat ? [
      ['tools','工具','[data-input-group="tools"]'],
      ['potions','药水','[data-input-group="potions"]'],
      ['enemies','敌人','[data-input-group="enemies"]'],
      ['hand','手牌','[data-input-group="hand"]'],
      ['actions','回合与确认','[data-input-group="actions"], [data-input-group="selection"]'],
    ] : [
      ['tools','工具','[data-input-group="tools"]'],
      [store.screen.value==='menu'?'menu':'choices',store.screen.value==='menu'?'开始游戏':'选项',
        '[data-input-group="menu"], [data-input-group="choices"], .continue-card'],
      ['other','其他操作','.menu-links, .menu-panel, .gameover'],
    ];
    const groups=definitions.map(([name,label,selector]) => ({name,label,
      items:all.filter(element => element.closest(selector))})).filter(group => group.items.length);
    // Keep any screen-specific controls reachable without including the camera panel itself.
    const covered=new Set(groups.flatMap(group => group.items));
    const remaining=all.filter(element => !covered.has(element) && !element.closest('.camera-mode-panel'));
    if (remaining.length) groups.push({name:'other-controls',label:'其他操作',items:remaining});
    cachedGroups=groups;
    groupByElement=new Map();
    for (const group of groups) for (const element of group.items) {
      if (!groupByElement.has(element)) groupByElement.set(element,group);
    }
    return groups;
  }

  function rememberRemoteFocus(element, group) {
    const index=group.items.indexOf(element);
    const key=remoteIdentity(element);
    if (remoteAnchor?.element===element && remoteAnchor.group===group.name && remoteAnchor.index===index && remoteAnchor.key===key) return;
    remoteAnchor={group:group.name,key,element,index};
    remotePositions.set(group.name,remoteAnchor);
    remoteScopes.get(remoteRoot).anchor=remoteAnchor;
  }

  function remoteFocus(element, group, select=true) {
    if (!element || !enabled(element)) return false;
    remoteScope(scope());
    remoteElement?.classList.remove('remote-focus');
    remoteElement=element;
    element.classList.add('remote-focus');
    rememberRemoteFocus(element,group);
    focus(element);
    if (select && scope().getAttribute('role')!=='dialog') {
      if (element.dataset.cardUid!==undefined) {
        if (!store.selectCard(element.dataset.cardUid)) store.cancelSelection();
      } else if (element.dataset.potionIndex!==undefined) {
        if (!store.selectPotion(Number(element.dataset.potionIndex))) store.cancelSelection();
      } else if (element.dataset.choiceIndex!==undefined) {
        if (!store.selectChoice(Number(element.dataset.choiceIndex))) store.cancelSelection();
      } else if (element.dataset.enemyId!==undefined) store.handleIntent(input.selectTarget(element.dataset.enemyId));
    }
    return true;
  }

  function remoteCurrent() {
    if (destroyed || doc().visibilityState==='hidden' || store.state.busy) return null;
    remoteScope(scope());
    const groups=remoteGroups();
    if (!groups.length) return null;
    let group=groupByElement.get(remoteElement);
    if (group) {
      if (!remoteElement.classList.contains('remote-focus')) remoteElement.classList.add('remote-focus');
      rememberRemoteFocus(remoteElement,group);
    }
    if (!group && adoptRemoteFocus) {
      const active=doc().activeElement;
      group=groupByElement.get(active);
      // Enabling or changing camera mode must not focus its own stop button.
      if (active?.closest('.camera-mode-panel') || active?.hasAttribute('data-camera-toggle')) group=null;
      if (group) remoteFocus(active,group,false);
      adoptRemoteFocus=false;
    }
    if (!group) {
      const preferred=store.screen.value==='combat'?'hand':store.screen.value==='menu'?'menu':'choices';
      group=groups.find(group => group.name===remoteAnchor?.group) ||
        groups.find(group => group.name===preferred) || groups[0];
      // Observation and recovery never select a card or change an enemy target.
      remoteFocus(rememberedRemoteItem(group),group,false);
    }
    return {groups,group,element:remoteElement};
  }

  function describeRemote(element, group) {
    if (!element || !group) return {label:'',group:'',index:0,count:0};
    return {label:(element.getAttribute('aria-label') || element.getAttribute('title') || element.textContent).replace(/\s+/g,' ').trim().slice(0,120),
      group:group.label,index:group.items.indexOf(element)+1,count:group.items.length};
  }

  function remoteInfo() {
    if (destroyed || doc().visibilityState==='hidden' || store.state.busy ||
        !remoteElement) return describeRemote();
    remoteGroups();
    const element=remoteElement;
    const group=groupByElement.get(element);
    return describeRemote(element,group);
  }

  function remoteRefresh() {
    const current=remoteCurrent();
    return describeRemote(current?.element,current?.group);
  }

  function remoteNavigate(direction) {
    if (!['left','right','up','down'].includes(direction)) return false;
    const current=remoteCurrent();
    if (!current) return false;
    const {groups,element}=current;
    let {group}=current;
    const step=['left','up'].includes(direction)?-1:1;
    if (['left','right'].includes(direction) && element.matches('input[type="range"]')) {
      const min=Number(element.min||0), max=Number(element.max||100);
      const increment=element.step==='any' ? (max-min)/20 : Number(element.step||1);
      element.value=String(clamp(Number(element.value)+step*increment,min,max));
      element.dispatchEvent(new window.Event('input',{bubbles:true}));
      return true;
    }
    if (['up','down'].includes(direction) && groups.length>1) {
      const nextGroup=groups[(groups.indexOf(group)+step+groups.length)%groups.length];
      // Entering target selection is an explicit action, including after passive focus recovery.
      if (nextGroup.name==='enemies') {
        if (element.dataset.cardUid!==undefined) {
          if (!store.selectCard(element.dataset.cardUid)) store.cancelSelection();
        } else if (element.dataset.potionIndex!==undefined) {
          if (!store.selectPotion(Number(element.dataset.potionIndex))) store.cancelSelection();
        }
      }
      group=nextGroup;
      return remoteFocus(rememberedRemoteItem(group),group);
    }
    if (group.items.length===1 && scope().getAttribute('role')==='dialog') {
      scrollPage(step,element);
      return true;
    }
    return remoteFocus(group.items[(group.items.indexOf(element)+step+group.items.length)%group.items.length],group);
  }

  function remoteDigit(number) {
    if (!Number.isInteger(number) || number<1 || number>5 || destroyed || store.state.busy ||
        doc().visibilityState==='hidden' || scope().getAttribute('role')==='dialog') return false;
    const groups=remoteGroups();
    const name=store.screen.value==='combat'?'hand':store.screen.value==='menu'?'menu':'choices';
    const group=groups.find(group => group.name===name);
    if (!group) return false;
    // Use the original ordinal even if an earlier card cannot currently be played.
    const ordinal=number-1;
    const card=store.hand?.value?.[ordinal];
    const choice=store.choices?.value?.[ordinal];
    const element=name==='hand' && card ? group.items.find(el => el.dataset.cardUid===card.uid) :
      name==='choices' && choice ? group.items.find(el => Number(el.dataset.choiceIndex)===choice.index) :
      name==='menu' ? targets.read().menu[ordinal] : group.items[ordinal];
    return remoteFocus(element,group);
  }

  function remoteConfirm() {
    const current=remoteCurrent();
    if (!current) return false;
    const {element,group}=current;
    if (scope().getAttribute('role')!=='dialog') {
      if (element.dataset.cardUid!==undefined || element.dataset.potionIndex!==undefined || element.dataset.choiceIndex!==undefined) {
        remoteFocus(element,group);
        const selected=store.state.selection;
        if (!selected) return false;
        return store.commitSelection();
      }
    }
    return activateElement(element);
  }

  return {remoteNavigate, remoteDigit, remoteConfirm, remoteReset, remoteRefresh, remoteInfo,
    adoptFocus() { adoptRemoteFocus=true; },
    destroy() { destroyed=true; remoteReset(); }};
}
