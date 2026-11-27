// Run against the shared web + demo deployment or a disposable equivalent.
// Set LOCALHANDS_TEST_SIGNUP=1 only for a disposable local deployment.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';

const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const base=new URL(process.env.LOCALHANDS_PREVIEW_URL||'http://127.0.0.1:8000');
const signup=process.env.LOCALHANDS_TEST_SIGNUP==='1';
assert.ok(!signup||['127.0.0.1','localhost','[::1]'].includes(base.hostname),'Signup testing requires a disposable local deployment.');
const browser=await chromium.launch({headless:true,...(process.env.PLAYWRIGHT_BROWSER_PATH?{executablePath:process.env.PLAYWRIGHT_BROWSER_PATH}:{})});
const context=await browser.newContext({viewport:{width:1280,height:800},reducedMotion:'reduce'});
const page=await context.newPage();
const writes=[],errors=[];
page.on('pageerror',error=>errors.push(error.message));
page.on('request',request=>{if(request.method()==='POST')writes.push(new URL(request.url()).pathname)});

async function checkTutorial(trigger){
 await trigger.click();
 const tutorial=page.getByRole('dialog',{name:'Workspace tutorial',exact:true});
 await tutorial.getByRole('heading',{name:'Discover',exact:true}).waitFor();
 assert.equal(await tutorial.getByLabel('Jump to a page').locator('option').count(),8);
 await tutorial.getByRole('button',{name:'Next page'}).click();
 await tutorial.getByRole('heading',{name:'Resource map',exact:true}).waitFor();
 await tutorial.getByLabel('Jump to a page').selectOption('7');
 await tutorial.getByRole('heading',{name:'Settings',exact:true}).waitFor();
 await tutorial.getByRole('button',{name:'Finish tutorial'}).click();
 assert.equal(await tutorial.count(),0);
}

try{
 await page.goto(new URL('/',base).href);
 const banner=page.getByRole('banner').filter({has:page.getByRole('button',{name:'Demos',exact:true})});
 await banner.getByRole('button',{name:'Create account',exact:true}).waitFor();
 assert.equal(await banner.getByRole('button',{name:'My profile',exact:true}).count(),0);
 await banner.getByRole('button',{name:'Create account',exact:true}).click();
 const auth=page.getByRole('dialog',{name:'Sign in or create an account'});
 await auth.getByRole('heading',{name:'Create your account'}).waitFor();
 assert.equal(await auth.getByRole('button',{name:'Explore demos without an account'}).count(),1);
 await auth.getByRole('button',{name:'Close dialog'}).click();

 await banner.getByRole('button',{name:'Demos',exact:true}).click();
 let demos=page.getByRole('dialog',{name:'Explore LocalHands demos'});
 assert.equal(await demos.getByRole('link',{name:'Start judge tour'}).getAttribute('href'),'/demo?judge=1');
 await checkTutorial(demos.getByRole('button',{name:'Start the tutorial'}));
 assert.deepEqual(writes,[]);

 await banner.getByRole('button',{name:'Demos',exact:true}).click();
 demos=page.getByRole('dialog',{name:'Explore LocalHands demos'});
 await demos.getByRole('link',{name:'Explore the sandbox'}).click();
 await page.getByRole('heading',{name:'Try LocalHands',exact:true}).waitFor();
 await checkTutorial(page.getByRole('main').getByRole('button',{name:'Start the tutorial'}));
 assert.deepEqual(writes,[]);

 await page.setViewportSize({width:320,height:667});
 const width=await page.evaluate(()=>document.documentElement.scrollWidth);
 assert.equal(width,320,'Demo and tutorial entry should fit a narrow phone.');
 await page.getByRole('main').getByRole('link',{name:'Start judge tour'}).click();
 const judge=page.getByRole('region',{name:'Find a neighborhood need'});
 await judge.getByRole('button',{name:'Open resource map'}).waitFor();
 await checkTutorial(judge.getByRole('button',{name:'Workspace tutorial'}));
 assert.deepEqual(writes,['/demo/v1/sandbox/start']);
 await judge.getByRole('button',{name:'Exit demo'}).click();
 await banner.getByRole('button',{name:'Create account',exact:true}).waitFor();
 assert.equal(await banner.getByRole('button',{name:'My profile',exact:true}).count(),0);

 if(signup){
  await page.goto(new URL('/?account=create',base).href);
  await auth.getByLabel('Your name').fill('Visitor check');
  await auth.getByLabel('Email address').fill(`visitor-${Date.now()}@example.com`);
  await auth.locator('input[name=password]').fill('test-only-password-2026');
  await auth.getByLabel('Confirm password').fill('test-only-password-2026');
  await auth.getByRole('button',{name:'Create my account'}).click();
  await banner.getByRole('button',{name:'My profile',exact:true}).waitFor();
  assert.equal(await page.getByRole('dialog').count(),0);
  await checkTutorial(page.getByRole('region',{name:'Get started'}).getByRole('button',{name:'Workspace tutorial'}));
 }
 assert.deepEqual(errors,[]);
 console.log('Verified guest entry, account entry, read-only tutorial, demo links, and narrow layout.');
}finally{
 await context.close();
 await browser.close();
}
