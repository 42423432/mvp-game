// Rebuild offline browser hand detection assets after `npm ci --prefix assets`.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const source = path.join(root, 'assets/node_modules/@mediapipe/tasks-vision');
const target = path.join(root, 'assets/hand');
const trainingModel = path.join(root, 'training/models/hand_landmarker.task');
const model = path.resolve(root, process.argv[2] || (fs.existsSync(trainingModel) ? trainingModel : path.join(target, 'hand_landmarker.task')));
const manifest = JSON.parse(fs.readFileSync(path.join(source, 'package.json'), 'utf8'));
if (manifest.version !== '1.2.3') throw new Error('Install the pinned tasks-vision 1.2.3 first');
if (!fs.existsSync(model)) throw new Error('Provide an existing hand_landmarker.task as the first argument');
fs.mkdirSync(path.join(target, 'wasm'), { recursive:true });
fs.copyFileSync(path.join(source, 'vision_bundle.js'), path.join(target, 'vision_bundle.js'));
// Python's default static server serves .mjs as text/plain on some Windows hosts.
fs.copyFileSync(path.join(source, 'vision_bundle.mjs'), path.join(target, 'vision_bundle.module.js'));
for (const name of fs.readdirSync(path.join(source, 'wasm'))) {
  if (/^vision_wasm.*\.(js|wasm)$/.test(name)) fs.copyFileSync(path.join(source, 'wasm', name), path.join(target, 'wasm', name));
}
if (model !== path.join(target, 'hand_landmarker.task')) fs.copyFileSync(model, path.join(target, 'hand_landmarker.task'));
fs.writeFileSync(path.join(target, 'NOTICE.txt'), 'MediaPipe Tasks Vision '+manifest.version+'\nCopyright Google LLC. Apache License 2.0.\nhttps://github.com/google-ai-edge/mediapipe\nModel: https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task\nAll runtime and model requests stay on the game origin.\n');
console.log('Prepared offline hand runtime:', target);
