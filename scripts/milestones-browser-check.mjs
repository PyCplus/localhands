import {createRequire} from 'node:module';
import {execFileSync, spawn} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import process from 'node:process';
import {fileURLToPath} from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(import.meta.url);

function loadPlaywright() {
  const candidates = [process.env.PLAYWRIGHT_MODULE, 'playwright-core', 'playwright'].filter(Boolean);
  for (const mod of candidates) {
    try {
      return require(mod);
    } catch {
      // Try next module candidate.
    }
  }
  throw new Error(
    'Playwright runtime not found. Set PLAYWRIGHT_MODULE=/path/to/playwright-core or install playwright-core outside the repo to execute headless checks.',
  );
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
      // Retry until ready.
    }
    await new Promise(resolve => setTimeout(resolve, 400));
  }
  throw new Error(`Timed out waiting for ${baseUrl}/v1/health`);
}

function assert(condition, message) {
  if (!condition) {
    throw new Error(`Assertion failed: ${message}`);
  }
}

async function startIsolatedServer(port) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'localhands-m2-m3-'));
  const dbPath = path.join(tmpDir, 'preview.sqlite3').replace(/\\/g, '/');
  const child = spawn(
    'uv',
    ['run', 'python', '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(port)],
    {
      cwd: path.join(ROOT, 'services', 'api'),
      env: {
        ...process.env,
        AUTH_MODE: 'local',
        LOCALHANDS_HACKATHON_DEMO: '1',
        DATABASE_URL: `sqlite:///${dbPath}`,
        WEB_DIST: path.join(ROOT, 'apps', 'client', 'dist'),
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    },
  );
  const logs = [];
  child.stdout?.on('data', chunk => logs.push(String(chunk)));
  child.stderr?.on('data', chunk => logs.push(String(chunk)));
  try {
    await waitForHealth(`http://127.0.0.1:${port}`);
  } catch (err) {
    child.kill();
    throw new Error(`${err.message}\nServer logs:\n${logs.join('')}`);
  }
  return {
    baseUrl: `http://127.0.0.1:${port}`,
    async close() {
      if (child.exitCode === null) {
        const exited = new Promise(resolve => child.once('exit', resolve));
        if (process.platform === 'win32' && child.pid) {
          try {
            execFileSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], {stdio: 'ignore'});
          } catch {
            child.kill();
          }
        } else {
          child.kill();
        }
        await Promise.race([exited, new Promise(resolve => setTimeout(resolve, 1500))]);
      }
      child.stdout?.destroy();
      child.stderr?.destroy();
      child.unref();
      try {
        fs.rmSync(tmpDir, {recursive: true, force: true, maxRetries: 10, retryDelay: 200});
      } catch {
        // Best-effort cleanup on Windows temp dir locks.
      }
    },
  };
}

async function openSandboxAndStart(page, baseUrl) {
  await page.goto(`${baseUrl}/?sandbox=1`, {waitUntil: 'networkidle'});
  const enterButton = page.getByRole('button', {name: /Enter the sandbox/i});
  await enterButton.waitFor({state: 'visible', timeout: 15000});
  await enterButton.click();
  const demoButton = page.getByRole('button', {name: /SANDBOX DEMO/i});
  await demoButton.waitFor({state: 'visible', timeout: 15000});
  return demoButton;
}

async function main() {
  const {chromium} = loadPlaywright();
  const managed = process.env.BASE_URL ? null : await startIsolatedServer(8016);
  const baseUrl = process.env.BASE_URL || managed.baseUrl;
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.PLAYWRIGHT_EXECUTABLE_PATH || undefined,
  });

  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 860}});
    const page = await context.newPage();
    const runtimeErrors = [];
    page.on('pageerror', err => runtimeErrors.push(`pageerror: ${err.message}`));
    page.on('response', res => {
      if (res.status() >= 400 && !res.url().endsWith('/v1/me')) {
        runtimeErrors.push(`http ${res.status()}: ${res.url()}`);
      }
    });
    page.on('console', msg => {
      if (msg.type() === 'error') {
        const txt = msg.text();
        if (txt.includes('ERR_NAME_NOT_RESOLVED') || txt.includes('401 (Unauthorized)')) return;
        runtimeErrors.push(`console.error: ${txt}`);
      }
    });

    // Track /mission-control requests to verify shared readiness cache across Overview & Mission Control tabs.
    let missionControlHits = 0;
    page.on('request', req => {
      if (req.url().includes('/mission-control')) missionControlHits += 1;
    });

    const demoBtn = await openSandboxAndStart(page, baseUrl);
    await demoBtn.click();
    await page.getByRole('button', {name: /Open the connected campaign/i}).click();

    // Verify Overview / CampaignBrief renders readiness strip and ways to help.
    const overviewTab = page.getByRole('tab', {name: /Overview/i});
    await overviewTab.click();
    await page.getByLabel(/Campaign readiness summary/i).waitFor({state: 'visible', timeout: 10000});
    await page.getByLabel('Ways you can help').waitFor({state: 'visible', timeout: 10000});

    // Keyboard tab navigation check on detail nav.
    await overviewTab.focus();
    await page.keyboard.press('ArrowRight');
    const hitsBeforeSwitch = missionControlHits;
    await page.getByRole('tab', {name: /Mission Control/i}).click();
    await page.getByRole('button', {name: 'Refresh readiness'}).waitFor({state: 'visible', timeout: 10000});
    await overviewTab.click();
    assert(
      missionControlHits <= hitsBeforeSwitch + 1,
      `Expected shared readiness cache across Overview/Mission Control tabs, saw delta ${missionControlHits - hitsBeforeSwitch}`,
    );

    // Receipt check from combined donation campaign.
    await page.getByRole('button', {name: /SANDBOX DEMO/i}).click();
    await page.getByRole('button', {name: /Try a combined donation/i}).click();
    const offerBtn = page.getByRole('button', {name: /Offer these items together/i});
    if (await offerBtn.isVisible().catch(() => false)) {
      await offerBtn.click();
      await page.locator('.lh-receipt-banner').waitFor({state: 'visible', timeout: 10000});
    }

    // Mobile width check for M2 Overview.
    await page.setViewportSize({width: 390, height: 844});
    const m2Overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert(m2Overflow <= 0, `M2 390px horizontal overflow detected: ${m2Overflow}px`);

    // M3 Recovery Rehearsal workflow.
    await page.setViewportSize({width: 1280, height: 860});
    await page.getByRole('button', {name: /SANDBOX DEMO/i}).click();
    await page.getByRole('button', {name: /Open recovery rehearsal/i}).click();
    await page.getByRole('heading', {name: /Community repair & garden workday/i}).waitFor({timeout: 10000});

    await page.getByRole('button', {name: /SANDBOX DEMO/i}).click();
    await page.getByRole('button', {name: /Simulate specialist cancellation/i}).click();
    await page.getByRole('region', {name: /Disruption categories/i}).waitFor({state: 'visible', timeout: 10000});

    const pageText = await page.locator('main').innerText();
    assert(pageText.includes('Nora Reed'), 'Expected preserved volunteer Nora Reed in recovery view');
    assert(!pageText.includes('Jo Garcia'), 'Privacy leak: schedule-conflicted neighbor Jo Garcia name appeared');
    assert(pageText.includes('Bilingual neighborhood guide'), 'Expected unfilled role Bilingual neighborhood guide');

    // Invite first candidate, let invitee decline, verify exclusion.
    const askFirst = page.getByRole('button', {name: /Ask .+ to help/i}).first();
    await askFirst.click();
    await page.getByRole('button', {name: /Send invitation/i}).click();
    await page.getByRole('button', {name: /SANDBOX DEMO/i}).click();
    await page.getByRole('button', {name: /Let invited volunteer decline/i}).click();
    await page.getByRole('heading', {name: /Excluded from automatic reinvitation/i}).waitFor({timeout: 10000});

    // Trigger revision change via Hosting panel announcement -> verify stale alert blocks stale invites until recalculate.
    await page.getByRole('tab', {name: /Hosting panel/i}).click();
    await page.locator('input[name="subject"]').fill('Tool shed update');
    await page.locator('textarea[name="body"]').fill('Bring work gloves near the north shed gate.');
    await page.getByRole('button', {name: /Send announcement/i}).click();
    await page.getByRole('tab', {name: /Mission Control/i}).click();
    await page.getByText(/Stale proposal:/i).waitFor({state: 'visible', timeout: 10000});
    const staleAskBtn = page.getByRole('button', {name: /Ask .+ to help/i}).first();
    assert(await staleAskBtn.isDisabled(), 'Expected invite button to be disabled while recovery run is stale');
    const recalcBtn = page.getByRole('button', {name: /Recalculate recovery matches/i});
    await recalcBtn.click();
    await page.waitForFunction(
      () => {
        const btn = Array.from(document.querySelectorAll('button')).find(b =>
          /Ask .+ to help/i.test(b.textContent || ''),
        );
        return Boolean(btn && !btn.disabled);
      },
      {timeout: 10000},
    );

    // Invite alternate and accept.
    const askNext = page.getByRole('button', {name: /Ask .+ to help/i}).first();
    await askNext.click();
    await page.getByRole('button', {name: /Send invitation/i}).click();
    await page.getByRole('button', {name: /SANDBOX DEMO/i}).click();
    await page.getByRole('button', {name: /Let invited volunteer accept/i}).click();

    // Mobile 390x844 check on M3 Recovery view.
    await page.setViewportSize({width: 390, height: 844});
    const m3Overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert(m3Overflow <= 0, `M3 390px horizontal overflow detected: ${m3Overflow}px`);
    assert(runtimeErrors.length === 0, `Runtime/console errors: ${runtimeErrors.join('; ')}`);

    console.log(JSON.stringify({status: 'pass', m2Overflow, m3Overflow, missionControlHits}));
  } finally {
    await browser.close();
    if (managed) await managed.close();
  }
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
