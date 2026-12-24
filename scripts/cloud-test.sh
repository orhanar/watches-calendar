#!/usr/bin/env bash
# Every check of this repository that a Linux cloud session can run. Exits non-zero if any of them is red.
#
# Rule: nothing merges to main until this passes, in a cloud session, on the merged result, and the pull request says so
# with the totals. It is a rule, not a lock: GitHub's free plan cannot block a merge, so nothing stops one that skips it.
#
#   bash scripts/cloud-test.sh            the whole set
#   bash scripts/cloud-test.sh <name>     only the steps whose name contains <name> (not enough for a merge)
#
# It tests the COMMITTED tree: HEAD is cloned into a throwaway folder with its own HOME and TMPDIR, so nothing here touches
# your files, and an uncommitted change is refused rather than silently left out.
set -u
ONLY=${1:-}
REPO=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO" || exit 2
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then echo "cloud-test: commit first; this tests the committed tree, and there are uncommitted changes"; exit 2; fi
G=${GATES_ENGINE_DIR:-$HOME/.gates/engine/current}
[ -f "$G/src/cli.mjs" ] || { echo "cloud-test: the released Gates engine is needed: git clone --branch gates-v8 https://github.com/orhanar/Gates <dir>, then GATES_ENGINE_DIR=<dir>"; exit 2; }
G=$(cd "$G" && pwd -P)
W=$(mktemp -d "${TMPDIR:-/tmp}/ct.XXXXXX") || exit 2
echo "cloud-test: working in $W (left there afterwards; a cloud session is thrown away anyway)"
chmod 755 "$W"; mkdir -p "$W/home" "$W/tmp" "$W/log"; chmod 777 "$W/tmp"
git clone -q "$REPO" "$W/repo" && git -C "$W/repo" -c advice.detachedHead=false checkout -q --detach "$(git rev-parse HEAD)" || exit 2
# the clone keeps this checkout's view of the real remote, not this checkout's own local branches
git -C "$W/repo" fetch -q --prune "$REPO" '+refs/remotes/origin/*:refs/remotes/origin/*' 2>/dev/null; git -C "$W/repo" remote set-url origin "$(git remote get-url origin)"
printf '[user]\n name = test\n email = test@example.invalid\n[init]\n defaultBranch = main\n' > "$W/home/.gitconfig"
cd "$W/repo" || exit 2
mkdir -p "$W/home/.gates/engine"; ln -s "$G" "$W/home/.gates/engine/current"; ln -s "$G" "$W/Project Gates"
# Tests get a clean environment: no secrets, no proxy, no real HOME.
clean() { env -i PATH="$W/repo/.venv/bin:$PATH" HOME="$W/home" TMPDIR="$W/tmp" LANG=C.UTF-8 CI=1 NODE_PATH="${NODE_PATH:-}" TC_WORKERS="${TC_WORKERS:-2}" PLAYWRIGHT_BROWSERS_PATH="${PW:-/opt/pw-browsers}" GATES_ENGINE_DIR="$G" "$@"; }
RED=0; RAN=0; PASSED=0; FAILED=0; SKIPPED=0
total() { sed 's/\x1b\[[0-9;]*m//g' "$1" | awk -v k="$2" '
  { l=$0 }
  l ~ "^[^ a-zA-Z0-9]+ " k "(ped|ed)? [0-9]+$" { n=l; sub(/.* /,"",n); s+=n; next }
  l ~ /^ *Tests:? / || l ~ /^=* ?[0-9]+ (passed|failed|skipped).* in [0-9.]+s/ || l ~ /^[0-9]+ (passed|failed|skipped).* in / { if (match(l, "[0-9]+ " k "(ped|ed)")) { n=substr(l,RSTART,RLENGTH); sub(/ .*/,"",n); s+=n } }
  k=="pass" && l ~ /^all [0-9]+ checks passed$/ { split(l,q," "); s+=q[2] }
  k=="fail" && l ~ /^FAILED [0-9]+ of [0-9]+$/ { split(l,q," "); s+=q[2] }
  l ~ /tests passed, [0-9]+ tests failed out of [0-9]+$/ { split(l,q," "); n=split(l,z," "); b=0; for(i=1;i<=n;i++) if (z[i]=="failed") b=z[i-2]; if (k=="fail") s+=b; if (k=="pass") s+=z[n]-b }
  END { print s+0 }'; }
show_failure() { # the lines that say what failed, then the end of the step log
  sed 's/\x1b\[[0-9;]*m//g' "$L" | grep -E '^ *not ok|^✖|^FAILED|^ERROR| FAIL |●|✗|Error:' | grep -vE '^ *(#|ok |✔|✓)' | sort -u | head -20 | cut -c1-240
  echo "      --- last lines"
  tail -15 "$L" | cut -c1-240
}
step() { # step <name> <command>
  case "$1" in *"$ONLY"*) ;; *) return ;; esac
  L="$W/log/$RAN.log"; t=$(date +%s); clean timeout "${STEP_TIMEOUT:-3600}" bash -c "$2" > "$L" 2>&1; x=$?; RAN=$((RAN+1))
  p=$(total "$L" pass); f=$(total "$L" fail); k=$(total "$L" skip); PASSED=$((PASSED+p)); FAILED=$((FAILED+f)); SKIPPED=$((SKIPPED+k))
  if [ $x = 0 ]; then echo "ok    $1  (${p} passed, ${k} skipped, $(( $(date +%s)-t ))s)"; else RED=$((RED+1)); echo "RED   $1  (exit $x, ${p} passed, ${f} failed, $(( $(date +%s)-t ))s)"; show_failure; fi
}

echo "cloud-test: $(basename "$REPO") at $(git rev-parse --short HEAD)"
step 'tests' 'node --test'

cat <<'NOT'
Not runnable in a Linux cloud session, so NOT TESTED here:
- the live site and Google sign-in
- the stakeholder walks and their judge, and anything that needs the owner's Mac or real accounts
NOT
echo "TOTAL: $PASSED passed, $FAILED failed, $SKIPPED skipped, in $RAN step(s); $RED red"
[ "$RAN" -gt 0 ] || { echo "no step matched '$ONLY'"; exit 2; }
[ -z "$ONLY" ] || echo "(a partial run: not enough for a merge)"
[ "$RED" = 0 ]
