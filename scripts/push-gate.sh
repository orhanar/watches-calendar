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
  check)
    if [ -f "$DIR/$(tree)" ]; then echo "push-gate: pass on record for this code: $(head -1 "$DIR/$(tree)")"; exit 0; fi
    echo "push-gate: NO pass on record for the code at HEAD. Run: bash scripts/push-gate.sh run" >&2; exit 1;;
  run|full) ;;
  *) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 2;;
esac
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "push-gate: commit first; the gate tests committed code" >&2; exit 2; }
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
  bash scripts/cloud-test.sh || { echo "push-gate: RED. Nothing was recorded; main is not to be pushed." >&2; exit 1; }
fi
echo "$MODE pass, $(date -u +%Y-%m-%dT%H:%MZ), commit $(git rev-parse --short HEAD)" > "$DIR/$(tree)"
echo "push-gate: GREEN ($MODE). Recorded for commit $(git rev-parse --short HEAD); it may be pushed to main."
