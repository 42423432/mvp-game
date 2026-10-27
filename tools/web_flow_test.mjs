/*

The sandbox cannot launch a headless browser (named-pipe access is denied), so this test mounts
the real Vue app in jsdom, talks to the real Python backend through the same-origin proxy, and
asserts what a browser would show: menu -> pick a mode -> advance the map -> combat -> play a card.

Usage:

    python -m frontend.web_gui --port 8095 --api-port 8766 --store memory   # in one shell
    node tools/web_flow_test.mjs http://127.0.0.1:8095
*/
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { JSDOM } from "jsdom";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WEB = path.join(HERE, "..", "frontend", "webview");
const BASE = process.argv[2] || process.env.WEB_BASE || "http://127.0.0.1:8090";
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

const problems = [];
const errors = [];
dom.window.addEventListener("error", (event) => errors.push(String(event.error || event.message)));
const originalError = console.error;
console.error = (...args) => errors.push(args.map(String).join(" "));

await import(pathToFileURL(path.join(WEB, "app.js")).href);
await wait(1500);

const q = (sel) => document.querySelectorAll(sel);
const text = (sel) => ((document.querySelector(sel) || {}).textContent || "").trim();

// ---------- title screen ----------
const menu = { modes: q(".mode-card").length, logo: text(".logo") };
if (menu.modes < 1) problems.push("menu offers no mode cards");
if (!/Card Depths/.test(menu.logo)) problems.push(`menu logo missing (got "${menu.logo}")`);

const modeCard = document.querySelector(".mode-card:not(.disabled)");
if (!modeCard) problems.push("no enabled mode card to click");
else modeCard.click();
await wait(1800);

// ---------- advance the map until a fight starts ----------
// Map nodes are random per seed, so follow whichever battle node is on offer rather than
// assuming the first option is a fight.
let steps = 0;
while (steps < 10) {
  if (document.querySelector(".card") && text(".title") === "战斗") break;
  const battle = document.querySelector(".option.choice-battle");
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
  title: text(".title"),
  cards: q(".card").length,
  enemies: document.querySelectorAll("article.enemy").length,
  portraits: q("article.enemy .portrait").length,
  energy: text(".orb"),
  steps,
};
if (combat.title !== "战斗") problems.push(`expected 战斗, got "${combat.title}" after ${steps} map steps`);
if (combat.cards < 1) problems.push("no hand cards");
if (combat.enemies < 1) problems.push("no enemies");
if (combat.portraits !== combat.enemies) problems.push(`${combat.enemies} enemies but ${combat.portraits} portraits`);
if (!/^\d+\/\d+$/.test(combat.energy)) problems.push(`energy orb "${combat.energy}"`);

// ---------- regression: kind drives the art ----------
// The DTO sends the machine kind on hand cards but the localised label on choice cards.
// A mismatch used to make every card render the attack body and the star icon.
const mismatched = [];
for (const el of q(".card")) {
  const kind = ["attack", "skill", "power"].find((name) => el.classList.contains(name));
  const body = el.style.backgroundImage || "";
  const glyph = (el.querySelector(".kind-glyph") || {}).style;
  if (!kind) {
    mismatched.push(`card without kind class: ${el.className}`);
    continue;
  }
  if (!body.includes(`card_body_${kind}`)) mismatched.push(`${kind} card uses ${body}`);
  if (glyph && glyph.backgroundImage && !/icon_/.test(glyph.backgroundImage)) {
    mismatched.push(`${kind} card has no glyph icon`);
  }
}
if (mismatched.length) problems.push(`card kind/art mismatch: ${mismatched.slice(0, 2).join(" | ")}`);

// ---------- play a card ----------
const playable = document.querySelector(".card:not(.unplayable)");
const energyBefore = text(".orb");
if (playable) playable.click();
await wait(1500);
const after = { energy: text(".orb"), logRows: q(".log .log-row").length };
if (playable && after.energy === energyBefore && after.logRows === 0) problems.push("playing a card changed nothing");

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

if (errors.length) problems.push(`console/window errors: ${errors.slice(0, 2).join(" | ")}`);
console.error = originalError;

console.log(JSON.stringify({ menu, combat, after, assetsChecked: urls.size }, null, 2));
if (problems.length) {
  console.log("FAILED:", problems);
  process.exit(1);
}
console.log("OK: menu -> map -> combat -> card played against the real backend");
