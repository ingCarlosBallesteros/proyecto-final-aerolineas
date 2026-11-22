/** Herramienta opcional de documentación; no es dependencia de Aero.
 * npm install --no-save @viz-js/viz
 * node scripts/render_diagrams.mjs
 * VIZ_MODULE permite indicar la ruta de una instalación existente.
 */
import {readFile, readdir, writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const {instance} = await import(process.env.VIZ_MODULE || '@viz-js/viz');
const viz = await instance();
const directory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../docs/diagramas');
for (const file of await readdir(directory)) {
  if (!file.endsWith('.dot')) continue;
  const svg = viz.renderString(await readFile(path.join(directory, file), 'utf8'), {format:'svg',engine:'dot'});
  await writeFile(path.join(directory, file.replace(/\.dot$/,'.svg')), svg);
  process.stdout.write(`Generado: ${file.replace(/\.dot$/,'.svg')}\n`);
}
