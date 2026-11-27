import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const desktopDir = path.resolve(scriptDir, '..');
const repoRoot = path.resolve(desktopDir, '..', '..');
const clientDist = path.join(repoRoot, 'apps', 'client', 'dist');
const desktopDist = path.join(desktopDir, 'dist');
const tauriConfigPath = path.join(desktopDir, 'src-tauri', 'tauri.conf.json');

const requiredEntries = ['index.html', 'localhands.svg', '_expo'];
for (const entry of requiredEntries) {
  const fullPath = path.join(clientDist, entry);
  if (!fs.existsSync(fullPath)) {
    throw new Error(`Missing required client export artifact: ${fullPath}. Run pnpm build:web first.`);
  }
}

const tauriConfig = JSON.parse(fs.readFileSync(tauriConfigPath, 'utf8'));
if (tauriConfig?.build?.frontendDist !== '../dist') {
  throw new Error(`Expected tauri.conf.json build.frontendDist === "../dist", got ${JSON.stringify(tauriConfig?.build?.frontendDist)}`);
}

fs.rmSync(desktopDist, {recursive: true, force: true});
fs.cpSync(clientDist, desktopDist, {recursive: true});

let fileCount = 0;
function countFiles(dir) {
  for (const item of fs.readdirSync(dir, {withFileTypes: true})) {
    const next = path.join(dir, item.name);
    if (item.isDirectory()) countFiles(next);
    else fileCount += 1;
  }
}
countFiles(desktopDist);

console.log(`Prepared apps/desktop/dist (${fileCount} files copied from apps/client/dist) and validated tauri.conf.json.`);
