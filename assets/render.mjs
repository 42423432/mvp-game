// Rasterise every SVG in assets/svg into assets/generated at a fixed zoom.
// SVG is the editable art source; the game loads the PNG so pygame never parses vectors.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Resvg } from '@resvg/resvg-js';

const here = path.dirname(fileURLToPath(import.meta.url));
const svgDir = path.join(here, 'svg');
const outDir = path.join(here, 'generated');
const scale = Number(process.argv[2] ?? 2);

fs.mkdirSync(outDir, { recursive: true });

const files = fs.readdirSync(svgDir).filter((name) => name.endsWith('.svg')).sort();
let rendered = 0;

for (const name of files) {
  const svg = fs.readFileSync(path.join(svgDir, name), 'utf8');
  const resvg = new Resvg(svg, {
    fitTo: { mode: 'zoom', value: scale },
    background: 'rgba(0,0,0,0)',
    font: { loadSystemFonts: false },
  });
  const image = resvg.render();
  const png = image.asPng();
  const target = path.join(outDir, name.replace(/\.svg$/, '.png'));
  fs.writeFileSync(target, png);
  console.log(`${name} -> ${path.basename(target)} ${image.width}x${image.height} ${png.length}B`);
  rendered += 1;
}

console.log(`rendered ${rendered} file(s) at zoom ${scale}`);
