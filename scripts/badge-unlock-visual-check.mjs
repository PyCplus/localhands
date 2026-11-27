import { spawn } from 'node:child_process';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUT_DIR = path.join(ROOT, '.data', 'badge-visual-qa');

function findBrowserExecutable() {
  const candidates = [
    process.env.BROWSER_EXEC,
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1228', 'chrome-win64', 'chrome.exe'),
  ].filter(Boolean);
  for (const exe of candidates) {
    if (fs.existsSync(exe)) return exe;
  }
  throw new Error('No Chromium/Chrome/Edge browser executable found.');
}

async function getFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.listen(0, '127.0.0.1', () => {
      const addr = srv.address();
      const port = typeof addr === 'object' && addr ? addr.port : 0;
      srv.close((err) => (err ? reject(err) : resolve(port)));
    });
    srv.on('error', reject);
  });
}

async function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function waitForHealth(baseUrl, timeoutMs = 25000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`${baseUrl}/v1/health`);
      if (res.ok) {
        const body = await res.json();
        if (body.status === 'ok' && body.schema_ready) return body;
      }
    } catch {
      // retry
    }
    await sleep(250);
  }
  throw new Error(`API server at ${baseUrl} did not become healthy in time.`);
}

async function waitForCdpTarget(cdpPort, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`http://127.0.0.1:${cdpPort}/json/list`);
      if (res.ok) {
        const targets = await res.json();
        const page = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
        if (page) return page;
      }
    } catch {
      // retry
    }
    await sleep(180);
  }
  throw new Error('Chromium DevTools target did not appear in time.');
}

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.handlers = new Map();
    this.ready = new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true });
      this.ws.addEventListener('error', reject, { once: true });
    });
    this.ws.addEventListener('message', (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id) {
        const entry = this.pending.get(msg.id);
        if (entry) {
          this.pending.delete(msg.id);
          if (msg.error) entry.reject(new Error(`${msg.error.message} (${msg.error.code})`));
          else entry.resolve(msg.result);
        }
      } else if (msg.method) {
        const set = this.handlers.get(msg.method);
        if (set) {
          for (const fn of set) fn(msg.params);
        }
      }
    });
  }

  on(method, fn) {
    if (!this.handlers.has(method)) this.handlers.set(method, new Set());
    this.handlers.get(method).add(fn);
  }

  async send(method, params = {}) {
    await this.ready;
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async eval(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res.exceptionDetails) {
      const desc =
        res.exceptionDetails.exception?.description ||
        res.exceptionDetails.text ||
        'JS evaluation error';
      throw new Error(desc);
    }
    return res.result?.value;
  }

  async waitFor(fnExpr, timeoutMs = 10000) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      const val = await this.eval(`Boolean(${fnExpr})`);
      if (val) return true;
      await sleep(90);
    }
    throw new Error(`Timed out waiting for: ${fnExpr}`);
  }

  async clickButton(text, selector = 'button') {
    await this.waitFor(
      `Array.from(document.querySelectorAll(${JSON.stringify(selector)})).find(b => !b.disabled && (b.textContent.replace(/\\s+/g,' ').trim() === ${JSON.stringify(text)} || b.textContent.replace(/\\s+/g,' ').trim().includes(${JSON.stringify(text)})))`,
    );
    const clicked = await this.eval(`(() => {
      const list = Array.from(document.querySelectorAll(${JSON.stringify(selector)})).filter(b => !b.disabled);
      const norm = (b) => b.textContent.replace(/\\s+/g,' ').trim();
      const btn = list.find(b => norm(b) === ${JSON.stringify(text)}) || list.find(b => norm(b).includes(${JSON.stringify(text)}));
      if (!btn) return false;
      btn.scrollIntoView({ block: 'center' });
      btn.click();
      return true;
    })()`);
    assert.ok(clicked, `Expected clickable button matching "${text}" (${selector})`);
  }

  async screenshot(filename) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'jpeg', quality: 88 });
    fs.writeFileSync(path.join(OUT_DIR, filename), Buffer.from(data, 'base64'));
  }

  async close() {
    this.ws.close();
  }
}

async function apiJson(baseUrl, cookieJar, method, apiPath, body) {
  const headers = { 'Content-Type': 'application/json' };
  if (cookieJar.cookie) headers.Cookie = cookieJar.cookie;
  const res = await fetch(`${baseUrl}/v1${apiPath}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const setCookie = res.headers.get('set-cookie');
  if (setCookie) {
    cookieJar.cookie = setCookie.split(';')[0];
  }
  const json = await res.json().catch(() => ({}));
  assert.ok(res.ok, `${method} ${apiPath} -> ${res.status}: ${JSON.stringify(json)}`);
  return json;
}

async function run() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  for (const file of fs.readdirSync(OUT_DIR)) {
    fs.unlinkSync(path.join(OUT_DIR, file));
  }

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lh-badge-qa-'));
  const dbPath = path.join(tmpDir, 'qa.db');
  const profileDir = path.join(tmpDir, 'chrome-profile');
  fs.mkdirSync(profileDir, { recursive: true });

  const apiPort = await getFreePort();
  const cdpPort = await getFreePort();
  const baseUrl = `http://127.0.0.1:${apiPort}`;
  const python = path.join(
    ROOT,
    'services/api/.venv',
    process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python',
  );
  const browserExec = findBrowserExecutable();

  let apiProc = null;
  let browserProc = null;
  let cdp = null;

  const consoleErrors = [];
  const pageExceptions = [];

  try {
    apiProc = spawn(
      python,
      ['-m', 'uvicorn', 'app.main:app', '--app-dir', path.join(ROOT, 'services/api'), '--host', '127.0.0.1', '--port', String(apiPort)],
      {
        cwd: ROOT,
        env: {
          ...process.env,
          DATABASE_URL: `sqlite:///${dbPath.replace(/\\/g, '/')}`,
          WEB_DIST: path.join(ROOT, 'apps/client/dist'),
          LOCALHANDS_HACKATHON_DEMO: '1',
          COOKIE_SECURE: 'false',
        },
        stdio: 'pipe',
      },
    );

    await waitForHealth(baseUrl);

    browserProc = spawn(
      browserExec,
      [
        '--headless=new',
        '--disable-gpu',
        '--no-sandbox',
        '--disable-dev-shm-usage',
        '--remote-allow-origins=*',
        `--user-data-dir=${profileDir}`,
        `--remote-debugging-port=${cdpPort}`,
        '--window-size=1440,900',
        'about:blank',
      ],
      { stdio: 'pipe' },
    );

    const target = await waitForCdpTarget(cdpPort);
    cdp = new CdpClient(target.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('DOM.enable');
    await cdp.send('Network.enable');

    cdp.on('Runtime.consoleAPICalled', (params) => {
      if (params.type === 'error') {
        const text = (params.args || []).map((a) => a.value || a.description || '').join(' ');
        // Ignore the intentional simulated 503 test log if browser prints one
        if (!text.includes('503')) consoleErrors.push(text);
      }
    });
    cdp.on('Runtime.exceptionThrown', (params) => {
      pageExceptions.push(params.exceptionDetails?.text || 'Uncaught exception');
    });

    const navigate = async (url) => {
      await cdp.send('Page.navigate', { url });
      await cdp.waitFor(`document.readyState === 'complete'`);
    };

    // 1. Capture representative states across all 6 tiers in Dev Preview Lab
    console.log('1. Testing all 6 tiers & visual stage captures via ?badge_lab=1 ...');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1440,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await navigate(`${baseUrl}/?badge_lab=1`);
    await cdp.waitFor(`document.querySelector('.lh-preview-lab')`);
    await cdp.screenshot('00-preview-lab.jpg');

    const tierCaptures = [
      { badgeId: 'first-step', title: 'First good step', tier: 'spark', buildupMs: 420, climaxMs: 960, settledWaitMs: 1450 },
      { badgeId: 'regular', title: 'Community regular', tier: 'steadfast', buildupMs: 850, climaxMs: 1480, settledWaitMs: 1850 },
      { badgeId: 'time-giver', title: 'Time well given', tier: 'catalyst', buildupMs: 1300, climaxMs: 2100, settledWaitMs: 2150 },
      { badgeId: 'community-builder', title: 'Community builder', tier: 'architect', buildupMs: 1750, climaxMs: 2800, settledWaitMs: 2450 },
      { badgeId: 'community-pillar', title: 'Community pillar', tier: 'beacon', buildupMs: 2300, climaxMs: 3520, settledWaitMs: 2700 },
      { badgeId: 'changemaker', title: 'Changemaker', tier: 'luminary', buildupMs: 2750, climaxMs: 4120, settledWaitMs: 3150 },
    ];

    for (const item of tierCaptures) {
      await cdp.clickButton(item.title);
      await cdp.clickButton('Play reveal');
      await cdp.waitFor(`document.querySelector('dialog.lh-award-dialog[open]')`);

      await sleep(item.buildupMs);
      await cdp.screenshot(`tier-${item.tier}-1-buildup.jpg`);

      await sleep(item.climaxMs - item.buildupMs);
      await cdp.screenshot(`tier-${item.tier}-2-climax.jpg`);

      await cdp.waitFor(`document.querySelector('.lh-award-scene[data-phase="settled"]')`, 10000);
      await sleep(220);
      await cdp.screenshot(`tier-${item.tier}-3-settled.jpg`);

      // Verify layout bounds at 1440x900
      const metrics = await cdp.eval(`(() => {
        const d = document.querySelector('dialog.lh-award-dialog');
        const medal = d.querySelector('.lh-award-medal').getBoundingClientRect();
        const h2 = d.querySelector('h2').getBoundingClientRect();
        const done = d.querySelector('.lh-award-done').getBoundingClientRect();
        const dr = d.getBoundingClientRect();
        return {
          full: Math.abs(dr.width - innerWidth) <= 1 && Math.abs(dr.height - innerHeight) <= 1,
          overlap: medal.right > h2.left && medal.left < h2.right && medal.bottom > h2.top && medal.top < h2.bottom,
          doneBottom: Math.round(done.bottom),
          innerHeight,
          overflow: d.scrollWidth > d.clientWidth + 1,
          tierAttr: d.querySelector('.lh-award-scene').getAttribute('data-tier'),
        };
      })()`);
      assert.ok(metrics.full, `Dialog not full viewport for ${item.tier}`);
      assert.ok(!metrics.overlap, `Medal overlaps title for ${item.tier}`);
      assert.ok(metrics.doneBottom <= metrics.innerHeight + 1, `Done button clipped for ${item.tier}`);
      assert.ok(!metrics.overflow, `Horizontal overflow detected for ${item.tier}`);
      assert.equal(metrics.tierAttr, item.tier);

      await cdp.clickButton('Done');
      await cdp.waitFor(`!document.querySelector('dialog.lh-award-dialog[open]')`);
    }

    // 2. Test 10x open/close memory leak / RAF cleanup inside Preview Lab
    console.log('2. Testing 10x cleanup & simultaneous 3-badge queue ...');
    await cdp.clickButton('Run 10× open/close cleanup test');
    await cdp.waitFor(`document.body.innerText.includes('after: 0')`);

    await cdp.clickButton('Test 3-badge queue');
    await cdp.waitFor(`document.querySelector('.lh-award-queue-pill')?.textContent.includes('1 of 3')`);
    await cdp.clickButton('Done');
    await cdp.waitFor(`document.querySelector('.lh-award-queue-pill')?.textContent.includes('2 of 3')`);
    await cdp.clickButton('Done');
    await cdp.waitFor(`document.querySelector('.lh-award-queue-pill')?.textContent.includes('3 of 3')`);
    await cdp.clickButton('Done');
    await cdp.waitFor(`!document.querySelector('dialog.lh-award-dialog[open]')`);
    await cdp.waitFor(`document.querySelector('.lh-preview-diagnostics strong')?.textContent === '0'`, 3000);
    const postQueueLoops = await cdp.eval(`document.querySelector('.lh-preview-diagnostics strong')?.textContent`);
    assert.equal(postQueueLoops, '0', 'Active RAF loops must return to 0 after dismissing queue');

    // 3. Responsive & Reduced-Motion Layout Verification (Tablet 768x1024, Mobile 390x844, Landscape 667x375, Small Reduced 320x568)
    console.log('3. Testing responsive viewports & reduced-motion accessibility ...');
    const viewports = [
      { name: 'tablet-768x1024', width: 768, height: 1024, mobile: true, motion: 'no-preference' },
      { name: 'mobile-390x844', width: 390, height: 844, mobile: true, motion: 'no-preference' },
      { name: 'landscape-667x375', width: 667, height: 375, mobile: true, motion: 'no-preference' },
      { name: 'reduced-320x568', width: 320, height: 568, mobile: true, motion: 'reduce' },
    ];
    for (const vp of viewports) {
      await cdp.send('Emulation.setDeviceMetricsOverride', {
        width: vp.width,
        height: vp.height,
        deviceScaleFactor: 1,
        mobile: vp.mobile,
      });
      await cdp.send('Emulation.setEmulatedMedia', {
        features: [{ name: 'prefers-reduced-motion', value: vp.motion }],
      });
      await navigate(`${baseUrl}/?badge_lab=1`);
      await cdp.waitFor(`document.querySelector('.lh-preview-lab')`);
      await cdp.clickButton('Changemaker');
      await cdp.clickButton('Play reveal');
      await cdp.waitFor(`document.querySelector('dialog.lh-award-dialog[open]')`);

      if (vp.motion === 'reduce') {
        await cdp.waitFor(`document.querySelector('.lh-award-scene.is-reduced[data-phase="settled"]')`);
        const skipCount = await cdp.eval(`Array.from(document.querySelectorAll('dialog button')).filter(b => b.textContent.includes('Skip animation')).length`);
        assert.equal(skipCount, 0, 'Skip animation should be hidden under prefers-reduced-motion');
      } else {
        await cdp.waitFor(`document.querySelector('.lh-award-scene[data-phase="settled"]')`);
      }

      await sleep(140);
      await cdp.screenshot(`responsive-${vp.name}.jpg`);

      const vpMetrics = await cdp.eval(`(() => {
        const d = document.querySelector('dialog.lh-award-dialog');
        const medal = d.querySelector('.lh-award-medal').getBoundingClientRect();
        const h2 = d.querySelector('h2').getBoundingClientRect();
        const done = d.querySelector('.lh-award-done').getBoundingClientRect();
        const dr = d.getBoundingClientRect();
        return {
          full: Math.abs(dr.width - innerWidth) <= 1 && Math.abs(dr.height - innerHeight) <= 1,
          overlap: medal.right > h2.left && medal.left < h2.right && medal.bottom > h2.top && medal.top < h2.bottom,
          doneBottom: Math.round(done.bottom),
          innerHeight,
          overflow: d.scrollWidth > d.clientWidth + 1,
        };
      })()`);
      assert.ok(vpMetrics.full, `Not full viewport at ${vp.name}`);
      assert.ok(!vpMetrics.overlap, `Overlap at ${vp.name}: ${JSON.stringify(vpMetrics)}`);
      assert.ok(vpMetrics.doneBottom <= vpMetrics.innerHeight + 1, `Done clipped at ${vp.name}: ${JSON.stringify(vpMetrics)}`);
      assert.ok(!vpMetrics.overflow, `Overflow at ${vp.name}`);

      await cdp.clickButton('Done');
      await cdp.waitFor(`!document.querySelector('dialog.lh-award-dialog[open]')`);
    }

    // Restore desktop viewport + normal motion for real user flow test
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1440,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await cdp.send('Emulation.setEmulatedMedia', {
      features: [{ name: 'prefers-reduced-motion', value: 'no-preference' }],
    });

    // 4. Real Backend Multi-Badge Unlock, Replay, 503 Retry, Persistence & Gallery Replay
    console.log('4. Testing real backend simultaneous unlock (2 badges), 503 retry, reload persistence & Impact gallery replay ...');
    const orgCookies = {};
    const volCookies = {};
    const stamp = Date.now();
    await apiJson(baseUrl, orgCookies, 'POST', '/auth/register', {
      name: 'Organizer QA',
      email: `org${stamp}@test.invalid`,
      password: `LongPassword_${stamp}`,
    });
    await apiJson(baseUrl, volCookies, 'POST', '/auth/register', {
      name: 'Volunteer QA',
      email: `vol${stamp}@test.invalid`,
      password: `LongPassword_${stamp}`,
    });
    await apiJson(baseUrl, volCookies, 'POST', '/profile', { onboarding_completed: true });

    const projectA = await apiJson(baseUrl, orgCookies, 'POST', '/community', {
      title: 'Neighborhood Weekend Workshop',
      goal: 'Coordinate a morning community repair and pantry sorting effort for local families.',
      category: 'Neighborhood',
      visibility: 'public',
      help_request: false,
      starts_at: new Date(stamp - 3600000).toISOString(),
      ends_at: new Date(stamp + 3600000).toISOString(),
      location: { city: 'Claremont', region: 'California', country: 'United States' },
      roles: [{ id: 'crew', title: 'Workshop crew', description: 'Coordinate community intake.', slots: 1, minutes: 30, skills: [] }],
      supplies: [],
    });
    const commA = `/projects/${projectA.id}/community`;
    const volA = await apiJson(baseUrl, volCookies, 'GET', commA);
    await apiJson(baseUrl, volCookies, 'POST', commA, {
      revision: volA.revision,
      action: 'request_role',
      data: { role_id: 'crew' },
    });
    const afterReqA = await apiJson(baseUrl, orgCookies, 'GET', commA);
    const signupA = (afterReqA.host?.role_signups || afterReqA.role_signups || [])[0].id;
    await apiJson(baseUrl, orgCookies, 'POST', commA, { revision: afterReqA.revision, action: 'confirm_role', data: { signup_id: signupA } });
    const afterConfA = await apiJson(baseUrl, orgCookies, 'GET', commA);
    await apiJson(baseUrl, orgCookies, 'POST', commA, { revision: afterConfA.revision, action: 'attendance', data: { signup_id: signupA, minutes: 30 } });

    const projectB = await apiJson(baseUrl, orgCookies, 'POST', '/community', {
      title: 'Neighborhood Pantry Delivery',
      goal: 'Help carry pantry boxes from the community entrance to the intake tables.',
      category: 'Food & essentials',
      visibility: 'public',
      help_request: true,
      starts_at: new Date(stamp - 3600000).toISOString(),
      ends_at: new Date(stamp + 3600000).toISOString(),
      location: { city: 'Claremont', region: 'California', country: 'United States' },
      roles: [{ id: 'crew', title: 'Pantry crew', description: 'Carry pantry boxes.', slots: 1, minutes: 30, skills: [] }],
      supplies: [],
    });
    const commB = `/projects/${projectB.id}/community`;
    const volB = await apiJson(baseUrl, volCookies, 'GET', commB);
    await apiJson(baseUrl, volCookies, 'POST', commB, {
      revision: volB.revision,
      action: 'request_role',
      data: { role_id: 'crew' },
    });
    const afterReqB = await apiJson(baseUrl, orgCookies, 'GET', commB);
    const signupB = (afterReqB.host?.role_signups || afterReqB.role_signups || [])[0].id;
    await apiJson(baseUrl, orgCookies, 'POST', commB, { revision: afterReqB.revision, action: 'confirm_role', data: { signup_id: signupB } });
    const afterConfB = await apiJson(baseUrl, orgCookies, 'GET', commB);
    await apiJson(baseUrl, orgCookies, 'POST', commB, { revision: afterConfB.revision, action: 'attendance', data: { signup_id: signupB, minutes: 30 } });
    const afterAttB = await apiJson(baseUrl, orgCookies, 'GET', commB);
    await apiJson(baseUrl, orgCookies, 'POST', commB, { revision: afterAttB.revision, action: 'finish_help', data: {} });

    const impactBefore = await apiJson(baseUrl, volCookies, 'GET', '/impact');
    assert.equal(impactBefore.awards.length, 2, `Expected 2 simultaneous awards, got ${JSON.stringify(impactBefore.awards)}`);

    // Set browser session cookie for Volunteer QA
    const [cookieName, cookieVal] = volCookies.cookie.split('=');
    await cdp.send('Network.setCookie', {
      name: cookieName,
      value: cookieVal,
      url: baseUrl,
      path: '/',
    });

    await navigate(`${baseUrl}/`);
    await cdp.waitFor(`document.querySelector('dialog.lh-award-dialog[open]')`, 12000);
    await cdp.waitFor(`document.querySelector('.lh-award-queue-pill')?.textContent.includes('1 of 2')`);
    await sleep(120);
    await cdp.waitFor(`document.querySelector('.lh-award-scene[data-phase="settled"]')`, 8000);

    // Replay must NOT mark unseen badge as seen
    const stillTwo = await apiJson(baseUrl, volCookies, 'GET', '/impact');
    assert.equal(stillTwo.awards.length, 2, 'Replay must not clear unseen awards');

    // Intercept first /seen request with 503 to verify error recovery & persistence
    await cdp.send('Fetch.enable', {
      patterns: [{ urlPattern: '*seen*', requestStage: 'Request' }],
    });
    let interceptedOnce = false;
    cdp.on('Fetch.requestPaused', async (ev) => {
      try {
        if (!interceptedOnce && ev.request.method === 'POST') {
          interceptedOnce = true;
          await cdp.send('Fetch.fulfillRequest', {
            requestId: ev.requestId,
            responseCode: 503,
            responsePhrase: 'Service Unavailable',
            responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
            body: Buffer.from(JSON.stringify({ detail: 'Temporary server hiccup. Please try again.' })).toString('base64'),
          });
        } else {
          await cdp.send('Fetch.continueRequest', { requestId: ev.requestId });
        }
      } catch (err) {
        console.error('Fetch intercept error:', err);
      }
    });

    await cdp.clickButton('Done', 'dialog.lh-award-dialog button');
    await cdp.waitFor(`document.querySelector('dialog.lh-award-dialog [role="alert"]')?.textContent.includes('Temporary server hiccup')`);
    const after503 = await apiJson(baseUrl, volCookies, 'GET', '/impact');
    assert.equal(after503.awards.length, 2);

    // Retry succeeds and advances to 2 of 2
    await cdp.clickButton('Done', 'dialog.lh-award-dialog button');
    await cdp.waitFor(`document.querySelector('.lh-award-queue-pill')?.textContent.includes('2 of 2')`);
    await cdp.clickButton('Done');
    await cdp.waitFor(`!document.querySelector('dialog.lh-award-dialog[open]')`);
    await cdp.send('Fetch.disable');

    const afterAck = await apiJson(baseUrl, volCookies, 'GET', '/impact');
    assert.equal(afterAck.awards.length, 0, 'All awards should now be acknowledged');

    // Reload and verify zero duplicate reveal popups
    await navigate(`${baseUrl}/?page=impact`);
    await cdp.waitFor(`document.querySelector('.rg-badge-grid')`);
    await sleep(600);
    const reopenedCount = await cdp.eval(`document.querySelectorAll('dialog.lh-award-dialog[open]').length`);
    assert.equal(reopenedCount, 0, 'Seen badges must not re-open automatically on reload');

    await cdp.eval(`document.querySelector('.rg-badge-grid')?.scrollIntoView({ block: 'start' })`);
    await sleep(200);
    await cdp.screenshot('impact-badge-gallery.jpg');

    // Test gallery Replay reveal button
    await cdp.clickButton('Replay reveal');
    await cdp.waitFor(`document.querySelector('dialog.lh-award-dialog[open]')`);
    await cdp.waitFor(`document.querySelector('.lh-award-scene[data-mode="replay"]')`);
    await cdp.clickButton('Done');
    await cdp.waitFor(`!document.querySelector('dialog.lh-award-dialog[open]')`);

    await navigate(baseUrl+'/?page=badges');
    await cdp.waitFor("document.querySelector('.lh-catalog-card[data-earned=true]')");
    const catalogLock = await cdp.eval(`(() => {
      const icon = document.querySelector('.lh-catalog-card[data-earned=false] .lh-badge-lock');
      const style = getComputedStyle(icon);
      return { background: style.backgroundColor, image: style.backgroundImage, opacity: Number(style.opacity) };
    })()`);
    assert.equal(catalogLock.background, 'rgba(0, 0, 0, 0)');
    assert.equal(catalogLock.image, 'none');
    assert.ok(catalogLock.opacity > 0 && catalogLock.opacity < 1);
    for (const earned of [true,false]) {
      await cdp.eval("document.querySelector('.lh-catalog-card[data-earned="+earned+"]').click()");
      await cdp.waitFor("document.querySelector('.lh-award-scene[data-revealed=true]')");
      assert.equal(await cdp.eval("document.querySelectorAll('dialog[open] button').length"),1);
      assert.equal(await cdp.eval("Boolean(document.querySelector('.lh-locked-seal'))"),!earned);
      if (!earned) {
        const lock = await cdp.eval(`(() => {
          const style = getComputedStyle(document.querySelector('.lh-locked-seal .lh-badge-lock'));
          return { background: style.backgroundColor, image: style.backgroundImage, radius: style.borderRadius };
        })()`);
        assert.deepEqual(lock, { background: 'rgba(0, 0, 0, 0)', image: 'none', radius: '0px' });
      }
      await cdp.clickButton('Done','dialog button');
    }
    const finalImpact = await apiJson(baseUrl, volCookies, 'GET', '/impact');
    assert.equal(finalImpact.awards.length, 0);

    assert.deepEqual(consoleErrors, [], `Console errors occurred: ${JSON.stringify(consoleErrors)}`);
    assert.deepEqual(pageExceptions, [], `Page exceptions occurred: ${JSON.stringify(pageExceptions)}`);

    console.log('ALL BADGE UNLOCK VISUAL & FUNCTIONAL CHECKS PASSED!');
    console.log(`Screenshots saved under: ${OUT_DIR}`);
  } finally {
    if (cdp) await cdp.close().catch(() => {});
    if (browserProc && !browserProc.killed) browserProc.kill('SIGKILL');
    if (apiProc && !apiProc.killed) apiProc.kill('SIGKILL');
    await sleep(300);
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

run().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
