#!/usr/bin/env bash
# Runs before every shell command of a Claude session in this project (.claude/settings.json, PreToolUse).
# It lets everything through except: a push to main with no test pass on record for that code, a push that skips the
# checks, and a forced push or deletion of main. Exit 2 = refused; the text on stderr is shown to the session.
exec python3 -c '
import json, os, re, subprocess, sys
try: cmd = json.load(sys.stdin).get("tool_input", {}).get("command", "") or ""
except Exception: sys.exit(0)
# a real "git ... push" at the start of a command (after ; & | ( or a newline, and any VAR=value words), not the words inside an echo
PUSH = re.compile(r"(?:^|[;&|(\n])\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*(?:\S*/)?git((?:\s+-[cC]\s+\S+|\s+--?[A-Za-z][\w-]*(?:=\S+)?)*)\s+push\b([^;&|\n]*)")
pushes = PUSH.findall(cmd)
if not pushes: sys.exit(0)
def refuse(why):
    sys.stderr.write("PUSH GATE: " + why + "\n"); sys.exit(2)
if re.search(r"--no-verify|hookspath", cmd, re.I):  # git reads its setting names in any letter case, so any spelling counts
    refuse("a push may not skip the checks (--no-verify, or another hooks folder). If a check is wrong, fix the check.")
home = os.environ.get("CLAUDE_PROJECT_DIR") or "."
for opts, args in pushes:
    # "git -C <folder> push": the folder being pushed is the one that is judged, not the folder the session started in
    m = re.search(r"-C\s+(\S+)", opts); root = os.path.join(home, m.group(1).strip(chr(34) + chr(39))) if m else home
    def git(*a):
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True); return r.stdout.strip() if r.returncode == 0 else None
    top = git("rev-parse", "--show-toplevel"); branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if top is None or branch is None: refuse("the folder this push is made from could not be read (" + root + "), so it cannot be judged.")
    root = top
    if not os.path.exists(os.path.join(root, "scripts", "push-gate.sh")): continue  # a project that has no push gate
    words = args.split()
    refs = [w for w in words if not w.startswith("-")][1:]  # after the remote name
    to_main = any(re.search(r"(^|[:+/])main$", w) for w in refs) or (not refs and branch == "main") or (branch == "main" and any(w in ("HEAD", "@") for w in refs))
    if not to_main: continue
    # alone: "git commit ... && git push origin main" would be judged before the commit exists
    if not re.fullmatch(r"\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*(?:\S*/)?git\b[^;&|\n`$()]*", cmd):
        refuse("a push to main is its own command, with nothing chained before or after it (the gate judges the code at HEAD as it is now).")
    if any(w in ("-f", "--force", "-d", "--delete", "--mirror") or w.startswith("--force-with-lease") or w.startswith("+") or w.startswith(":") for w in words):
        refuse("main is never force-pushed or deleted.")
    ok = subprocess.run(["bash", "scripts/push-gate.sh", "check"], cwd=root, capture_output=True).returncode == 0
    if not ok:
        refuse("no test pass is on record for the code at HEAD, so it may not go to main. Run: bash scripts/push-gate.sh run   (then push again; a red run means fix the code, not the gate)")
sys.exit(0)
'
