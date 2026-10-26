/*

The sandbox cannot launch a headless browser (named-pipe access is denied), so this test mounts
the real Vue app in jsdom, talks to the real Python backend through the same-origin proxy, and
asserts what a browser would show: map screen -> click a node -> combat -> play a card.

Usage (needs jsdom once):

    python -m frontend.web_gui --port 8090 --api-port 8091      # in one shell
    cd <repo> && npm i jsdom --no-save                          # or use var/webcheck/node_modules
    node tools/web_flow_test.mjs http://127.0.0.1:8090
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
await wait(2200);

const q = (sel) => document.querySelectorAll(sel);
const text = (sel) => ((document.querySelector(sel) || {}).textContent || "").trim();

const mapStage = { title: text(".title"), options: q(".option").length };
if (mapStage.options < 1) problems.push(`map screen has no options (title="${mapStage.title}")`);

const node = document.querySelector(".option");
if (node) node.click();
await wait(2200);

const combat = {
  title: text(".title"),
  cards: q(".card").length,
  enemies: q(".enemy").length,
  portraits: q(".portrait").length,
  energy: text(".orb"),
};
if (combat.title !== "战斗") problems.push(`expected 战斗, got "${combat.title}"`);
if (combat.cards < 1) problems.push("no hand cards");
if (combat.enemies < 1) problems.push("no enemies");
if (combat.portraits < 1) problems.push("no enemy portrait");
if (!/^\d+\/\d+$/.test(combat.energy)) problems.push(`energy orb "${combat.energy}"`);

const card = document.querySelector(".card:not(.unplayable)");
const energyBefore = text(".orb");
if (card) card.click();
await wait(1800);
const after = { energy: text(".orb"), logRows: q(".log .row").length };
if (card && after.energy === energyBefore && after.logRows === 0) problems.push("playing a card changed nothing");

if (errors.length) problems.push(`console/window errors: ${errors.slice(0, 2).join(" | ")}`);
console.error = originalError;

console.log(JSON.stringify({ mapStage, combat, after }, null, 2));
if (problems.length) {
  console.log("FAILED:", problems);
  process.exit(1);
}
console.log("OK: map -> combat -> card played against the real backend");
