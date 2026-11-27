import {spawn} from 'node:child_process';
import {existsSync,statSync,readdirSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
process.chdir(root);
const python=path.join(root,'services/api/.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python');
const mode=process.argv[2]||'start';
function execute(command,args){return new Promise((resolve,reject)=>{if(command==='pnpm'&&process.platform==='win32'){command=process.env.ComSpec||'cmd.exe';args=['/d','/s','/c','pnpm '+args.join(' ')]}const child=spawn(command,args,{cwd:root,stdio:'inherit'});child.on('error',reject);child.on('exit',code=>code===0?resolve():reject(new Error(`Command exited with code ${code}.`)));process.once('SIGINT',()=>child.kill('SIGINT'))})}
function newest(dir){return Math.max(0,...readdirSync(dir,{withFileTypes:true}).filter(x=>!['node_modules','.expo','dist'].includes(x.name)).map(x=>x.isDirectory()?newest(path.join(dir,x.name)):statSync(path.join(dir,x.name)).mtimeMs))}
try{
 if(!existsSync(python))throw Error('The API environment is missing. Run pnpm setup:app first (see README.md).');
 if(mode==='test'){await execute(python,['-m','pytest','services/api/tests','-q']);process.exit(0)}
 if(mode==='release:audit'){await execute(python,['scripts/release_audit.py']);process.exit(0)}
 if(mode==='rehearse'){await execute(python,['scripts/hosted_program_rehearsal.py',...process.argv.slice(3)]);process.exit(0)}
 if(mode==='notifications'){
  const envFile=path.join(root,'.env');
  if(existsSync(envFile))process.loadEnvFile(envFile);
  const apiDir=path.join(root,'services/api');
  process.env.PYTHONPATH=[apiDir,process.env.PYTHONPATH].filter(Boolean).join(path.delimiter);
  await execute(python,['-m','app.notification_worker',...process.argv.slice(3)]);
  process.exit(0);
 }
 if(mode==='demo'||mode==='demo:check'){
  if(mode==='demo'){
   let running;
   try{running=await fetch('http://127.0.0.1:8004/v1/health',{signal:AbortSignal.timeout(2000)})}catch{}
   if(running){
    const health=await running.json().catch(()=>({}));
    if(health.hackathon_demo!==true)throw Error('Port 8004 is occupied by another service.');
    console.log('The hackathon demo is already running at http://127.0.0.1:8004/.');
    process.exit(0);
   }
   process.env.EXPO_PUBLIC_API_URL='';
   process.env.EXPO_NO_DOTENV='1';
   await execute('pnpm',['--filter','@localhands/client','export:web','--output-dir','../../.data/demo-web']);
  }
  await execute(python,['scripts/hackathon_demo.py',mode==='demo:check'?'check':'serve']);
  process.exit(0);
 }
 if(mode!=='api'){
  const index=path.join(root,'apps/client/dist/index.html');
  const config=path.join(root,'apps/client/app.json');
  if(!existsSync(index)||['src','app','public'].some(dir=>newest(path.join(root,'apps/client',dir))>statSync(index).mtimeMs)||statSync(config).mtimeMs>statSync(index).mtimeMs){console.log('Building the latest LocalHands web app…');await execute('pnpm',['build:web'])}
 }
 const envFile=path.join(root,'.env');
 if(existsSync(envFile))process.loadEnvFile(envFile);
 const port=process.env.PORT||'8000';
 let response;
 try{response=await fetch(`http://127.0.0.1:${port}/v1/health`,{signal:AbortSignal.timeout(2000)})}catch{}
 if(response){
  const health=await response.json().catch(()=>({}));
  if(health.solver!=='OR-Tools CP-SAT')throw Error(`Port ${port} is occupied by another service. Set PORT to a free port.`);
  const expectedAuth=process.env.AUTH_MODE==='supabase'?'Supabase Auth':'local accounts';
  if(health.auth!==expectedAuth)throw Error(`LocalHands is running on port ${port} with different sign-in settings. Stop that server before starting it with the new configuration.`);
  console.log(`LocalHands is already running. Open http://127.0.0.1:${port}/ — no second server is needed.`);
  process.exit(0);
 }
 console.log(`Open LocalHands at http://127.0.0.1:${port}/`);
 await execute(python,['-m','uvicorn','app.main:app','--app-dir',path.join(root,'services/api'),'--host','0.0.0.0','--port',port,'--reload','--reload-dir',path.join(root,'services/api/app')]);
}catch(error){console.error(`LocalHands: ${error.message}`);process.exitCode=1}
