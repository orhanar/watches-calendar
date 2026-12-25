#!/usr/bin/env bash
# No walk, no push: stage 3 of the pipeline (workspace-config pipeline/WALKS.md). scripts/push-gate.sh runs this first.
# Called scripts/walk-gate.sh until kit 2.6: that name matched a project's own sweep of scripts/walk-*.sh. Its messages still say "walk-gate:".
#
#   bash scripts/gate-walks.sh      walk what this change leaves unproven, have it judged, and refuse unless every such walk passed
#
# Gates says which features are unproven. Each one the walk plan (.gates/cloud-walk.json) covers is walked with scripts/cloud-walk.sh, through
# `gates walk`, and judged by the judge the project declares. An unproven feature the plan does not cover is refused when main had it
# proven, and only named when main already owed it. The records belong to the commit, so new ones have to be committed before a pass.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 2
if [ ! -f .gates/cloud-walk.json ]; then
  if git cat-file -e origin/main:.gates/cloud-walk.json 2>/dev/null; then echo "walk-gate: REFUSED: main has a walk plan (.gates/cloud-walk.json) and this change removes it" >&2; exit 1; fi
  echo "walk-gate: no walk plan here (.gates/cloud-walk.json), so no walk is asked for"; exit 0
fi
G=${GATES_ENGINE_DIR:-$HOME/.gates/engine/current}
[ -f "$G/src/cli.mjs" ] || { echo "walk-gate: the Gates engine is needed (GATES_ENGINE_DIR=<a checkout of the release this project uses>). A walk that cannot be asked for is not a pass." >&2; exit 2; }
T=$(mktemp -d "${TMPDIR:-/tmp}/walk-gate.XXXXXX") || exit 2; mkdir "$T/home"
python3 - "$T" "$G" <<'PY'
import json, os, subprocess, sys
T, G = sys.argv[1:]; ROOT = os.getcwd(); FLOOR = 'scripts/gates/testing/verify-every-feature-works-for-its-user.mjs'
def refuse(lines): print('walk-gate: REFUSED\n  ' + '\n  '.join(lines), file=sys.stderr); sys.exit(1)
def read(p, d=None):
    try: return json.load(open(p))
    except FileNotFoundError: return d
    except ValueError as e: refuse(['%s is not readable JSON: %s' % (os.path.relpath(p, ROOT), e)])
def unproven(d):
    """{feature: why} for the project at d: what Gates' own floor gate finds, and every walked feature with no verdict."""
    r = subprocess.run(['node', os.path.join(d, FLOOR), '--json'], cwd=d, env={**os.environ, 'PROJECT_ROOT': d}, capture_output=True, text=True)
    try:
        j = json.loads(r.stdout); assert j['schema'] == 'gates.owed/1'
    except Exception: refuse(['Gates could not say which walks are owed (exit %d): %s' % (r.returncode, (r.stderr or r.stdout).strip()[-300:])])
    out = {f['feature']: 'judged FAIL' if f['kind'] == 'judged-fail' else f['kind'] for f in j['findings']}
    for i, f in (read(os.path.join(d, '.gates/features.json'), {}).get('features') or {}).items():
        v = ((read(os.path.join(d, '.role-walk', f['role'] + '.json'), {}) or {}).get('verdicts') or {}).get(i)
        if i not in out and not v: out[i] = 'no verdict'
        elif i not in out and v.get('verdict') != 'pass': out[i] = 'judged FAIL'
    return out
owed = unproven(ROOT); plan = read('.gates/cloud-walk.json').get('walks') or {}
if not owed: print('walk-gate: GREEN: every registered feature is walked and judged on this code'); sys.exit(0)
uncovered = sorted(i for i in owed if i not in plan)
if uncovered:
    old = {}
    if subprocess.run(['git', 'rev-parse', '-q', '--verify', 'origin/main'], capture_output=True).returncode == 0:
        m = os.path.join(T, 'main')
        for c in (['git', 'clone', '-q', '--no-checkout', ROOT, m], ['git', '-C', m, 'fetch', '-q', ROOT, 'refs/remotes/origin/main'], ['git', '-C', m, '-c', 'advice.detachedHead=false', 'checkout', '-q', 'FETCH_HEAD']):
            r = subprocess.run(c, capture_output=True, text=True)
            if r.returncode: refuse(['main could not be read to compare with: ' + r.stderr.strip()[-200:]])
        old = unproven(m) if os.path.exists(os.path.join(m, FLOOR)) else {i: '' for i in uncovered}
    new = [i for i in uncovered if i not in old]
    if new: refuse(['%s: this change leaves it unproven (%s) and it has no walk in .gates/cloud-walk.json' % (i, owed[i]) for i in new])
    print('walk-gate: already owed on main, not by this change: ' + ', '.join(uncovered))
todo = sorted(i for i in owed if i in plan); commands = {}
for i in todo:
    c = [(k, x) for k, x in (read('.gates/walks.json', {}).get('commands') or {}).items() if i in (x.get('proves') or [])]
    if len(c) != 1 or 'scripts/cloud-walk.sh' not in c[0][1].get('run', ''): refuse(['%s is in the walk plan, but .gates/walks.json does not walk it with "bash scripts/cloud-walk.sh"' % i])
    commands[c[0][0]] = 1
if not todo: print('walk-gate: GREEN: this change leaves no walk unproven'); sys.exit(0)
print('walk-gate: walking and judging %d feature(s): %s (a judge can need some minutes for each)' % (len(todo), ', '.join(todo)), flush=True)
for k in commands:  # its exit code also counts features outside this change; what decides is Gates' own answer, asked again below
    subprocess.run(['node', os.path.join(G, 'src/cli.mjs'), 'walk', '--owed', '--command', k], env={**os.environ, 'HOME': os.path.join(T, 'home')}, stdin=subprocess.DEVNULL)
sys.stdout.flush(); left = unproven(ROOT); bad = [i for i in todo if i in left]
if bad: refuse(['%s: %s' % (i, 'walked, and there is no verdict: the judge did not answer' if left[i] == 'no verdict' else 'judged FAIL' if left[i] == 'judged FAIL' else 'the walk failed or could not run, see above (%s)' % left[i]) for i in bad])
print('walk-gate: walked and judged: ' + ', '.join(todo))
print('walk-gate: now commit the walk records and run the gate again (nothing is walked twice):\n  git add .role-walk .gates/walk-evidence && git commit -m "Walks recorded"', file=sys.stderr); sys.exit(1)
PY
exit $?   # the small mktemp folder above is left for the system to clear, as in front-door.sh
