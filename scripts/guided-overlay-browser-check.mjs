import assert from 'node:assert/strict';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const browser = await chromium.launch({
  headless: true,
  ...(process.env.PLAYWRIGHT_BROWSER_PATH ? {executablePath:process.env.PLAYWRIGHT_BROWSER_PATH} : {}),
});
const demoBase = process.env.LOCALHANDS_DEMO_URL || 'http://127.0.0.1:8004/';
const home = process.env.LOCALHANDS_HOME_URL || 'http://127.0.0.1:8160/';
const target = (page, id) => page.locator('[data-tour-id="' + id + '"]').filter({visible:true}).first();
const card = page => page.locator('.lh-tour-card');
const graphic = page => page.locator('.lh-tour-chevron-strip > rect');
const active = (page, id) => target(page,id).and(page.locator('.lh-tour-target'));
const errors = [];

async function view(options) {
  const page = await browser.newPage(options);
  page.setDefaultTimeout(20000);
  page.on('pageerror', error => errors.push(error.message));
  await page.addInitScript(() => {
    const motion = window.tourMotion = {reveals:[], resets:0, loaders:0};
    const scrollIntoView = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = function(options) {
      const id = this.getAttribute('data-tour-id');
      if (id) motion.reveals.push({id, behavior:options?.behavior,
        covered:Boolean(document.querySelector('.lh-demo-entrance[data-leaving="false"]'))});
      return scrollIntoView.call(this,options);
    };
    const scrollTo = window.scrollTo;
    window.scrollTo = function(...args) {
      if (args[0] === 0 && args[1] === 0 && document.querySelector('[data-guided-navigation]')) motion.resets++;
      return scrollTo.apply(this,args);
    };
    new MutationObserver(() => {
      if (document.querySelector('[data-guided-navigation] .rg-loading')) motion.loaders++;
    }).observe(document,{childList:true,subtree:true});
  });
  return page;
}

async function step(page, id) {
  const control = active(page,id);
  await control.waitFor();
  await control.click();
}

async function checkHighlightAlignment(page, id) {
  const control = active(page,id);
  await control.waitFor();
  // A smooth reveal can start showing a clipped outline before the control settles.
  await page.waitForFunction(id => {
    const control = document.querySelector(`[data-tour-id="${id}"].lh-tour-target`);
    const ring = document.querySelector('.lh-tour-spotlight:not([hidden])');
    if (!control || !ring) return false;
    const bounds = control.getBoundingClientRect();
    const glow = ring.getBoundingClientRect();
    return Math.abs(glow.width - bounds.width - 8) <= 2 && Math.abs(glow.height - bounds.height - 8) <= 2;
  },id);
  const observations = await control.evaluate(async element => {
    const ring = document.querySelector('.lh-tour-spotlight');
    // Match the kind of transform used by the real page and tab transitions.
    // Moving an element this way neither resizes it nor changes its DOM.
    const animation = element.animate(
      [{transform:'translate(0, 0)'}, {transform:'translate(26px, -22px)'}, {transform:'translate(0, 0)'}],
      {duration:400},
    );
    await animation.ready;
    let missing = 0;
    let maxCenterError = 0;
    let maxPaddingError = 0;
    do {
      await new Promise(requestAnimationFrame);
      const controlRect = element.getBoundingClientRect();
      const ringRect = ring.getBoundingClientRect();
      if (ring.hidden) missing++;
      maxCenterError = Math.max(maxCenterError,
        Math.abs(ringRect.left + ringRect.right - controlRect.left - controlRect.right) / 2,
        Math.abs(ringRect.top + ringRect.bottom - controlRect.top - controlRect.bottom) / 2);
      maxPaddingError = Math.max(maxPaddingError,
        Math.abs(ringRect.width - controlRect.width - 8), Math.abs(ringRect.height - controlRect.height - 8));
    } while (animation.playState === 'running');
    animation.cancel();
    return {missing,maxCenterError,maxPaddingError};
  });
  assert.equal(observations.missing,0,JSON.stringify(observations));
  assert.ok(observations.maxCenterError <= 2,JSON.stringify(observations));
  assert.ok(observations.maxPaddingError <= 2,JSON.stringify(observations));
}

try {
  const page = await view({viewport:{width:1440,height:900}});
  await page.goto(home);
  const entry = page.getByRole('link',{name:'Try Guided Demo',exact:true}).first();
  await entry.waitFor();
  assert.equal(await page.locator('.lh-tour-overlay').count(),0);
  const demoUrl = new URL(demoBase);
  if (demoUrl.origin === new URL(home).origin) await entry.click();
  else await page.goto(demoBase + '?demo=1&fresh=1');
  const entrance = page.locator('.lh-demo-entrance[data-leaving="false"]');
  await entrance.waitFor();
  await active(page,'demo-pantry').waitFor();
  await entrance.waitFor({state:'hidden'});
  await page.locator('.lh-tour-spotlight:not([hidden])').waitFor();
  assert.ok((await page.evaluate(() => window.tourMotion.reveals)).some(
    ({id, behavior, covered}) => id === 'demo-pantry' && behavior === 'instant' && covered),
    'The initial scroll is hidden behind the entrance.');
  if (demoUrl.pathname === '/demo') {
    assert.ok((await page.request.get(new URL('/demo/v1/me',demoUrl).href)).ok());
    assert.equal((await page.request.get(new URL('/v1/me',demoUrl).href)).status(),401);
  }
  assert.equal(await card(page).getByRole('button',{name:/skip/i}).count(),0);
  const before = page.url();
  await target(page,'nav-map').click();
  assert.equal(page.url(),before);
  await card(page).getByRole('heading',{name:'Open the community pantry'}).waitFor();

  await page.mouse.move(950,500);
  await page.mouse.wheel(0,3000);
  await page.locator('.lh-tour-edge:not([hidden])').filter({hasText:'Scroll up'}).waitFor();
  assert.ok(await active(page,'demo-pantry').count(), 'actual target remains highlighted in the page');
  await page.waitForFunction(() => Number(document.querySelector('.lh-tour-chevron-strip > rect')?.getAttribute('width')) > 40);
  const transform = await graphic(page).getAttribute('transform');
  await page.mouse.move(1020,600);
  await page.waitForFunction(previous => document.querySelector('.lh-tour-chevron-strip > rect')?.getAttribute('transform') !== previous, transform);
  assert.notEqual(await page.locator('.lh-tour-chevron').evaluate(node => getComputedStyle(node).animationName), 'none');
  await card(page).getByRole('button',{name:'Go to highlight'}).click();
  await page.locator('.lh-tour-spotlight:not([hidden])').waitFor();
  assert.equal(await page.evaluate(() => document.activeElement?.getAttribute('data-tour-id')), 'demo-pantry');
  await checkHighlightAlignment(page,'demo-pantry');

  for (const id of ['demo-pantry','opportunity-roles','demo-request-role','demo-host-confirm','opportunity-mission',
    'demo-recovery-cancel','opportunity-host','recruitment-search','demo-recovery-candidate','demo-recovery-send',
    'demo-recovery-accept','demo-host-verify','nav-impact','impact-passport','subnav-results','demo-explore']) {
    if (id === 'recruitment-search') {
      await active(page,id).waitFor();
      const explanation = await card(page).locator('#guided-demo-instruction').innerText();
      assert.equal((explanation.match(/[.!?](?:\s|$)/g) ?? []).length,3);
      assert.match(explanation,/CP-SAT/);
      assert.match(explanation,/confirmed volunteers in place/);
      await checkHighlightAlignment(page,id);
    }
    await step(page,id);
  }
  await card(page).waitFor({state:'hidden'});
  const desktopMotion = await page.evaluate(() => window.tourMotion);
  assert.ok(desktopMotion.reveals.some(({id, behavior, covered}) =>
    ['demo-request-role','recruitment-search','demo-host-verify'].includes(id) && behavior === 'smooth' && !covered),
    'Later steps scroll smoothly in the workspace.');
  assert.equal(desktopMotion.resets,0,'The workspace no longer scrolls to the top during the guide.');
  assert.equal(desktopMotion.loaders,0,'The workspace stays visible while demo views load.');
  await target(page,'nav-discover').click();
  await page.evaluate(() => window.scrollTo(0,600));
  await page.waitForFunction(() => window.scrollY > 0);
  await target(page,'nav-mine').click();
  await page.waitForFunction(() => window.scrollY === 0);
  console.log('Completed Guided Demo, verified entrance and step scrolling, checked off-screen chevrons, and blocked an unrelated navigation click.');

  const phone = await view({viewport:{width:390,height:844},hasTouch:true,isMobile:true,reducedMotion:'reduce'});
  await phone.goto(demoBase + '?sandbox=1');
  await phone.getByRole('button',{name:'Tours',exact:true}).first().tap();
  const menu = phone.getByRole('dialog',{name:'Tutorials & Tours'});
  assert.equal(await menu.locator('article').count(),4);
  await menu.getByRole('button',{name:'Start the tour'}).tap();
  assert.equal(await phone.locator('.lh-tour-chevron').evaluate(node => getComputedStyle(node).animationName),'none');
  await active(phone,'nav-menu').tap();
  await target(phone,'nav-map').tap();
  await active(phone,'nav-discover').tap();
  await active(phone,'discover-search').waitFor();
  await card(phone).getByRole('button',{name:'Continue'}).tap();
  await active(phone,'nav-menu').tap();
  await active(phone,'nav-map').tap();
  await active(phone,'resource-map-list').tap();
  await active(phone,'resource-map-request').tap();
  await active(phone,'nav-menu').tap();
  await active(phone,'nav-priorities').tap();
  await active(phone,'subnav-ideas').tap();
  await card(phone).getByRole('heading',{name:'Open My work',exact:true}).waitFor();
  await card(phone).getByRole('button',{name:'End tour'}).tap();
  await card(phone).waitFor({state:'hidden'});
  await phone.getByRole('button',{name:'Tours',exact:true}).first().tap();
  await menu.getByRole('button',{name:'Resume',exact:true}).tap();
  await active(phone,'nav-menu').waitFor();
  for (const sequence of [
    ['nav-mine','my-work-schedule'], ['nav-inbox'], ['nav-impact','impact-passport'],
    ['nav-leaders'], ['nav-planner','planner-return'], ['nav-settings'],
  ]) {
    await active(phone,'nav-menu').tap();
    for (const id of sequence) {
      if (id === 'planner-return') {
        await active(phone,id).waitFor();
        assert.equal(await card(phone).getByRole('heading').innerText(),'Return to the community workspace');
      }
      await active(phone,id).tap();
    }
  }
  await card(phone).getByRole('button',{name:'Finish'}).tap();
  await phone.getByRole('heading',{name:'Tour complete'}).waitFor();
  await phone.getByRole('button',{name:'Browse tours',exact:true}).tap();
  await menu.locator('article').filter({hasText:'Advanced Community Tools'}).getByRole('button',{name:'Start',exact:true}).tap();
  await active(phone,'nav-menu').tap();
  await active(phone,'nav-planner').tap();
  await active(phone,'planner-return').waitFor();
  assert.equal(await card(phone).getByRole('heading').innerText(),'Back to community');
  await phone.locator('.lh-tour-spotlight:not([hidden])').waitFor();
  const cardFits = await card(phone).evaluate(node => {
    const box = node.getBoundingClientRect();
    const view = visualViewport;
    return box.left >= view.offsetLeft && box.top >= view.offsetTop &&
      box.right <= view.offsetLeft + view.width + 1 && box.bottom <= view.offsetTop + view.height + 1;
  });
  assert.ok(cardFits,'Guide card remains in the visible phone viewport after the planner opens.');
  await active(phone,'planner-return').tap();
  await active(phone,'opportunity-host').tap();
  await active(phone,'recruitment-search').waitFor();
  assert.match(await card(phone).innerText(), /CP-SAT/);
  const phoneMotion = await phone.evaluate(() => window.tourMotion);
  assert.ok(phoneMotion.reveals.some(({behavior}) => behavior === 'instant'),'Reduced-motion steps still bring controls into view.');
  assert.ok(phoneMotion.reveals.every(({behavior}) => behavior !== 'smooth'),'Reduced-motion steps skip animated scrolling.');
  assert.equal(phoneMotion.resets,0);
  assert.equal(phoneMotion.loaders,0);
  assert.deepEqual(errors,[]);
  console.log('Verified mobile and reduced-motion guidance, the planner transition, and the recovery explanation.');
} finally {
  await browser.close();
}

