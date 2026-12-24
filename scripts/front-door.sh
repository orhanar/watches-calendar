#!/usr/bin/env bash
# The project's own Gates check, with the debt rule (owner, 2026-12-24).
#
#   bash scripts/front-door.sh            run the Gates check; refuse anything NEW or WORSE than the recorded debt
#   bash scripts/front-door.sh --record   write the debt list: first time, everything red now; later, it can only shrink
#
# Debt = what was already red on main when this was installed (scripts/front-door.debt.json). A push may fix debt and may
# never add to it: a red gate that is not on the list refuses the push, and so does a listed gate whose number grew.
# A release needs the list EMPTY. Needs the Gates engine: GATES_ENGINE_DIR, or ~/.gates/engine/current.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 2
if [ ! -e gates.config.yaml ] && [ ! -d .gates ]; then echo "front-door: this project has no Gates check"; exit 0; fi
G=${GATES_ENGINE_DIR:-$HOME/.gates/engine/current}
[ -f "$G/src/cli.mjs" ] || { echo "front-door: the Gates engine is needed (GATES_ENGINE_DIR=<a checkout of the release this project uses>). A check that cannot run is not a pass." >&2; exit 2; }
T=$(mktemp -d "${TMPDIR:-/tmp}/front-door.XXXXXX") || exit 2
# some gates parse the code with the project's own packages; without them they are red for no reason
if [ -f package-lock.json ] && [ ! -d node_modules ]; then npm ci --ignore-scripts --no-audit --no-fund > "$T/npm.log" 2>&1 || { echo "front-door: npm ci failed, so the Gates check cannot run" >&2; tail -5 "$T/npm.log" >&2; exit 2; }; fi
run() { env -u GATES_CLI HOME="$T" TMPDIR="$T" GATES_ENGINE_DIR="$G" node "$G/src/cli.mjs" check "$@"; }
run --json > "$T/run.json" 2> "$T/json.err"
run > "$T/run.txt" 2>&1
MODE=${1:-check} BASE=$(git show origin/main:scripts/front-door.debt.json 2>/dev/null || true) python3 - "$T" <<'PY'
import json, os, re, sys, datetime
t = sys.argv[1]; mode = os.environ['MODE']; F = 'scripts/front-door.debt.json'
try: run = json.load(open(t + '/run.json'))
except Exception as e:
    print('front-door: the Gates check gave no readable result (%s). Not a pass.' % e, file=sys.stderr); print(open(t + '/json.err').read()[-600:], file=sys.stderr); sys.exit(2)
red = [g['id'] for g in run.get('gates', []) if g.get('status') not in ('pass', 'skip')]
text = re.sub(r'\x1b\[[0-9;]*m', '', open(t + '/run.txt', errors='replace').read()).split('\n')
def headline(gid):
    for i, l in enumerate(text):
        if re.match(r'^  %s \([a-z-]+, exit ' % re.escape(gid), l):
            body = []
            for m in text[i + 1:]:
                if re.match(r'^  [a-z0-9-]+ \([a-z-]+, exit ', m) or m.startswith('  ✗  '): break
                if m.strip() and 'gates:subject' not in m and not m.strip().startswith('ok '): body.append(m.strip())
            for m in body:
                if '✗' in m or '🔴' in m or '✖' in m: return m[:200]
            return (body[0] if body else '')[:200]
    return ''
# only a number that counts findings ("6 gap(s)", "28 of 28 declared feature(s)"), never a line number, "30 days" or "42 source file(s) read"
COUNT = re.compile(r'(\d+)(?: of \d+)?(?: [A-Za-z-]+){0,3} (?:gap|finding|problem|violation|feature|error|control|offender|leak|walk|test|mutant|row)(?:\(s\)|s)?\b(?! read)')
def number(h):
    m = COUNT.search(h or ''); return int(m.group(1)) if m else None
now = {g: {'says': headline(g), 'n': number(headline(g))} for g in red}
old = json.load(open(F)) if os.path.exists(F) else None
base = json.loads(os.environ['BASE']) if os.environ.get('BASE', '').strip() else None
if mode == '--record':
    if old is None and base is None:
        out = {'recorded': datetime.date.today().isoformat(), 'rule': 'only shrinks; a release needs it empty', 'gates': now}
    else:
        src = (base or old)['gates']
        grown = [g for g in now if g not in src]
        if grown: print('front-door: the debt list cannot take new entries: ' + ', '.join(grown), file=sys.stderr); sys.exit(1)
        out = dict(base or old); out['gates'] = {}
        for g in src:
            if g not in now: continue
            was = number(src[g].get('says'))
            keep = src[g] if was is not None and now[g]['n'] is not None and now[g]['n'] > was else now[g]  # never record a bigger number
            out['gates'][g] = {'says': keep['says'], 'n': number(keep['says'])}
    json.dump(out, open(F, 'w'), indent=2, ensure_ascii=False); open(F, 'a').write('\n')
    print('front-door: debt list written: %d gate(s) (%s)' % (len(out['gates']), ', '.join(out['gates']) or 'none')); sys.exit(0)
if old is None:
    if not red: print('front-door: GREEN, %d gate(s) passed, no debt' % run.get('passed', 0)); sys.exit(0)
    print('front-door: RED and no debt list: ' + ', '.join(red) + '\n  first time in this project: bash scripts/front-door.sh --record', file=sys.stderr); sys.exit(1)
debt = old['gates']; bad = []
if base is not None:
    for g in debt:
        if g not in base['gates']: bad.append('%s: added to the debt list (main does not carry it); debt only shrinks' % g)
for g in red:
    if g not in debt: bad.append('%s: NEW failure: %s' % (g, now[g]['says']))
    else:
        was = number(debt[g].get('says'))  # read again from the words: lists written before kit 2.1 hold numbers that count nothing
        if now[g]['n'] is not None and was is not None and now[g]['n'] > was: bad.append('%s: WORSE than the debt on record (%d, was %d): %s' % (g, now[g]['n'], was, now[g]['says']))
if bad:
    print('front-door: REFUSED\n  ' + '\n  '.join(bad), file=sys.stderr); sys.exit(1)
cleared = [g for g in debt if g not in red]
print('front-door: no new failure. %d passed; debt on record: %d gate(s)%s' % (run.get('passed', 0), len(debt), (' (' + ', '.join(debt) + ')') if debt else ''))
if cleared: print('front-door: CLEARED since the list was written: ' + ', '.join(cleared) + '. Shrink the list: bash scripts/front-door.sh --record')
PY
exit $?   # the small mktemp folder above is left for the system to clear: many projects allow no recursive delete in a script
