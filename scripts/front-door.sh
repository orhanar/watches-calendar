#!/usr/bin/env bash
# The project's own Gates check, with the debt rule (owner, 2026-12-24).
#
#   bash scripts/front-door.sh            run the Gates check; refuse anything NEW or WORSE than the recorded debt
#   bash scripts/front-door.sh --record   write the debt list: first time, everything red now; later, it can only shrink
#
# Debt = what was already red on main when this was installed (scripts/front-door.debt.json). A push may fix debt and may
# never add to it: a red gate that is not on the list refuses the push, and so does a listed gate whose number grew.
# Two things the front door does itself (kit 2.2):
#   - mutations-killed counts a file as stale when it "changed / is new since the mutations ran". A TEST file added or
#     edited since the debt number was recorded is such a finding and makes nothing worse, so it is set aside before the number is
#     compared. Nothing else is. (Kit 2.4: since the number was recorded, not since origin/main. Else a push that adds tests lands, and the
#     next push of any kind is refused.)
#   - changed-code-is-exercised is red with "no coverage report at coverage/coverage-final.json" until coverage ran. The front door
#     runs the project's `test:coverage` script (else `coverage`) once and checks again; the second result is the one judged.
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
REPORT=coverage/coverage-final.json
# what this push adds or changes: committed since main, and not yet committed
{ git diff --name-only origin/main...HEAD 2>/dev/null; git diff --name-only HEAD 2>/dev/null; git ls-files --others --exclude-standard 2>/dev/null; } | sort -u > "$T/touched.txt"
# A report from an earlier run says nothing about code changed since. When this push changes code the coverage gate judges, set it aside:
# the gate then finds none, and the front door makes a new one below. The pattern is the gate's own idea of code.
if [ -e "$REPORT" ] && grep -E '\.(ts|tsx|js|jsx|mjs|cjs)$' "$T/touched.txt" | grep -Ev '(^|/)(node_modules|dist|build|coverage|\.next|__mocks__|__tests__|e2e|tests?)/|(^|/)scripts/gates/|\.(test|spec)\.[tj]sx?$' > "$T/code.txt"; then
  mv "$REPORT" "$T/earlier-coverage.json"; echo "front-door: the coverage report that was here is from an earlier run, so it was set aside ($T/earlier-coverage.json)"
fi
run --json > "$T/run.json" 2> "$T/json.err"
run > "$T/run.txt" 2>&1
# The coverage gate, red only because nobody made the report: make it here, once, and judge the check that follows.
if [ ! -e "$REPORT" ] && grep -q "changed-code-is-exercised: no coverage report at $REPORT" "$T/run.txt" && grep -Eq '^  changed-code-is-exercised \([a-z-]+, exit ' <(sed 's/\x1b\[[0-9;]*m//g' "$T/run.txt"); then
  COV=$([ -f package.json ] && node -e 'const s = JSON.parse(require("fs").readFileSync("package.json", "utf8")).scripts || {}; const k = ["test:coverage", "coverage", "test"].find((x) => typeof s[x] === "string"); console.log(!k ? "" : k === "test" ? "test -- --coverage" : "run " + k)' 2>/dev/null || true)
  if [ -z "$COV" ]; then echo "front-door: no coverage report, and package.json has no script named test:coverage, coverage or test, so the front door cannot make one"
  else
    mkdir -p "$T/coverage-home" "$T/coverage-tmp"
    # its exit code decides nothing (some projects have a test that is red only under coverage); the report file does
    env HOME="$T/coverage-home" TMPDIR="$T/coverage-tmp" npm --silent $COV > "$T/coverage.log" 2>&1; x=$?
    if [ -s "$REPORT" ]; then
      echo "front-door: no coverage report was there, so the front door produced it: npm $COV (exit $x; its exit code decides nothing, the report does). The Gates check was run again and that result is judged."
      run --json > "$T/run.json" 2> "$T/json.err"
      run > "$T/run.txt" 2>&1
    else echo "front-door: npm $COV (exit $x) left no $REPORT, so the gate stays red. Its last lines:"; tail -5 "$T/coverage.log"
    fi
  fi
fi
MODE=${1:-check} BASE=$(git show origin/main:scripts/front-door.debt.json 2>/dev/null || true) python3 - "$T" <<'PY'
import json, os, re, subprocess, sys, datetime
t = sys.argv[1]; mode = os.environ['MODE']; F = 'scripts/front-door.debt.json'
try: run = json.load(open(t + '/run.json'))
except Exception as e:
    print('front-door: the Gates check gave no readable result (%s). Not a pass.' % e, file=sys.stderr); print(open(t + '/json.err').read()[-600:], file=sys.stderr); sys.exit(2)
red = [g['id'] for g in run.get('gates', []) if g.get('status') not in ('pass', 'skip')]
text = re.sub(r'\x1b\[[0-9;]*m', '', open(t + '/run.txt', errors='replace').read()).split('\n')
def lines_of(gid):
    for i, l in enumerate(text):
        if re.match(r'^  %s \([a-z-]+, exit ' % re.escape(gid), l):
            body = []
            for m in text[i + 1:]:
                if re.match(r'^  [a-z0-9-]+ \([a-z-]+, exit ', m) or m.startswith('  ✗  '): break
                if m.strip() and 'gates:subject' not in m and not m.strip().startswith('ok '): body.append(m.strip())
            return body
    return []
def headline(gid):
    body = lines_of(gid)
    for m in body:
        if '✗' in m or '🔴' in m or '✖' in m: return m[:200]
    return (body[0] if body else '')[:200]
# only a number that counts findings ("6 gap(s)", "28 of 28 declared feature(s)"), never a line number, "30 days" or "42 source file(s) read"
COUNT = re.compile(r'(\d+)(?: of \d+)?(?: [A-Za-z-]+){0,3} (?:gap|finding|problem|violation|feature|error|control|offender|leak|walk|test|mutant|row)(?:\(s\)|s)?\b(?! read)')
def number(h):
    m = COUNT.search(h or ''); return int(m.group(1)) if m else None
now = {g: {'says': headline(g), 'n': number(headline(g))} for g in red}
# mutations-killed: a test file added or edited since the debt number was recorded is "new / changed since the mutations ran". That is a stale
# record, not a worse project, so those findings (and only those) are set aside when the number is compared with the debt.
touched = set(open(t + '/touched.txt').read().split('\n')); since = 'by this push'
def git(*a):
    r = subprocess.run(['git', '-c', 'core.quotepath=off', *a], capture_output=True, text=True); return r.stdout if r.returncode == 0 else None
def recorded_at():
    """(the commit that wrote the present mutations-killed entry, None) or (None, why it is not known). Other gates' entries do not count."""
    if (git('rev-parse', '--is-shallow-repository') or '').strip() != 'false': return None, 'this copy of the project has no full history'
    def says(text):
        try: return json.loads(text)['gates']['mutations-killed']['says']
        except (ValueError, KeyError, TypeError): return None
    try: present = says(open(F).read())
    except OSError: present = None
    found = None
    for c in (git('log', '--format=%H', '--', F) or '').split():
        if present is None or says(git('show', c + ':' + F) or '') != present: break
        found = c
    return found, None if found else 'the commit that recorded the number was not found'
unknown = None
if 'mutations-killed' in red:
    commit, unknown = recorded_at(); names = commit and git('diff', '--name-only', commit, 'HEAD')
    if names is not None and commit:
        own = (git('diff', '--name-only', 'HEAD') or '') + (git('ls-files', '--others', '--exclude-standard') or '')
        touched = set((names + own).split('\n')); since = 'since that number was recorded (commit %s)' % commit[:7]
TEST = re.compile(r'(^|/)(tests?|__tests__)/|(^|/)[^/]+\.(test|spec)\.[^/]+$|(^|/)test_[^/]*\.py$')
STALE = re.compile(r'^· (.+) (?:changed|is new) since the mutations ran - re-run gates mutate$')
aside = []
for l in lines_of('mutations-killed') if 'mutations-killed' in red else []:
    m = STALE.match(l)
    if m and m.group(1) in touched and TEST.search(m.group(1)): aside.append(m.group(1))
def counted(g):  # the number to hold against the debt
    n = now[g]['n']
    return n - len(aside) if g == 'mutations-killed' and n is not None else n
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
            keep = src[g] if was is not None and now[g]['n'] is not None and now[g]['n'] > was else now[g]  # never record a bigger number, set aside or not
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
        if g == 'mutations-killed' and aside and was is not None and now[g]['n'] is not None and now[g]['n'] > was:
            print('front-door: mutations-killed: %d finding(s) set aside: test file(s) added or changed %s, stale only because the mutations ran before them (%s). %d remain; the debt on record is %d.' % (len(aside), since, ', '.join(aside), counted(g), was))
        if g == 'mutations-killed' and unknown and was is not None and now[g]['n'] is not None and now[g]['n'] > was:
            print('front-door: mutations-killed: %s, so only test files this push itself adds or changes are set aside' % unknown)
        if counted(g) is not None and was is not None and counted(g) > was: bad.append('%s: WORSE than the debt on record (%d, was %d): %s' % (g, counted(g), was, now[g]['says']))
if bad:
    print('front-door: REFUSED\n  ' + '\n  '.join(bad), file=sys.stderr); sys.exit(1)
cleared = [g for g in debt if g not in red]
print('front-door: no new failure. %d passed; debt on record: %d gate(s)%s' % (run.get('passed', 0), len(debt), (' (' + ', '.join(debt) + ')') if debt else ''))
if cleared: print('front-door: CLEARED since the list was written: ' + ', '.join(cleared) + '. Shrink the list: bash scripts/front-door.sh --record')
PY
exit $?   # the small mktemp folder above is left for the system to clear: many projects allow no recursive delete in a script
