// node --test tests/counterfactual-views.browser.js (local draft, no site or server)
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('@playwright/test');

const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'ledger-'));
const draft = path.join(dir, 'draft.html');
const settings = 'config/counterfactual_teaching_bundle_5911.json';
const render = (out, ...args) => execFileSync(process.env.PYTHON || 'python3',
  ['-I', '-c', 'import sys; sys.path.insert(0, sys.argv.pop(1)); ' +
    'from scripts.render_counterfactual_views import main; sys.exit(main())',
  path.resolve(__dirname, '..'), '--out', out, ...args]);
let browser;
before(async () => {
  render(draft);
  browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
});
after(async () => {
  await browser?.close();
  fs.rmSync(dir, { recursive: true, force: true });
});

async function open(t, file, width = 1280, colorScheme = 'light') {
  const page = await browser.newPage({ viewport: { width, height: 844 }, colorScheme });
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('request', (req) => errors.push(req.url()));
  t.after(async () => { if (!page.isClosed()) await page.close(); assert.deepEqual(errors, []); });
  await page.context().setOffline(true);
  await page.setContent(fs.readFileSync(file, 'utf8'));
  return page;
}

for (const width of [1280, 390]) {
  for (const theme of ['light', 'dark']) {
    test(`${width} × 844 ${theme}, linked controls and exact values`, async (t) => {
      const page = await open(t, draft, width, theme);
      const data = JSON.parse(await page.locator('#teaching-data').textContent());
      const dark = await page.evaluate(() => getComputedStyle(document.documentElement).colorScheme === 'dark');
      assert.equal(dark, theme === 'dark');
      const text = await page.locator('main').innerText();
      assert.match(text, /Instantaneous Ledger/);
      assert.match(text, /Matched Rollout/);
      assert.match(text, /Model-conditioned · Matched-input/);
      assert.match(text, /UpstreamDrift.*unavailable/);
      for (const term of ['resolved_contact', '0.025 s', '0.9 J', 'rad/s²', 'wall-free']) {
        assert.ok(text.includes(term), term);
      }
      const sliders = page.getByRole('slider');
      assert.equal(await sliders.count(), 2);
      await sliders.first().focus();
      await sliders.first().press('ArrowRight');
      assert.equal(await sliders.last().inputValue(), '1');
      await sliders.last().press('End');
      assert.equal(await sliders.first().inputValue(), '200');
      assert.match(await page.locator('#ledger').innerText(), /Frame 200 .*Post-Switch/);
      assert.equal(await page.locator('#rollout td').first().textContent(), String(data.trajectory.q.at(-1)[0]));
      await sliders.first().press('Home');
      assert.equal(await page.locator('#ledger td').first().textContent(), String(data.ledger.ledger_rows[0].ztcf[0]));
      assert.deepEqual(await page.locator('#rollout td').allTextContents(),
        ['0.3', '0', '1.5', '-0.4', '0', '0', '0', '0']);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      const ys = await sliders.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().y));
      assert.equal(ys[0] === ys[1], width === 1280);
    });
  }
}

test('nonzero frozen control and a switch within the rollout', async (t) => {
  const file = path.join(dir, 'frozen.html');
  const config = path.join(dir, 'settings.json');
  fs.writeFileSync(config, JSON.stringify({ ...JSON.parse(fs.readFileSync(settings)),
    q0_rad: [-1, 0], v0_rad_s: [0, 0], tau_Nm: [2, -1],
    contact_convention: 'frozen_reaction', switch_time_s: 0.005 }));
  render(file, '--settings', config);
  const page = await open(t, file);
  const slider = page.getByRole('slider').last();
  await slider.fill('39');
  assert.match(await page.locator('#ledger').innerText(), /Pre-Switch/);
  await slider.press('ArrowRight');
  assert.match(await page.locator('#ledger').innerText(), /frozen_reaction[\s\S]*Post-Switch/);
  assert.deepEqual((await page.locator('#rollout td').allTextContents()).slice(-4),
    ['2', '-1', '2', '-1']);
});

test('refuse the whole page before showing any data from a broken run', async (t) => {
  const html = fs.readFileSync(draft, 'utf8');
  const json = html.match(/<script id="teaching-data"[^>]*>(.*?)<\/script>/s)[1];
  for (const alter of [
    ({ ledger }) => { ledger.source_kind = 'upstreamdrift'; },
    ({ ledger }) => { ledger.ledger_rows.at(-1).power_residual_W = 1; },
    ({ ledger }) => { ledger.rollouts = {}; },
    ({ ledger }) => { ledger.additive_stacking_allowed = true; },
    ({ ledger }) => { ledger.claims_muscle_intent = true; },
    ({ trajectory }) => { trajectory.provenance.upstreamdrift_revision = 'a'.repeat(40); },
    ({ trajectory }) => { trajectory.provenance.command = 'unexpected'; },
    ({ trajectory }) => { trajectory.u_rollout.at(-1)[1] = 1; },
    ({ trajectory }) => { trajectory.x_ref_0[0] = 0; },
    ({ trajectory }) => { trajectory.q[1][1] = true; },
    ({ trajectory }) => { trajectory.t.pop(); },
  ]) {
    const payload = JSON.parse(json);
    alter(payload);
    const file = path.join(dir, 'bad.html');
    fs.writeFileSync(file, html.replace(json, () => JSON.stringify(payload)));
    const page = await open(t, file);
    assert.equal(await page.getByRole('alert').count(), 1);
    assert.equal(await page.locator('table, input, dd').count(), 0);
    await page.close();
  }
});
