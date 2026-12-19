'use strict';
// Page checks for WC-003, WC-010, WC-011, WC-012 and the sentence half of WC-001.
// Run: node --test test/pages.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const read = (f) => fs.readFileSync(path.join(root, f), 'utf8');
const home = read('index.html');
const priv = read('privacy.html');

test('WC-001 home page states the personal-app sentence', () => {
  assert.match(home, /A personal Apple Watch app that shows and edits its owner's own Google Calendar\./);
  assert.match(home, /not sold, listed in any store or offered to anyone else/);
});
test('WC-003 home page links to privacy.html and the target exists', () => {
  assert.match(home, /<a [^>]*href="privacy\.html"/);
  assert.ok(fs.existsSync(path.join(root, 'privacy.html')));
});
test('WC-010 privacy page links back to index.html and the target exists', () => {
  assert.match(priv, /<a [^>]*href="index\.html"/);
  assert.ok(fs.existsSync(path.join(root, 'index.html')));
});
test('WC-011 no email-shaped text on any page', () => {
  for (const s of [home, priv]) assert.ok(!/[\w.+-]+@[\w-]+\.[\w.]+/.test(s));
});

// contrast helpers
const lum = (hex) => {
  const c = hex.replace('#', '').match(/../g).map((h) => parseInt(h, 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('WC-012 both pages declare viewport, light and dark colours, all pairs AA (4.5:1)', () => {
  for (const s of [home, priv]) {
    assert.match(s, /name="viewport" content="width=device-width,initial-scale=1"/);
    assert.match(s, /prefers-color-scheme:dark/);
  }
  const pairs = { light_text: ['#222222', '#ffffff'], dark_text: ['#dddddd', '#111111'], light_link: ['#0b57d0', '#ffffff'], dark_link: ['#8ab4f8', '#111111'] };
  for (const [k, [fg, bg]] of Object.entries(pairs)) {
    assert.ok(ratio(fg, bg) >= 4.5, k + ' contrast ' + ratio(fg, bg));
    for (const s of [home, priv]) assert.ok(s.toLowerCase().includes(fg) || s.toLowerCase().includes('#' + fg[1] + fg[3] + fg[5]), k + ' colour not used in page: ' + fg);
  }
});

test('WC-012 rendered at 360px wide, light and dark: no horizontal scroll, links >= 44px', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'wc-pw-'));
  const script = `
    const { chromium } = require('${require.resolve('playwright').replace(/\\/g, '/')}');
    (async () => {
      const b = await chromium.launch();
      const out = [];
      for (const scheme of ['light', 'dark']) for (const f of ['index', 'privacy']) {
        const p = await b.newPage({ viewport: { width: 360, height: 640 }, colorScheme: scheme, deviceScaleFactor: 1 });
        await p.goto('file://${root}/' + f + '.html');
        const r = await p.evaluate(() => ({
          overflow: document.documentElement.scrollWidth > window.innerWidth,
          links: [...document.querySelectorAll('a')].map((a) => { const r = a.getBoundingClientRect(); return [r.width, r.height]; }),
          bg: getComputedStyle(document.body).backgroundColor
        }));
        await p.screenshot({ path: process.env.SHOTS ? process.env.SHOTS + '/' + f + '-' + scheme + '.png' : '${tmp}/' + f + '-' + scheme + '.png' });
        out.push({ f, scheme, ...r });
      }
      await b.close();
      console.log(JSON.stringify(out));
    })();`;
  const env = { PLAYWRIGHT_BROWSERS_PATH: process.env.PLAYWRIGHT_BROWSERS_PATH || '/opt/pw-browsers', HOME: tmp, TMPDIR: tmp, PATH: process.env.PATH, NODE_PATH: process.env.NODE_PATH || '', ...(process.env.SHOTS ? { SHOTS: process.env.SHOTS } : {}) };
  const r = spawnSync(process.execPath, ['-e', script], { cwd: tmp, env, encoding: 'utf8' });
  assert.strictEqual(r.status, 0, r.stderr);
  for (const x of JSON.parse(r.stdout)) {
    assert.ok(!x.overflow, 'horizontal scroll ' + x.f + ' ' + x.scheme);
    for (const [w, h] of x.links) assert.ok(h >= 44 && w >= 44, `target ${w}x${h} on ${x.f} ${x.scheme}`);
    assert.strictEqual(x.bg, x.scheme === 'dark' ? 'rgb(17, 17, 17)' : 'rgb(255, 255, 255)');
  }
});
