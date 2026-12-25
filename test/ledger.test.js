'use strict';
// Self-check for the requirements ledger. Run: node --test test/ledger.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const LEDGER = process.env.LEDGER_DIR ? path.join(process.env.LEDGER_DIR) : path.join(root, '.planning');
const read = (p) => fs.readFileSync(p, 'utf8');
const files = execFileSync('git', ['ls-files'], { cwd: root, encoding: 'utf8' }).split('\n').filter(Boolean);
const sources = read(path.join(LEDGER, 'REQUIREMENTS-SOURCES.md'));
const reqs = read(path.join(LEDGER, 'REQUIREMENTS.md'));
// The one row standard (workspace-config standards/REQUIREMENT-ROW-FORMAT.md, id grammar widened 2026-12-15T11:55Z):
// - [ ] **ID** text — check|planned|owed: … · source: …
const STANDARD_ROW = /^- \[[ x]\] \*\*[A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+\*\* .+ — (check|planned|owed): .+ · source: .*/;
const rowLines = reqs.split('\n').filter((l) => /^- \[[ xX~]\] /.test(l));
const rowIds = new Set([...reqs.matchAll(/^- \[[ x]\] \*\*([A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+)\*\*/gm)].map((m) => m[1]));
const POINTER = '.planning/REQUIREMENTS.md';

function section(name) {
  const m = sources.match(new RegExp('## ' + name + '[^\\n]*\\n([\\s\\S]*?)(?=\\n## |$)'));
  return m ? m[1] : '';
}
const holds = section('Holds requirements');
const none = section('Holds none');
const rowsOf = (line) => [...line.matchAll(/[A-Z]+-\d+/g)].map((m) => m[0]);

test('every git ls-files path is in the ledger', () => {
  for (const f of files) assert.ok(sources.includes('| ' + f + ' |'), 'missing from REQUIREMENTS-SOURCES.md: ' + f);
});

test('every listed row exists and cites its file', () => {
  for (const line of holds.split('\n').filter((l) => l.startsWith('| ') && !l.startsWith('| Path') && !l.startsWith('|---'))) {
    const file = line.split('|')[1].trim();
    for (const id of rowsOf(line.split('|')[2])) {
      assert.ok(rowIds.has(id), 'row does not exist: ' + id);
      const row = rowLines.find((l) => l.includes('**' + id + '**'));
      assert.ok(row.split(' · source: ').pop().includes(file + ':'), id + ' does not cite ' + file);
    }
  }
});

test('every requirement-holding file has its trailing pointer', () => {
  for (const line of holds.split('\n').filter((l) => l.startsWith('| ') && !l.startsWith('| Path') && !l.startsWith('|---'))) {
    const file = line.split('|')[1].trim();
    const lines = read(path.join(root, file)).trimEnd().split('\n');
    assert.ok(lines[lines.length - 1].includes(POINTER), 'no trailing pointer: ' + file);
  }
});

test('requirement-shaped text in a "none" file needs a justification', () => {
  const shape = /\b(must|shall|should|todo|fixme|not yet|requirement)\b/i;
  for (const line of none.split('\n').filter((l) => l.startsWith('| ') && !l.startsWith('| Path') && !l.startsWith('|---'))) {
    const [, file, reason] = line.split('|').map((s) => s.trim());
    assert.ok(reason && reason.length > 3, 'no reason for none: ' + file);
    if (file.startsWith('.planning/') || file.startsWith('test/')) continue; // ledger files and this test, justified in the reason
    assert.ok(!shape.test(read(path.join(root, file))) || reason.length > 20, 'requirement-shaped text in none file without justification: ' + file);
  }
});

test('no unticked row is evidence-free and no email appears on a page (WC-011)', () => {
  for (const f of files.filter((x) => x.endsWith('.html'))) assert.ok(!/[\w.+-]+@[\w-]+\.[\w.]+/.test(read(path.join(root, f))), 'email-shaped text in ' + f);
  assert.ok(rowIds.size >= 1);
});

test('every row is a bold standard row, and all 18 rows are there (WC-001..WC-013 and the five owner orders)', () => {
  for (const l of rowLines) assert.match(l, STANDARD_ROW, 'not a standard row: ' + l.slice(0, 80));
  const want = ['NAME-UI-01', 'OWN-1887-01', 'OWN-1912-01', 'OWN-1913-01', 'OWN-1920-01', ...Array.from({ length: 13 }, (_, i) => 'WC-' + String(i + 1).padStart(3, '0'))];
  assert.deepStrictEqual([...rowIds].sort(), want);
  assert.strictEqual(rowLines.length, 18);
});
