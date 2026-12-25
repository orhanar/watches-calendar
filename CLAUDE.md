# Working in watches-calendar

Public home page and privacy policy of the Watches Calendar OAuth app (one of the five Apple Watch applications of the watches project).

## NEVER DESTROY THE OWNER'S DATA (binding on every session and every agent in this repo)

On 2026-09-27 an agent's "attack test" carried a real `rm -rf ~` as hostile input. It ran with the real HOME
and deleted the owner's Music, Pictures, ~/.config, ~/.local and dotfiles. There was no backup. Enforced by REL-14
(gate `tests-never-destroy`).

- **No destructive command in any test, fixture, example, "hostile" string or mutation**: no `rm`, `rm -rf`,
  `dd`, `mkfs`, `sudo`, `shutdown`, `chmod -R`, `git clean -fdx` or `find … -delete`. To prove quoting, use a HARMLESS marker,
  e.g. `"; touch $TMPDIR/pwned-<rand>; #`, and assert that the marker does not exist.
- **Every test, walk or mutation that spawns a process gives it HOME, TMPDIR and cwd = a fresh mkdtemp dir.** Never
  inherit the real HOME. Never remove a protection (shell:false, quoting) to prove a test can fail unless
  the payload is harmless and HOME is sandboxed.
- **Never `rm -rf` a path built from HOME, `~`, os.homedir() or an unset or empty variable.** Delete only directories this
  process created with mkdtemp; anything else goes to the Bin (`trash`) or is left alone.
- **Every agent brief repeats these rules.** Before any bulk deletion or destructive command: stop and ask the owner.

## Tests before a merge

Main takes a commit only after `bash scripts/push-gate.sh run` passed on exactly that code. Then push straight to main: no pull request. The gate tests what the change affects where that is safe to tell, and everything otherwise; a nightly full run on main checks it. Never skip it (`--no-verify`), never force-push main. A red run means fix the code, not the gate. What a cloud machine cannot test, `scripts/cloud-test.sh` lists as not tested.

## Before a row is ticked

A row of `.planning/REQUIREMENTS.md` is ticked only with its proof, as tags at the end of its line, and `scripts/row-gate.py` (run by the push gate) refuses it otherwise. Every row says `[face: user]` (a person sees, hears, taps, types or receives it) or `[face: none: <reason>]`. A ticked row that nobody meets names its test: `[check: <test file> › <test name>]`. A ticked user-facing row names `[walk: <id>]`, a real scenario walked start to finish and judged pass, and `[ui: .planning/ui-verdicts/<ID>.json]`, a verdict BEATS from someone who did not build it. Built but not yet walked and judged: leave it open, with `[built, walk owed]` at the end. A named check that is removed, renamed or skipped, and a stale walk, stop the push. The rule in full: `pipeline/ROWS.md` in workspace-config.
