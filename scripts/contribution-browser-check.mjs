// Optional local browser check. Supply PLAYWRIGHT_MODULE when playwright-core is
// provided by the development environment instead of the workspace.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {mkdir} from 'node:fs/promises';
import {resolve} from 'node:path';

const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const base=process.env.LOCALHANDS_PREVIEW_URL||'http://127.0.0.1:8015';
assert.ok(['127.0.0.1','localhost','[::1]'].includes(new URL(base).hostname),'Run this check only against an isolated local preview.');
const browser=await chromium.launch({headless:true,...(process.env.PLAYWRIGHT_BROWSER_PATH?{executablePath:process.env.PLAYWRIGHT_BROWSER_PATH}:{})});
const context=await browser.newContext({viewport:{width:1280,height:900}});
const page=await context.newPage();
const errors=[];page.on('pageerror',e=>errors.push(e.message));
const screenshots=resolve('docs/screenshots');await mkdir(screenshots,{recursive:true});
async function json(path){const response=await context.request.get(base+'/v1'+path);assert.equal(response.status(),200);return response.json()}
async function controls(){await page.getByRole('button',{name:'SANDBOX DEMO',exact:true}).click()}
try{
 await page.goto(base+'/?sandbox=1');
 await page.getByRole('button',{name:'Enter the sandbox',exact:true}).click();
 await controls();await page.getByRole('button',{name:'Try a combined donation',exact:true}).click();
 await page.getByRole('heading',{name:'Five welcome kits for new readers',exact:true}).waitFor();
 await page.getByRole('tab',{name:'Combine items',exact:true}).click();
 await page.getByLabel('Incoming Notebook sets',{exact:true}).fill('3');
 await page.getByLabel('Incoming Pencil sets',{exact:true}).fill('3');
 await page.getByText('+3',{exact:true}).waitFor();
 await page.getByRole('region',{name:'Combined resource preview',exact:true}).screenshot({path:resolve(screenshots,'combined-contribution-preview.jpg'),type:'jpeg'});
 await page.screenshot({path:resolve(screenshots,'combined-contribution-desktop.jpg'),fullPage:true,type:'jpeg'});
 await page.getByRole('button',{name:'Review a contribution plan',exact:true}).click();
 for(const title of ['Notebook sets','Pencil sets']){
  const group=page.getByRole('group',{name:title+' checklist',exact:true});
  await group.getByRole('combobox').selectOption('new');
  await group.getByRole('checkbox',{name:'The items are clean and uncontaminated.',exact:true}).check();
  await group.getByRole('checkbox',{name:'All items are unopened.',exact:true}).check();
 }
 await page.getByRole('checkbox',{name:/I can offer all listed quantities/}).check();
 const submit=page.getByRole('button',{name:'Offer these items together',exact:true});
 assert.ok(await submit.isEnabled());
 await page.route('**/mission-control',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Practice refresh is temporarily unavailable.'})}));
 await page.getByRole('button',{name:'Refresh readiness',exact:true}).click();
 await page.getByRole('alert').filter({hasText:'Practice refresh'}).waitFor();
 assert.ok(await submit.isDisabled());
 await page.unroute('**/mission-control');
 await page.getByRole('button',{name:'Try again',exact:true}).click();
 await page.getByRole('alert').filter({hasText:'Practice refresh'}).waitFor({state:'hidden'});
 assert.ok(await submit.isEnabled());
 await page.setViewportSize({width:390,height:844});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390);
 await page.screenshot({path:resolve(screenshots,'contribution-plan-phone.jpg'),fullPage:true,type:'jpeg'});
 await page.setViewportSize({width:1280,height:900});
 const state=await json('/sandbox');const pid=state.contribution_campaign_id;
 const points=(await json('/impact')).points;
 let dropped=false;
 await page.route('**/community',async route=>{
  if(route.request().method()==='POST'&&route.request().postDataJSON()?.action==='pledge_bundle'&&!dropped){
   dropped=true;const response=await route.fetch();assert.equal(response.status(),200);await route.abort('failed');
  }else await route.continue();
 });
 await submit.click();
 await page.getByRole('button',{name:'Retry the same offer safely',exact:true}).waitFor();
 const saved=await json(`/projects/${pid}/community`);
 assert.equal(saved.supply_pledges.length,2);
 assert.equal((await json('/impact')).points,points);
 await page.getByRole('button',{name:'Retry the same offer safely',exact:true}).click();
 await page.getByRole('status').filter({hasText:'Your items were offered together.'}).waitFor();
 assert.equal((await json(`/projects/${pid}/community`)).supply_pledges.length,2);
 await page.screenshot({path:resolve(screenshots,'contribution-plan-saved.jpg'),fullPage:true,type:'jpeg'});
 await controls();await Promise.all([page.waitForResponse(r=>r.url().endsWith('/v1/sandbox/advance')&&r.request().method()==='POST'),page.getByRole('button',{name:'Let the library receive my items',exact:true}).click()]);
 await page.getByRole('heading',{name:'Five welcome kits for new readers',exact:true}).waitFor();
 assert.equal((await json('/impact')).points,points+30);
 await controls();await Promise.all([page.waitForResponse(r=>r.url().endsWith('/v1/sandbox/advance')&&r.request().method()==='POST'),page.getByRole('button',{name:'Let the packing team finish',exact:true}).click()]);
 await page.getByRole('heading',{name:'A community effort, brought to life.',exact:true}).waitFor();
 assert.equal((await json(`/projects/${pid}/mission-control`)).proof.kits_completed,5);
 assert.equal((await json('/impact')).minutes,0);
 await page.screenshot({path:resolve(screenshots,'contribution-result-desktop.jpg'),fullPage:true,type:'jpeg'});
 await page.setViewportSize({width:390,height:844});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390);
 assert.deepEqual(errors,[]);
 console.log('Browser verified: combined preview, scoped item checklists, stable phone layout, refresh recovery, lost-response retry without duplicate offers, verified receipts and five checked kits.');
}finally{
 await context.request.post(base+'/v1/sandbox/exit',{data:{}}).catch(()=>{});
 await context.close();await browser.close();
}
