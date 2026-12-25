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
  assert.match(home, /<h1>Watches Calendar for Apple Watch<\/h1>/);
  assert.match(home, /A personal app that shows and edits its owner's own Google Calendar\./);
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


const css = read('site.css');
const rootBlock = (re) => { const m = css.match(re); assert.ok(m, 'token block missing: ' + re); return m[1]; };
const tokens = (block) => Object.fromEntries([...block.matchAll(/--([a-z-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)].map((m) => [m[1], m[2]]));
const light = tokens(rootBlock(/:root\s*\{([^}]*)\}/));
const dark = tokens(rootBlock(/@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root\s*\{([^}]*)\}/));

const lum = (hex) => {
  const c = hex.replace('#', '').match(/../g).map((h) => parseInt(h, 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('WC-012 one token set: bg, surface, text, muted, accent in light and dark, dark has its own surface and accent', () => {
  for (const set of [light, dark]) for (const k of ['bg', 'surface', 'text', 'muted', 'accent', 'accent-ink', 'line', 'bezel', 'rim', 'screen']) assert.ok(set[k], 'token missing: ' + k);
  assert.notStrictEqual(light.surface, dark.surface);
  assert.notStrictEqual(light['accent-ink'], dark['accent-ink']);
  assert.notStrictEqual(dark['accent-ink'], '#8ab4f8', 'dark accent must not be the browser-default blue');
  assert.match(css, /color-scheme:\s*light dark/);
  for (const s of [home, priv]) assert.match(s, /<meta name="color-scheme" content="light dark">/);
});

test('WC-012 tokens only: no colour literal outside the two token blocks, pages carry no inline colour or style', () => {
  const outside = css.replace(/:root\s*\{[^}]*\}/g, '').replace(/@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*\}/g, '');
  assert.ok(!/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/.test(outside), 'colour literal outside tokens');
  for (const s of [home, priv]) {
    assert.ok(!/<style/i.test(s), 'inline <style>');
    assert.ok(!/ style="/i.test(s), 'inline style attribute');
    assert.ok(!/#[0-9a-fA-F]{6}\b/.test(s.replace(/<!--[\s\S]*?-->/g, '')), 'colour literal in markup');
    assert.match(s, /<link rel="stylesheet" href="site\.css">/);
  }
});

test('WC-012 AA contrast (4.5:1) for text, muted and link ink on bg and surface, light and dark', () => {
  for (const [name, set] of [['light', light], ['dark', dark]]) for (const fg of ['text', 'muted', 'accent-ink']) for (const bg of ['bg', 'surface']) {
    assert.ok(ratio(set[fg], set[bg]) >= 4.5, `${name} ${fg} on ${bg}: ${ratio(set[fg], set[bg]).toFixed(2)}`);
  }
  for (const [name, set] of [['light', light], ['dark', dark]]) assert.ok(ratio(set.accent, set.bg) >= 3, name + ' accent (non-text, 3:1) on bg');
});

test('WC-012 designed links: custom underline, hover, focus ring, padding-based 44px target, no line-height hack', () => {
  const a = css.match(/(^|\n)a\s*\{([^}]*)\}/);
  assert.ok(a, 'no a rule');
  assert.match(a[2], /color:\s*var\(--accent-ink\)/);
  assert.match(a[2], /text-decoration-color:/);
  assert.match(a[2], /text-underline-offset:/);
  assert.match(a[2], /min-height:\s*44px/);
  assert.match(css, /a:hover\s*\{/);
  assert.match(css, /a:focus-visible\s*\{[^}]*outline:/);
  assert.ok(!/line-height:\s*44px/.test(css));
});

test('WC-012 shared header with home wordmark, shared footer with Privacy, illustration and hero on the home page', () => {
  for (const s of [home, priv]) {
    assert.match(s, /<header class="site">[\s\S]*<a [^>]*href="index\.html"[^>]*>[\s\S]*Watches Calendar[\s\S]*<\/header>/);
    assert.match(s, /<footer class="site">[\s\S]*<a [^>]*href="privacy\.html"[^>]*>Privacy policy<\/a>[\s\S]*<\/footer>/);
    assert.ok((s.match(/<nav/g) || []).length <= 1, 'one nav layer');
    assert.ok(!/[\u2190-\u21ff\u2600-\u27bf\u{1f300}-\u{1faff}]/u.test(s), 'no glyph icons');
  }
  assert.match(home, /<svg[^>]*class="watch"[^>]*aria-hidden="true"/);
  assert.match(home, /class="hero card"/);
  assert.match(home, /<h1>Watches Calendar for Apple Watch<\/h1>/);
  assert.match(home, /<p class="lead">A personal app that shows and edits its owner's own Google Calendar\.<\/p>/);
});


test('WC-012 the mark is the app icon in both themes: fixed white-on-#4285F4 tokens, not redefined for dark', () => {
  assert.strictEqual(light['mark-bg'], '#4285f4');
  assert.strictEqual(light['mark-fg'], '#ffffff');
  assert.strictEqual(dark['mark-bg'], undefined, 'mark-bg must not change in dark');
  assert.strictEqual(dark['mark-fg'], undefined, 'mark-fg must not change in dark');
  const m = css.match(/\.mark-bg[^}]*\}[\s\S]*?\.mark-cell[^}]*\}/)[0];
  assert.ok(!/var\(--(surface|accent|bg|text)\)/.test(m), 'mark uses theme tokens');
});
test('WC-012 watch illustration: rim >= 3:1 on the card, lit screen differs from the card, in light and dark', () => {
  for (const [n, set] of [['light', light], ['dark', dark]]) {
    assert.ok(ratio(set.rim, set.surface) >= 3, `${n} rim on card ${ratio(set.rim, set.surface).toFixed(2)}`);
    assert.notStrictEqual(set.screen, set.surface, n + ' screen equals card');
    assert.ok(ratio(set.screen, set.bezel) >= 1.5, n + ' screen against case');
    assert.ok(ratio(set.text, set.screen) >= 4.5, n + ' text on screen');
  }
});
test('WC-012 privacy copy (parenthetical is one unbreakable unit): contact is a GitHub issues link (no email), scope titles short, bullets are accent rules not squares, Limited Use is a note', () => {
  assert.match(priv, /<a [^>]*href="https:\/\/github\.com\/orhanar\/watches-calendar\/issues"[^>]*>open an issue on GitHub<\/a>/);
  assert.ok(!/Google sign-in screen of the app/.test(priv), 'contact must not point at app UI');
  for (const t of ["Your calendar events (read and write)", "The list of your calendars (read only)", "Your calendar's time zone (read only)"]) assert.ok(priv.replace(/<span[^>]*>|<\/span>/g, '').includes('<b>' + t + '</b>'), t);
  assert.ok(!/::before/.test(css), 'no pseudo-element bullets');
  assert.ok(!/border-left:\s*4px/.test(css), 'bar must not follow the corner curve');
  assert.match(css, /\.scopes li \{[^}]*linear-gradient\(var\(--accent\), var\(--accent\)\)[^}]*no-repeat/);
  assert.ok(!/\.scopes li \{ \}/.test(css) && !/margin-bottom:\s*-10px/.test(css), 'no empty rule, no negative-margin hack');
  assert.match(priv, /<p class="note">Use of information received from Google APIs/);
  assert.match(css, /\.access\s*\{[^}]*white-space:\s*nowrap/);
  assert.match(css, /\.prose\s*\{[^}]*max-width:\s*42rem/);
  assert.match(css, /a\[aria-current="page"\]\s*\{[^}]*font-weight:\s*700/);
});

test('WC-012 round 3 (home): short h1, lead, strap token 1.7-2.2:1, distinct rim, small watch on phones, SVG favicon from the mark', () => {
  for (const [n, set] of [['light', light], ['dark', dark]]) {
    assert.ok(set.strap, n + ' strap token');
    const q = ratio(set.strap, set.surface); assert.ok(q >= 1.7 && q <= 2.2, `${n} strap ${q.toFixed(2)}`);
  }
  assert.notStrictEqual(light.rim, light.bezel, 'light rim equals bezel');
  assert.match(css, /\.w-strap\s*\{[^}]*var\(--strap\)/);
  assert.match(css, /\.watch\s*\{[^}]*max-width:\s*160px/);
  for (const s of [home, priv]) assert.match(s, /<link rel="icon" type="image\/svg\+xml" href="favicon\.svg">/);
  const fav = read('favicon.svg');
  assert.match(fav, /#4285f4/i); assert.match(fav, /#ffffff/i); assert.match(fav, /<svg[^>]*viewBox="0 0 32 32"/);
});
test('WC-012 round 3 (privacy): lighter paragraphs with bold leads, keychain wording, title, contact note, centred column', () => {
  assert.match(priv, /<title>Privacy policy · Watches Calendar<\/title>/);
  for (const lead of ['Stored on your Watch', 'Never shared', 'Turn it off']) assert.match(priv, new RegExp('<p><b>' + lead + '\\.</b>'));
  assert.ok(!/class="facts"/.test(priv), 'facts are no longer cards');
  assert.match(priv, /Please don't put personal details in a public issue\./);
  assert.match(css, /body\.narrow\s+\.wrap[^{]*\{[^}]*max-width:\s*calc\(42rem \+ 32px\)/);
  assert.match(priv, /<body class="narrow">/);
});

test('WC-012 round 4: balanced h1, "What it reads" row on home, inline links with pseudo-element hit area', () => {
  assert.match(css, /h1\s*\{[^}]*text-wrap:\s*balance/);
  assert.match(home, /<ul class="reads">(\s*<li><a class="tile" [^>]*><b>[^<]+<\/b>[^<]+<\/a><\/li>){3}\s*<\/ul>/);
  assert.ok(!/Apple Watch app/.test(home.replace(/<title>[\s\S]*?<\/title>/, '')), 'lead must not repeat Apple Watch');
  assert.match(css, /p a\s*\{[^}]*display:\s*inline-block;/);
  assert.match(css, /p a\s*\{[^}]*white-space:\s*nowrap/);
  assert.match(css, /p a\s*\{[^}]*position:\s*relative;[^}]*z-index:\s*1/);
  assert.ok(!/p a::after/.test(css), 'no pseudo-element hit area: it only covers the last line box');
  assert.match(css, /p a\s*\{[^}]*padding:\s*12px 0[^}]*margin:\s*-12px 0/);
});

test('WC-012 round 5: home tiles link to privacy anchors, labelled, hover accent, merged card on phones', () => {
  assert.match(home, /<p class="muted label">What it asks Google for<\/p>/);
  for (const [id, label] of [['events', 'Your events'], ['calendars', 'Your calendars'], ['timezone', 'Your time zone']]) {
    assert.match(home, new RegExp('<a class="tile" href="privacy\\.html#' + id + '"><b>' + label + '</b>'));
    assert.match(priv, new RegExp('<li id="' + id + '" data-scope="'));
  }
  assert.match(css, /\.tile:hover\s*\{[^}]*border-color:\s*var\(--accent\)/);
  assert.match(css, /scroll-margin-top/);
});

test('WC-012 round 6: tile focus ring inside the clip, desktop hover keeps the card colour, CSS chevron (no glyph), :target card shows', () => {
  assert.match(css, /\.reads a\.tile:focus-visible\s*\{[^}]*outline-offset:\s*-3px/);
  assert.match(css, /@media[^{]*\{[\s\S]*a\.tile:hover\s*\{[^}]*background:\s*var\(--surface\)/);
  assert.match(css, /a\.tile::after\s*\{[^}]*border-right:[^}]*border-top:[^}]*rotate\(45deg\)/);
  assert.match(css, /\.scopes li:target\s*\{[^}]*border-color:\s*var\(--accent\)[^}]*box-shadow:\s*0 0 0 1px var\(--accent\)/);
  assert.ok(!/<a class="tile"[^>]*>[^<]*(&gt;|>|›|»)\s*<\/a>/.test(home.replace(/<b>[^<]*<\/b>/g, '')), 'chevron must not be a text glyph');
});

test('WC-012 round 7: end tiles of the merged card are rounded so the focus ring follows it; evidence has the plain and #events privacy shots', () => {
  assert.match(css, /\.reads li:first-child a\.tile\s*\{[^}]*border-radius:\s*16px 16px 0 0/);
  assert.match(css, /\.reads li:last-child a\.tile\s*\{[^}]*border-radius:\s*0 0 16px 16px/);
  const want = [];
  for (const w of [360, 1280]) for (const sc of ['light', 'dark']) for (const f of ['index', 'privacy', 'privacy-events']) want.push(`${f}-${w}-${sc}.png`);
  const have = fs.readdirSync(path.join(root, 'docs/evidence')).sort();
  assert.deepStrictEqual(have, want.sort());
});

const scopesDoc = [...read('docs/oauth-verification.md').matchAll(/https:\/\/www\.googleapis\.com\/auth\/([a-z.]+)/g)].map((m) => m[1]);
test('WC-009 privacy page lists exactly the scopes in docs/oauth-verification.md, with the right access word', () => {
  const docSet = [...new Set(scopesDoc)].sort();
  assert.ok(docSet.length === 3, 'doc should name 3 scopes, got ' + docSet);
  const items = [...priv.matchAll(/<li id="[a-z]+" data-scope="([a-z.]+)">([\s\S]*?)<\/li>/g)];
  assert.deepStrictEqual(items.map((m) => m[1]).sort(), docSet);
  for (const [, scope, text] of items) assert.match(text, scope.endsWith('.readonly') ? /read only/ : /read and write/, scope);
});

test('WC-009 privacy page keeps the Limited Use sentence word for word, dates itself, and names no owner-only twice', () => {
  assert.ok(priv.includes('Use of information received from Google APIs adheres to the Google API Services User Data Policy, including the Limited Use requirements.'));
  assert.match(priv, /Last updated 19 December 2026/);
  assert.match(priv, /Contact/);
  assert.strictEqual((priv.match(/only by its owner|owner-only|only its owner/gi) || []).length, 1);
  assert.match(priv, /<a [^>]*href="https:\/\/myaccount\.google\.com\/permissions"[^>]*>Google account<\/a>/);
  assert.ok(!/>Google Account permissions</.test(priv), 'no standalone permissions link');
  assert.ok((priv.replace(/<p class="note">[\s\S]*?<\/p>/, '').replace(/<title>[\s\S]*?<\/title>/, '').match(/Google/g) || []).length <= 4, 'too many Google mentions');
  assert.match(priv, /Google Calendar/); assert.match(priv, /stored in the Watch's Keychain/); assert.ok(!/stored securely/.test(priv));
});

test('WC-012 rendered full page at 360 and 1280, light and dark: no horizontal scroll, links >= 44px, content fills the viewport, tokens applied', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'wc-pw-'));
  const pw = require.resolve('playwright').replace(/\\/g, '/');
  const script = `
    const { chromium } = require('${pw}');
    (async () => {
      const b = await chromium.launch();
      const out = [];
      for (const width of [360, 1280]) for (const scheme of ['light', 'dark']) for (const f of ['index', 'privacy']) {
        const p = await b.newPage({ viewport: { width, height: width === 360 ? 640 : 800 }, colorScheme: scheme, deviceScaleFactor: 1 });
        await p.goto('file://${root}/' + f + '.html');
        const r = await p.evaluate(() => ({
          overflow: document.documentElement.scrollWidth > window.innerWidth,
          height: document.documentElement.scrollHeight,
          links: [...document.querySelectorAll('a')].map((a) => { const inline = a.closest('p') !== null; if (!inline) { const r = a.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; } const fr = [...a.getClientRects()]; return [999, Math.round(Math.min(...fr.map((r) => r.height)))]; }),
          lineProbe: [...document.querySelectorAll('p a')].map((a) => { a.scrollIntoView({ block: 'center' }); return [...a.getClientRects()].every((r) => { const cx = r.left + r.width / 2; return [r.top + 2, r.bottom - 2].every((y) => { const el = document.elementFromPoint(cx, y); return el && el.closest('a') === a; }); }); }),
          reads: (() => { const u = document.querySelector('.reads'); if (!u) return null; const cs = getComputedStyle(u); const t = u.querySelector('.tile'); if (!t) return { ulBorder: -1, tileBorder: -1, tileDeco: '', rows: [] }; return { ulBorder: parseFloat(cs.borderTopWidth), tileBorder: parseFloat(getComputedStyle(t).borderTopWidth), tileDeco: getComputedStyle(t).textDecorationLine, radii: [...u.querySelectorAll('.tile')].map((e) => getComputedStyle(e).borderRadius), rows: [...u.querySelectorAll('.tile')].map((e) => Math.round(e.getBoundingClientRect().top)) }; })(),
          lineGaps: [...document.querySelectorAll('main p, main li, main h1')].map((e) => { const cs = getComputedStyle(e); const lh = parseFloat(cs.lineHeight); const pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom); const h = e.getBoundingClientRect().height - pad - (cs.display === 'list-item' ? 0 : 0); return [e.tagName + ':' + e.textContent.slice(0, 24), Math.round(h * 100) / 100, lh]; }),
          band: (() => { const m = document.querySelector('main'); const last = m.lastElementChild.getBoundingClientRect().bottom; return Math.round(document.querySelector('footer').getBoundingClientRect().top - last); })(),
          h1wrap: getComputedStyle(document.querySelector('h1')).textWrapStyle,
          bg: getComputedStyle(document.body).backgroundColor,
          deco: [...document.querySelectorAll('a:not(.brand):not(.tile)')].map((a) => getComputedStyle(a).textDecorationLine + '|' + getComputedStyle(a).textUnderlineOffset),
          contentWidth: Math.round(document.querySelector('main').getBoundingClientRect().width),
          footerBottom: Math.round(document.querySelector('footer').getBoundingClientRect().bottom),
          watchW: document.querySelector('.watch') ? Math.round(document.querySelector('.watch').getBoundingClientRect().width) : 0,
          heroGap: document.querySelector('.hero') ? Math.round(document.querySelector('.hero').getBoundingClientRect().top - document.querySelector('header').getBoundingClientRect().bottom) : 0,
          brandLeft: Math.round(document.querySelector('.brand').getBoundingClientRect().left),
          proseLeft: Math.round((document.querySelector('.prose') || document.querySelector('main')).getBoundingClientRect().left),
          markFill: getComputedStyle(document.querySelector('.brand .mark-bg')).fill + '/' + getComputedStyle(document.querySelector('.brand .mark-body')).fill,
          proseWidth: Math.round((document.querySelector('.prose') || document.querySelector('main')).getBoundingClientRect().width),
          current: [...document.querySelectorAll('a[aria-current]')].map((a) => getComputedStyle(a).fontWeight),
          liGaps: [...document.querySelectorAll('.facts li, .scopes li')].map((li) => { const r = li.getBoundingClientRect(); const g = document.createRange(); g.selectNodeContents(li); const c = g.getBoundingClientRect(); const a = li.querySelector('a'); const bottom = a ? a.getBoundingClientRect().top + 34 : c.bottom; return [Math.round(c.top - r.top), Math.round(r.bottom - (a ? bottom : c.bottom))]; })
        }));
        if (f === 'index') {
          await p.focus('.tile');
          await p.keyboard.press('Shift+Tab'); await p.keyboard.press('Tab');
          r.tileFocus = await p.evaluate(() => { const cs = getComputedStyle(document.querySelector('.tile:focus-visible') || document.querySelector('.tile')); return { style: cs.outlineStyle, reach: parseFloat(cs.outlineWidth) + parseFloat(cs.outlineOffset) }; });
          await p.mouse.move(0, 0); await p.hover('.tile');
          r.tileHover = await p.evaluate(() => getComputedStyle(document.querySelector('.tile:hover')).backgroundColor);
          r.surface = await p.evaluate(() => getComputedStyle(document.querySelector('.hero')).backgroundColor);
          r.chev = await p.evaluate(() => { const q = getComputedStyle(document.querySelector('.tile'), '::after'); return { content: q.content, w: q.width, borderTop: q.borderTopStyle }; });
          await p.mouse.move(0, 0); await p.evaluate(() => document.activeElement.blur());
        }
        const dir = process.env.SHOTS || '${tmp}';
        await p.screenshot({ path: dir + '/' + f + '-' + width + '-' + scheme + '.png', fullPage: true });
        if (f === 'privacy') {
          await p.goto('file://${root}/privacy.html#events');
          r.target = await p.evaluate(() => { const cs = getComputedStyle(document.getElementById('events')); return { border: cs.borderTopColor, shadow: cs.boxShadow }; });
          await p.screenshot({ path: dir + '/privacy-events-' + width + '-' + scheme + '.png', fullPage: true });
        }

        await p.keyboard.press('Tab');
        r.focusOutline = await p.evaluate(() => getComputedStyle(document.activeElement).outlineStyle);
        out.push({ f, width, scheme, ...r });
      }
      await b.close();
      console.log(JSON.stringify(out));
    })();`;
  const env = { PLAYWRIGHT_BROWSERS_PATH: process.env.PLAYWRIGHT_BROWSERS_PATH || '/opt/pw-browsers', HOME: tmp, TMPDIR: tmp, PATH: process.env.PATH, ...(process.env.SHOTS ? { SHOTS: process.env.SHOTS } : {}) };
  const r = spawnSync(process.execPath, ['-e', script], { cwd: tmp, env, encoding: 'utf8' });
  assert.strictEqual(r.status, 0, r.stderr);
  const bgOf = { light: lightBg(), dark: darkBg() };
  for (const x of JSON.parse(r.stdout)) {
    const id = `${x.f} ${x.width} ${x.scheme}`;
    assert.ok(!x.overflow, 'horizontal scroll ' + id);
    for (const [w, h] of x.links) assert.ok(h >= 44 && w >= 44, `target ${w}x${h} on ${id}`);
    assert.strictEqual(x.bg, bgOf[x.scheme], 'bg ' + id);
    assert.strictEqual(x.focusOutline, 'solid', 'focus ring ' + id);
    for (const d of x.deco) assert.match(d, /underline\|[^n]/, 'custom underline ' + id);
    for (const [name, h, lh] of x.lineGaps) { if (name.startsWith('LI:') || name.startsWith('H1')) continue; assert.ok(Math.abs(h / lh - Math.round(h / lh)) < 0.02, `line boxes stretched in ${name}: ${h} vs line-height ${lh} on ${id}`); }
    if (x.f === 'index') {
      assert.strictEqual(x.tileFocus.style, 'solid', 'tile focus ring ' + id);
      assert.ok(x.tileFocus.reach <= 0.01, 'tile focus ring reaches outside its box (clipped by the merged card) ' + x.tileFocus.reach + ' ' + id);
      if (x.width === 1280) assert.strictEqual(x.tileHover, x.surface, 'hover keeps the card colour ' + id);
      assert.ok(x.chev.content !== 'none' && x.chev.borderTop === 'solid', 'CSS chevron ' + id);
    }
    if (x.f === 'privacy') { assert.strictEqual(x.target.border, rgb(x.scheme === 'dark' ? dark.accent : light.accent), 'target border ' + id); assert.notStrictEqual(x.target.shadow, 'none', 'target shadow ' + id); }
    assert.ok(x.lineProbe.every(Boolean), 'every line box of a wrapped link is clickable ' + id);
    if (x.reads) { if (x.width === 360) { assert.ok(x.reads.ulBorder >= 1 && x.reads.tileBorder === 0, 'merged card on phones'); assert.ok(new Set(x.reads.rows).size === 3, 'three stacked rows'); assert.deepStrictEqual(x.reads.radii, ['16px 16px 0px 0px', '0px', '0px 0px 16px 16px'], 'end tiles follow the card corners'); } else { assert.strictEqual(x.reads.ulBorder, 0); assert.ok(x.reads.tileBorder >= 1, 'separate tiles on desktop'); assert.deepStrictEqual(x.reads.radii, ['16px', '16px', '16px'], 'desktop tiles fully rounded'); assert.strictEqual(new Set(x.reads.rows).size, 1, 'one row of tiles'); } }
    assert.strictEqual(x.h1wrap, 'balance', 'h1 balanced ' + id);
    if (x.f === 'index' && x.width === 1280) assert.ok(x.band <= 110, 'empty band under content, including the 48px page padding: ' + x.band);
    assert.strictEqual(x.markFill, 'rgb(66, 133, 244)/rgb(255, 255, 255)', 'mark identical in every theme ' + id);
    for (const [t, b] of x.liGaps) assert.ok(Math.abs(t - b) <= 2, `card padding top ${t} vs bottom ${b} on ${id}`);
    for (const w of x.current) assert.strictEqual(w, '700', 'current page link visible ' + id);
    if (x.f === 'privacy' && x.width === 1280) { assert.ok(x.proseWidth <= 672, 'measure ' + x.proseWidth); assert.ok(Math.abs(x.brandLeft - x.proseLeft) <= 10, `header and column align ${x.brandLeft} vs ${x.proseLeft}`); assert.ok(Math.abs(x.proseLeft - (1280 - x.proseWidth) / 2) <= 20, 'column centred'); }
    if (x.f === 'index' && x.width === 360) assert.ok(x.watchW <= 160, 'watch on phone ' + x.watchW);
    if (x.f === 'index' && x.width === 1280) assert.ok(x.heroGap <= 72, 'hero top-aligned, gap ' + x.heroGap);
    if (x.width === 1280) assert.ok(x.contentWidth >= 640 && x.height >= 700, 'content fills desktop: ' + id + ' ' + x.contentWidth + 'x' + x.height);
  }
});
function rgb(hex) { const c = hex.replace('#', '').match(/../g).map((h) => parseInt(h, 16)); return `rgb(${c.join(', ')})`; }
function lightBg() { return rgb(light.bg); }
function darkBg() { return rgb(dark.bg); }

// NAME-UI-01: what a person sees carries the project's current name.
test('NAME-UI-01 every page title and header shows Watches Calendar', () => {
  for (const s of [home, priv]) {
    assert.match(s, /<title>(?:[^<]* \u00b7 )?Watches Calendar<\/title>/);
    assert.match(s, /<span>Watches Calendar<\/span>/);
  }
});
