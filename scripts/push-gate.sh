#!/usr/bin/env bash
# The push gate. Main takes a commit only after this project's tests passed on exactly that code.
#
#   bash scripts/push-gate.sh run     test the committed code (only what the change affects, when that is safe to tell;
#                                     otherwise everything) and, if green, record a pass for it
#   bash scripts/push-gate.sh full    test everything, whatever changed
#   bash scripts/push-gate.sh check   exit 0 only if a pass is recorded for the code at HEAD (used before a push to main)
#
# A pass belongs to exact code (the git tree). Change one byte, or take in someone else's push, and it must be tested again.
# The pass is kept under .git/, on this machine only. The nightly full run on main is what catches a pass that was wrong.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 2
DIR="$(git rev-parse --git-common-dir)/push-gate"; mkdir -p "$DIR"
tree() { git rev-parse "${1:-HEAD}^{tree}"; }
case "${1:-}" in
  check)  # check [commit]: the commit a push carries, HEAD when none is named
    C=${2:-HEAD}
    # every commit that would be new on main must be signed (a commit made with another HOME loses the signing settings)
    UNSIGNED=$(git rev-list "$C" --not origin/main 2>/dev/null | while read -r c; do git cat-file commit "$c" | sed '/^$/q' | grep -q '^gpgsig' || printf '%s ' "$(git rev-parse --short "$c")"; done)
    if [ -n "$UNSIGNED" ]; then echo "push-gate: UNSIGNED commit(s): ${UNSIGNED% }. Main takes signed commits only. Make the commit again with the session's own git settings (do not change HOME for git commit; keep GIT_CONFIG_GLOBAL)." >&2; exit 1; fi
    if [ -f "$DIR/$(tree "$C")" ]; then echo "push-gate: pass on record for this code: $(head -1 "$DIR/$(tree "$C")")"; exit 0; fi
    echo "push-gate: NO pass on record for the code at $(git rev-parse --short "$C"). Run: bash scripts/push-gate.sh run" >&2; exit 1;;
  run|full) ;;
  *) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 2;;
esac
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "push-gate: commit first; the gate tests committed code" >&2; exit 2; }
# a shallow copy has no history, and some projects' tests read the history
[ "$(git rev-parse --is-shallow-repository 2>/dev/null)" != true ] || git fetch -q --unshallow origin 2>/dev/null || true
# a row is ticked only with its proof (kit 2.4, pipeline/ROWS.md): seconds, so it comes first
START=$(date +%s)
if [ -f scripts/row-gate.py ]; then
  python3 scripts/row-gate.py || { echo "push-gate: RED (the requirement rows). Nothing was recorded; main is not to be pushed." >&2; exit 1; }
elif [ -f .planning/REQUIREMENTS.md ] && git cat-file -e origin/main:scripts/row-gate.py 2>/dev/null; then echo "push-gate: main has scripts/row-gate.py and this change removes it; install the kit again" >&2; exit 2; fi
# no walk, no push: what this change leaves unproven is walked and judged first, because the records are part of the code the tests pass
if [ -f scripts/walk-gate.sh ]; then
  bash scripts/walk-gate.sh || { echo "push-gate: RED (the walks). Nothing was recorded; main is not to be pushed." >&2; exit 1; }
elif [ -f .gates/cloud-walk.json ]; then echo "push-gate: this project has a walk plan and no scripts/walk-gate.sh; install the kit again" >&2; exit 2; fi
MODE=full; WHY="asked for"
if [ "$1" = run ]; then
  WHY="this project has no affected-tests script"
  if [ -x scripts/affected-tests.sh ]; then
    git fetch -q origin main 2>/dev/null
    BASE=$(git merge-base HEAD origin/main 2>/dev/null) || BASE=
    if [ -z "$BASE" ]; then WHY="main could not be read"
    elif [ ! -f "$DIR/$(tree "$BASE")" ] && [ ! -f "$DIR/trust-main" ]; then WHY="no full pass on record for the main this change starts from"
    else
      bash scripts/affected-tests.sh "$BASE"; x=$?
      if [ $x = 0 ]; then MODE=affected
      elif [ $x = 3 ]; then WHY="the change touches something every test may depend on"
      else echo "push-gate: RED (affected tests failed). Nothing was recorded." >&2; exit 1; fi
    fi
  fi
fi
if [ "$MODE" = full ]; then
  echo "push-gate: running the full test script ($WHY)"
  # the full test command: scripts/cloud-test.sh, or the one line in scripts/push-gate.cmd where a project names its own
  if [ -f scripts/push-gate.cmd ]; then FULL=$(head -1 scripts/push-gate.cmd); else FULL="bash scripts/cloud-test.sh"; fi
  bash -c "$FULL" || { echo "push-gate: RED. Nothing was recorded; main is not to be pushed." >&2; exit 1; }
fi
# the project's own Gates check: nothing new may be red, nothing on the debt list may have grown (scripts/front-door.sh)
if [ -f scripts/front-door.sh ]; then
  bash scripts/front-door.sh || { echo "push-gate: RED (the Gates check). Nothing was recorded; main is not to be pushed." >&2; exit 1; }
fi
# the proof of a ticked row must have run, and its walk must still be about this code
if [ -f scripts/row-gate.py ]; then
  python3 scripts/row-gate.py after "$START" || { echo "push-gate: RED (the proof of a ticked row). Nothing was recorded; main is not to be pushed." >&2; exit 1; }
fi
echo "$MODE pass, $(date -u +%Y-%m-%dT%H:%MZ), commit $(git rev-parse --short HEAD)" > "$DIR/$(tree)"
echo "push-gate: GREEN ($MODE). Recorded for commit $(git rev-parse --short HEAD); it may be pushed to main."
