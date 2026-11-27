import {copyFileSync, mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const workerName = 'maplibre-gl-worker.mjs';
const source = fileURLToPath(import.meta.resolve(`maplibre-gl/dist/${workerName}`));
const target = new URL('../public/map-assets/', import.meta.url);
mkdirSync(target, {recursive: true});
copyFileSync(source, new URL('maplibre-gl-worker.js', target));
