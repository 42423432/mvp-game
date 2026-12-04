/*

The sandbox cannot launch a headless browser (named-pipe access is denied), so this test mounts
the real Vue app in jsdom, talks to the real Python backend through the same-origin proxy, and
asserts what a browser would show: menu -> pick a mode -> advance the map -> combat -> play a card.

Usage:

    node tests/web/web_flow_test.mjs                       # owns a temporary memory server
    node tests/web/web_flow_test.mjs http://127.0.0.1:8095  # uses an existing server
*/
import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { fileURLToPath, pathToFileURL } from "node:url";
import { JSDOM } from "jsdom";
import { startTestServer } from './helpers/web_test_server.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WEB = path.resolve(HERE, "../..", "frontend", "webview");
const testServer = await startTestServer({base:process.argv[2]||process.env.WEB_BASE});
const BASE = testServer.base;
const nodeFetch = globalThis.fetch;
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const dom = new JSDOM('<!doctype html><html><body><div id="app"></div></body></html>', {
  url: BASE + "/",
  runScripts: "dangerously",
  pretendToBeVisual: true,
});
dom.window.eval(fs.readFileSync(path.join(WEB, "vendor", "vue.global.prod.js"), "utf8"));

globalThis.window = dom.window;
globalThis.document = dom.window.document;
globalThis.Vue = dom.window.Vue;
globalThis.fetch = (input, init) => nodeFetch(new URL(input, BASE).toString(), init);
// Keep the route and starting encounter reproducible across migrations.
Math.random = () => .000021;

const problems = [];
const errors = [];
dom.window.addEventListener("error", (event) => errors.push(String(event.error || event.message)));
const originalError = console.error;
console.error = (...args) => errors.push(args.map(String).join(" "));

const { store, controls, cameraGesture } = await import(pathToFileURL(path.join(WEB, "app.js")).href);
await wait(1500);

const q = (sel) => document.querySelectorAll(sel);
const text = (sel) => ((document.querySelector(sel) || {}).textContent || "").trim();

// ---------- title screen ----------
const menu = { modes: q(".mode-scroll").length, logo: text(".brand-chars").replace(/\s/g, "") };
if (menu.modes < 1) problems.push("menu offers no mode cards");
if (!/卡牌深渊/.test(menu.logo)) problems.push(`menu logo missing (got "${menu.logo}")`);

// ---------- meta level (browser profile) ------------------------------------------------
const profileModule = await import(pathToFileURL(path.join(WEB, "profile.js")).href);
const baseLevel = profileModule.levelInfo(0);
const sampleAward = profileModule.awardRun(profileModule.DEFAULT_PROFILE, {
  sessionId: "flow-profile",
  floor: 5,
  victory: true,
});
const sampleLevel = profileModule.levelInfo(sampleAward.profile.xp);
if (baseLevel.level !== 1 || baseLevel.need !== 100) problems.push("profile level math is wrong");
if (sampleAward.gained !== 100 || sampleLevel.level !== 2) problems.push("profile award math is wrong");
if (!document.querySelector(".profile-level")) problems.push("the title screen shows no meta level");
const sampleBonus = profileModule.bonusForLevel(10);
if (sampleBonus.hp !== 4 || sampleBonus.gold !== 18) problems.push("profile bonus math is wrong");
if (!document.querySelector(".profile-bonus")) problems.push("the title screen shows no meta bonus line");

const modeCard = document.querySelector(".mode-scroll:not(.disabled)");
if (!modeCard) problems.push("no enabled mode card to click");
else modeCard.click();
await wait(1800);

// ---------- the map screen shows the route lane -----------------------------------------
const routeNodes = q(".route-node").length;
const routeCurrent = q(".route-node.current").length;
if (!routeNodes) problems.push("the map screen shows no route lane");
if (routeCurrent !== 1) problems.push(`route lane highlights ${routeCurrent} nodes instead of 1`);

// ---------- advance the map until a fight starts ----------
// Map nodes are random per seed, so follow whichever battle node is on offer rather than
// assuming the first option is a fight.
let steps = 0;
while (steps < 10) {
  if (document.querySelector(".hand-card") && text(".hud-title") === "战斗") break;
  const battle = document.querySelector('.option[data-kind="battle"]');
  const anyOption = document.querySelector(".option:not(:disabled)");
  const target = battle || anyOption;
  if (!target) break;
  target.click();
  await wait(1500);
  steps += 1;
}

// Regression: no option may carry a bare component class ("card"/"relic"/"story" are kinds).
const leaked = [];
for (const el of q(".option")) {
  for (const name of ["card", "relic", "story"]) {
    if (el.classList.contains(name)) leaked.push(`${name}: ${el.className}`);
  }
}
if (leaked.length) problems.push(`option kind leaked a component class: ${leaked.slice(0, 2).join(" | ")}`);

const combat = {
  title: text(".hud-title"),
  cards: q(".hand-card").length,
  enemies: document.querySelectorAll("article.foe").length,
  portraits: q("article.foe .rig-img").length,
  energy: text(".hero-stats .stat:nth-child(2) .stat-n").replace(/\s/g, ""),
  steps,
};
if (combat.title !== "战斗") problems.push(`expected 战斗, got "${combat.title}" after ${steps} map steps`);
if (combat.cards < 1) problems.push("no hand cards");
if (combat.enemies < 1) problems.push("no enemies");
if (combat.portraits !== combat.enemies) problems.push(`${combat.enemies} enemies but ${combat.portraits} portraits`);
if (!/^\d+\/\d+$/.test(combat.energy)) problems.push(`energy orb "${combat.energy}"`);

// Exercise the actual components against the rendered ink UI. jsdom supplies no layout,
// so only dimensions are stubbed; selector matching and component lifecycle remain real.
const { FxLayer } = await import(pathToFileURL(path.join(WEB, "views/fx-layer.js")).href);
const { CharacterRig } = await import(pathToFileURL(path.join(WEB, "views/character-rig.js")).href);
const fxHost = document.createElement("div");
document.body.appendChild(fxHost);
const fxApp = Vue.createApp(FxLayer, { store });
const fxVm = fxApp.mount(fxHost);
const canvas = fxVm.$refs.canvas;
canvas.getBoundingClientRect = () => ({ left: 10, top: 20, width: 960, height: 540 });
Object.defineProperties(canvas, { clientWidth: { value: 960 }, clientHeight: { value: 540 } });
const heroElement = document.querySelector(".hero-side");
const enemyElement = document.querySelector(".foe[data-enemy-id]");
assert.ok(heroElement && enemyElement, "The battle must expose both effect anchors");
const heroRect = heroElement.getBoundingClientRect;
const enemyRect = enemyElement.getBoundingClientRect;
try {
  heroElement.getBoundingClientRect = () => ({ left: 30, top: 60, width: 100, height: 200 });
  enemyElement.getBoundingClientRect = () => ({ left: 400, top: 80, width: 120, height: 240 });
  assert.deepEqual(fxVm.anchorRect("player"), { x: 70, y: 140, w: 100, h: 200 });
  assert.deepEqual(fxVm.anchorRect(enemyElement.dataset.enemyId), { x: 450, y: 180, w: 120, h: 240 });
  fxVm.spawn({ effect: "hit-spark", target: enemyElement.dataset.enemyId });
  fxVm.spawn({ effect: "card-burst", target: "player" });
  assert.equal(fxVm.active.length, 2, "Both player and enemy effects must spawn on the ink layout");
  assert.ok(fxVm.active.every(effect => Number.isFinite(effect.x) && Number.isFinite(effect.y)));
} finally {
  heroElement.getBoundingClientRect = heroRect;
  enemyElement.getBoundingClientRect = enemyRect;
  fxApp.unmount();
  fxHost.remove();
}
const rigHost = document.createElement("div");
document.body.appendChild(rigHost);
const rigApp = Vue.createApp(CharacterRig, { store, target: "player", src: store.assetUrl("player_hero") });
const rigVm = rigApp.mount(rigHost);
rigVm.$refs.img.style.filter = "brightness(1.8)";
rigVm.$refs.box.querySelector(".rig-shadow").style.transform = "scaleX(1.3)";
rigVm.settle();
assert.equal(rigVm.$refs.img.style.filter, "", "Reduced motion clears the last hurt flash");
assert.equal(rigVm.$refs.box.querySelector(".rig-shadow").style.transform, "");
rigApp.unmount();
rigHost.remove();

// ---------- regression: kind drives the art ----------
// The DTO sends the machine kind on hand cards but the localised label on choice cards.
// A mismatch used to make every card render the attack body and the star icon.
const mismatched = [];
for (const el of q(".hand-card")) {
  const kind = ["attack", "skill", "power"].find((name) => el.classList.contains(name));
  const art = el.querySelector(".art")?.style.backgroundImage || "";
  const card = store.hand.value.find((item) => item.uid === el.dataset.cardUid);
  if (!kind) {
    mismatched.push(`card without kind class: ${el.className}`);
    continue;
  }
  const expectedArt = store.assetUrl(card?.art || `card_art_${kind}`);
  if (!art.includes(expectedArt)) mismatched.push(`${kind} card uses ${art}, expected ${expectedArt}`);
  const label = el.querySelector(".ckind")?.textContent || "";
  if (label !== card?.kindLabel.slice(0, 1)) mismatched.push(`${kind} card has wrong kind label ${label}`);
}
if (mismatched.length) problems.push(`card kind/art mismatch: ${mismatched.slice(0, 2).join(" | ")}`);

// ---------- play a card ----------
const playable = document.querySelector(".hand-card:not(.unplayable)");
const energyBefore = text(".hero-stats .stat:nth-child(2) .stat-n");
if (playable) playable.click();
await wait(1500);
const after = { energy: text(".hero-stats .stat:nth-child(2) .stat-n"), logRows: q(".log .log-row").length };
if (playable && after.energy === energyBefore && after.logRows === 0) problems.push("playing a card changed nothing");

// ---------- pause overlay (Esc toggles, the run is not dropped) ----------
const pressEscape = () => dom.window.dispatchEvent(
  new dom.window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
);
pressEscape();
await wait(200);
const pauseOpened = q(".overlay").length;
if (!pauseOpened) problems.push("Escape did not open the pause overlay");
pressEscape();
await wait(200);
if (q(".overlay").length) problems.push("Escape did not close the pause overlay");
if (!document.querySelector(".hand-card")) problems.push("closing pause lost the combat screen");

// ---------- pile drawer: contents, not just counts ----------
const drawPile = document.querySelector(".pile");
let piles = { rows: 0, tabs: 0, groups: 0, merged: 0 };
if (!drawPile) problems.push("the combat screen has no clickable piles");
else {
  drawPile.click();
  await wait(250);
  piles = {
    rows: q(".pile-list li").length,
    tabs: q(".deck-tabs .ghost-btn").length,
    groups: q(".deck-group").length,
    merged: q(".deck-mult").length,
  };
  if (!piles.rows) problems.push("the pile drawer opened empty");
  if (piles.tabs < 2) problems.push(`pile drawer shows ${piles.tabs} tab(s)`);
  if (!piles.groups) problems.push("the drawer has no type groups");
  const pileLabels = Array.from(q(".pile")).map((el) => el.textContent.replace(/\s+/g, ""));
  if (!pileLabels.some((label) => label.includes("废牌"))) problems.push("the waste pile label is missing");
  if (!Array.from(q(".deck-tabs .ghost-btn")).some((el) => el.textContent.includes("废牌堆"))) {
    problems.push("the waste pile tab is missing");
  }
  const close = Array.from(q(".deck-head button")).find((button) => button.textContent.includes("关闭"));
  if (close) close.click();
  else problems.push("the pile drawer has no close button");
  await wait(150);
}

// ---------- the run pointer survives, and a second store can resume it ----------
const pointer = JSON.parse(dom.window.localStorage.getItem("carddepths.run") || "null");
if (!pointer || !pointer.sessionId) problems.push("the run pointer was not stored in localStorage");
const { createStore } = await import(pathToFileURL(path.join(WEB, "store.js")).href);
const resumed = createStore();
await resumed.resume();
const resumeState = {
  stored: Boolean(pointer && pointer.sessionId),
  sessionId: resumed.state.sessionId,
  menu: resumed.state.menu,
  error: resumed.state.error,
};
if (pointer && resumed.state.sessionId !== pointer.sessionId) problems.push("resume did not restore the stored session");
if (resumed.state.menu) problems.push("resume left the title screen open");

// ---------- additive contract fields the new screens read ----------
const sessionBlock = resumed.session.value || {};
const statsKeys = Object.keys(sessionBlock.stats || {});
const expectedStats = [
  "turns_played", "cards_played", "damage_dealt",
  "damage_taken", "elites_killed", "potions_used", "gold_earned",
];
const missingStats = expectedStats.filter((key) => !statsKeys.includes(key));
if (missingStats.length) problems.push(`session.stats missing: ${missingStats.join(",")}`);
const deckCards = sessionBlock.deck || [];
if (!deckCards.length) problems.push("session.deck is empty");
if (deckCards.some((card) => typeof card.cost !== "number" || !card.desc || !card.type)) {
  problems.push("deck cards are missing cost/type/desc");
}
const combatBlock = resumed.combat.value || {};
if (!combatBlock.pile_cards || !Array.isArray(combatBlock.pile_cards.draw)) {
  problems.push("combat.pile_cards missing from the DTO");
}

// Returning to the menu keeps the pointer: that is what the 继续 button is for.
resumed.toMenu();
if (!resumed.state.pointer) problems.push("returning to the menu forgot the usable run");
if (!resumed.state.continueInfo) problems.push("continue info is empty on the menu");

// Settings are persisted in this browser and reach the document (mute flag here).
resumed.updateSettings({ muted: true, volume: 0.4 });
const savedSettings = JSON.parse(dom.window.localStorage.getItem("carddepths.settings") || "null");
if (!savedSettings || savedSettings.muted !== true) problems.push("settings were not persisted");
if (dom.window.document.documentElement.dataset.audio !== "off") problems.push("muting did not reach the document");
resumed.updateSettings({ muted: false, volume: 0.6 });

// ---------- every requested asset must exist ----------
// A missing PNG degrades silently (this is how the starter frame 404 was found).
const urls = new Set();
for (const el of q("img[src]")) urls.add(el.getAttribute("src"));
for (const el of q("[style]")) {
  const match = /url\("?([^")]+)"?\)/.exec(el.getAttribute("style") || "");
  if (match) urls.add(match[1]);
}
const missing = [];
for (const url of urls) {
  if (!url.startsWith("/assets/")) continue;
  const response = await nodeFetch(BASE + url, { method: "HEAD" });
  if (!response.ok) missing.push(url);
}
if (missing.length) problems.push(`missing assets: ${missing.slice(0, 4).join(", ")}`);

// The elbow card carries two one-shot samples; a missing file is silent but must not be a 404.
for (const sample of ["elbow_man.wav", "what_can_i_say.wav", "chicken_quote.wav", "guts_quote.wav"]) {
  const audioProbe = await nodeFetch(`${BASE}/assets/audio/${sample}`, { method: "HEAD" });
  if (!audioProbe.ok) problems.push(`sample missing or not served: ${sample}`);
}

if (errors.length) problems.push(`console/window errors: ${errors.slice(0, 2).join(" | ")}`);
console.error = originalError;

cameraGesture.destroy();
controls.destroy();
dom.window.close();
await testServer.close();

console.log(JSON.stringify({ menu, routeNodes, routeCurrent, combat, after, pauseOpened, piles, resumeState, statsKeys, assetsChecked: urls.size }, null, 2));
if (problems.length) {
  console.log("FAILED:", problems);
  process.exit(1);
}
console.log("OK: menu -> map -> combat -> card played -> pause -> piles -> resume against the real backend");
