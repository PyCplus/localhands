import {spawnSync} from 'node:child_process';
import {existsSync} from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');process.chdir(root);
function run(cmd,args){if(cmd==='pnpm'&&process.platform==='win32'){cmd=process.env.ComSpec||'cmd.exe';args=['/d','/s','/c','pnpm '+args.join(' ')]}const r=spawnSync(cmd,args,{stdio:'inherit'});if(r.error||r.status!==0)throw Error(r.error?.message||`${cmd} failed (${r.status})`)}
try{
 run('pnpm',['install','--frozen-lockfile']);
 const venv=path.join(root,'services/api/.venv'),py=path.join(venv,process.platform==='win32'?'Scripts/python.exe':'bin/python');
 if(!existsSync(py)){
  const bundled=path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe');
  if(process.platform==='win32'&&existsSync(bundled))run(bundled,['-m','venv',venv]);
  else run(process.platform==='win32'?'py':'python3',process.platform==='win32'?['-3.12','-m','venv',venv]:['-m','venv',venv]);
 }
 run(py,['-m','pip','install','uv==0.13.6']);
 run(py,['-m','uv','sync','--project','services/api','--frozen']);
 console.log('Setup complete. Run pnpm start to build and serve LocalHands.');
}catch(e){console.error(e.message);process.exitCode=1}
