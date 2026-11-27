// Safe against production: this check never submits registration or real-account writes.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {mkdir} from 'node:fs/promises';

const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const base=process.env.LOCALHANDS_PREVIEW_URL||'http://127.0.0.1:8160';
const artifacts=process.env.LOCALHANDS_QA_OUTPUT||'.data/landing-qa';
await mkdir(artifacts,{recursive:true});
const browser=await chromium.launch({headless:true,...(process.env.PLAYWRIGHT_BROWSER_PATH?{executablePath:process.env.PLAYWRIGHT_BROWSER_PATH}:{})});
const errors=[];
const writes=[];
try{
 for(const [width,height,theme,savedTheme] of [[2560,1440,'light'],[1440,900,'light'],[1366,768,'dark'],[900,900,'light'],[768,1024,'dark'],[390,844,'light'],[390,844,'light','dark'],[375,812,'light'],[375,812,'dark'],[320,740,'light']]){
  const context=await browser.newContext({viewport:{width,height},colorScheme:theme,reducedMotion:'reduce'});
  if(savedTheme)await context.addInitScript(theme=>localStorage.setItem('localhands.theme',theme),savedTheme);
  const page=await context.newPage();
  page.on('pageerror',error=>errors.push(error.message));
  page.on('request',request=>{if(['POST','PATCH','DELETE'].includes(request.method()))writes.push(request.url())});
  await page.goto(base);
  const hero=page.locator('.landing-hero');
  await hero.getByRole('heading',{level:1,name:"Find where you're needed. Bring people together. Make change happen."}).waitFor();
  await page.evaluate(()=>document.fonts.ready);
  const missionFonts=await page.evaluate(()=>Array.from(document.fonts)
   .filter(font=>font.family==='Alegreya Sans'&&font.status==='loaded')
   .map(font=>font.weight).sort());
  assert.deepEqual(missionFonts,['400','700'],'Mission fonts loaded');
  const expectedTheme=savedTheme||'light';
  assert.equal(await page.evaluate(()=>document.documentElement.dataset.theme),expectedTheme);
  assert.equal(await page.locator('.lh-landing').evaluate(el=>getComputedStyle(el).backgroundColor),expectedTheme==='light'?'rgb(252, 251, 247)':'rgb(19, 36, 27)');
  assert.ok(await hero.locator('.landing-hero-mark svg').evaluate(el=>{const box=el.getBoundingClientRect();return Math.abs(box.left+box.width/2-innerWidth/2)<2}),'Hero mark is centered');
  const links=hero.getByRole('group',{name:'Choose how to start'}).getByRole('link');
  assert.deepEqual(await links.allTextContents(),['Try Guided Demo','Explore Sandbox','Create Free Account']);
  assert.equal(await links.nth(0).getAttribute('href'),'/demo?demo=1&fresh=1');
  assert.equal(await links.nth(1).getAttribute('href'),'/demo?sandbox=1');
  assert.equal(await hero.locator('img, .landing-map-frame').count(),0);
  const linkBoxes=await links.evaluateAll(elements=>elements.map(el=>{
   const {left,width,top,bottom}=el.getBoundingClientRect();
   return {middle:left+width/2,top,bottom,viewport:innerWidth};
  }));
  for(const [index,box] of linkBoxes.entries()){
   assert.ok(Math.abs(box.middle-box.viewport/2)<2,'Entry choice centered at '+width);
   assert.ok(box.bottom-box.top>=44,'Entry choice has a full touch target');
   if(index>0)assert.ok(linkBoxes[index-1].bottom<box.top,'Entry choices stack vertically');
  }
  const sections=page.locator('.lh-landing main > section');
  assert.deepEqual(await sections.locator('h1,h2').allTextContents(),[
   "Find where you're needed. Bring people together. Make change happen.",
   'Good intentions are a start. LocalHands helps turn them into action.',
   'See where a helping hand could make a difference.',
   'Finding people is only the beginning. Getting things done takes coordination.',
   "There's more than one way to help.",
   'See the good you do. Keep doing it together.',
   'A stronger community starts when helping becomes easier.',
   'Your community has a place for you.',
  ]);
  for(const selector of ['.landing-journey-list > li','.landing-campaign ol > li','.landing-personas > article']){
   const items=await page.locator(selector).evaluateAll(elements=>elements.map(el=>{
    const {left,width,top,bottom}=el.getBoundingClientRect();
    return {middle:left+width/2,top,bottom,viewport:innerWidth};
   }));
   assert.equal(items.length,selector.includes('personas')?3:4);
   for(const [index,item] of items.entries()){
    assert.ok(Math.abs(item.middle-item.viewport/2)<2,'Story item centered at '+width);
    if(index>0)assert.ok(items[index-1].bottom<=item.top,'Story items stack vertically');
   }
  }
  const map=page.locator('#resource-map');
  const preview=map.getByRole('img',{name:/fictional volunteer role/});
  assert.equal(await preview.getAttribute('loading'),'lazy');
  await preview.scrollIntoViewIfNeeded();
  const image=await preview.evaluate(async img=>{
   await img.decode();
   return {path:new URL(img.currentSrc).pathname,width:img.naturalWidth,height:img.naturalHeight};
  });
  assert.deepEqual(image,width<=600
   ?{path:'/assets/landing-resource-map-mobile.webp',width:880,height:660}
   :{path:'/assets/landing-resource-map.webp',width:2080,height:1040});
  assert.equal(await map.getByRole('link',{name:'Explore Resource Map',exact:true}).getAttribute('href'),'/?page=map');
  assert.equal(await map.getByRole('link',{name:'Explore the sandbox map',exact:true}).getAttribute('href'),'/demo?sandbox=1&page=map');
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Landing fits '+width);
  await page.evaluate(()=>scrollTo(0,0));
  if(width>=360)assert.ok(linkBoxes[2].bottom<height,'All three entry choices fit the first screen at '+width+'×'+height);
  assert.ok(linkBoxes[0].bottom<height,'Primary entry choice fits the first screen at '+width+'×'+height);
  assert.equal(await page.getByRole('button',{name:'My profile',exact:true}).count(),0);
  await page.screenshot({path:`${artifacts}/landing-${width}-${expectedTheme}-os-${theme}.jpg`});
  if([1440,768,390].includes(width))await page.screenshot({path:`${artifacts}/full-${width}-${expectedTheme}.jpg`,fullPage:true});
  if(width<=980){
   const toggle=page.getByRole('button',{name:'Open menu',exact:true});
   await toggle.click();
   const navigation=page.getByRole('navigation',{name:'Main navigation'});
   assert.ok(await navigation.getByRole('button',{name:'Resource Map',exact:true}).isVisible());
   await page.keyboard.press('Tab');
   assert.ok(await navigation.getByRole('button',{name:'How It Works',exact:true}).evaluate(el=>el===document.activeElement));
   await page.keyboard.press('Escape');
   assert.equal(await page.getByRole('button',{name:'Open menu',exact:true}).evaluate(el=>el===document.activeElement),true);
   await toggle.click();
   await navigation.getByRole('button',{name:'How It Works',exact:true}).click();
   assert.equal(await toggle.getAttribute('aria-expanded'),'false');
  }
  await links.nth(2).click();
  const auth=page.getByRole('dialog',{name:'Sign in or create an account'});
  await auth.getByRole('heading',{name:'Create your account',exact:true}).waitFor();
  assert.ok(await auth.locator('.lh-brand-mark').isVisible());
  assert.equal(await page.evaluate(()=>getComputedStyle(document.documentElement).colorScheme),expectedTheme);
  if(width===1440){
   await page.reload();
   await auth.getByRole('heading',{name:'Create your account',exact:true}).waitFor();
  }
  await auth.getByRole('button',{name:'Close dialog',exact:true}).click();
  assert.equal(new URL(page.url()).searchParams.has('account'),false);
  await page.getByRole('banner').getByRole('link',{name:'Log In',exact:true}).click();
  await auth.getByRole('heading',{name:'Welcome back',exact:true}).waitFor();
  await auth.getByRole('button',{name:'Close dialog',exact:true}).click();
  await page.getByRole('contentinfo').getByRole('button',{name:'Privacy',exact:true}).click();
  const privacy=page.getByRole('dialog',{name:'Privacy at LocalHands'});
  await privacy.waitFor();
  await page.keyboard.press('Shift+Tab');
  assert.equal(await privacy.getByRole('button',{name:'Close',exact:true}).evaluate(el=>el===document.activeElement),true);
  await page.keyboard.press('Tab');
  assert.equal(await privacy.getByRole('button',{name:'Close dialog',exact:true}).evaluate(el=>el===document.activeElement),true);
  await page.keyboard.press('Escape');
  assert.equal(await privacy.count(),0);
  assert.equal(await page.getByRole('contentinfo').getByRole('button',{name:'Privacy',exact:true}).evaluate(el=>el===document.activeElement),true);
  await context.close();
 }
 assert.deepEqual(errors,[]);
 assert.deepEqual(writes,[],'Reading the landing page and forms never creates an account or demo');
 console.log('Passed ten ultrawide/desktop/tablet/phone layouts, light default on dark OS, stored dark mode, reduced motion, entry links, anonymous state, account forms, mobile menus, and dialog keyboard focus. No account or demo writes.');
}finally{await browser.close()}

