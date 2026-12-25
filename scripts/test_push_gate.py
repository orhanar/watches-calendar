"""The push gate, tested (pipeline kit; workspace-config pipeline/PIPELINE.md, row PIPE-01 in every project): scripts/push-gate.sh records
a pass for exact code, and scripts/claude-push-hook.sh refuses a session's push to main without one.

  python3 scripts/test_push_gate.py -v        or        python3 -m unittest scripts/test_push_gate.py -v

Add that line to the project's test command (scripts/cloud-test.sh or scripts/push-gate.cmd), and name this file as the check of the
project's PIPE-01 row. First written in SAAS-project (2026-12-25); the kit installs it everywhere. Python 3 standard library only.
Every run happens in a fresh mkdtemp repository with its own HOME and TMPDIR; the scripts under test are the two beside this file; the hook
only reads the command it is given, and nothing is pushed anywhere."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))  # the scripts folder: of a project, or of the kit itself


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(os.path.join(self.repo, "scripts"))
        self.env = {"HOME": self.tmp.name, "TMPDIR": self.tmp.name, "PATH": os.environ.get("PATH", ""),
                    "GIT_CONFIG_NOSYSTEM": "1", "CLAUDE_PROJECT_DIR": self.repo}
        for name in ("push-gate.sh", "claude-push-hook.sh"):
            shutil.copy(os.path.join(HERE, name), os.path.join(self.repo, "scripts", name))
        self.write("scripts/push-gate.cmd", "test ! -e red\n")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "test@example.invalid")
        self.commit("code.txt", "one\n")
        self.on_main()

    def run_in(self, argv, **kw):
        home = tempfile.mkdtemp(dir=self.tmp.name)
        self.addCleanup(shutil.rmtree, home, True)
        return subprocess.run(argv, cwd=self.repo, env={**self.env, "HOME": home, "TMPDIR": home}, capture_output=True, text=True, **kw)

    def git(self, *args):
        out = self.run_in(["git", *args])
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def write(self, name, text):
        with open(os.path.join(self.repo, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def commit(self, name, text):
        self.write(name, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", name)

    def on_main(self):
        """HEAD is already on origin/main, so the signature rule has no new commit to judge."""
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def gate(self, *args):
        return self.run_in(["bash", "scripts/push-gate.sh", *args])

    def hook(self, command):
        return self.run_in(["bash", "scripts/claude-push-hook.sh"], input=json.dumps({"tool_input": {"command": command}}))


class Gate(Sandbox):
    def test_a_green_run_records_a_pass_for_that_code(self):
        self.assertEqual(self.gate("check").returncode, 1)
        self.assertEqual(self.gate("run").returncode, 0)
        self.assertEqual(self.gate("check").returncode, 0)

    def test_changed_code_has_no_pass(self):
        self.assertEqual(self.gate("run").returncode, 0)
        self.commit("code.txt", "two\n")
        self.on_main()
        out = self.gate("check")
        self.assertEqual(out.returncode, 1)
        self.assertIn("NO pass on record", out.stderr)

    def test_a_red_run_records_nothing(self):
        self.commit("red", "x\n")
        self.on_main()
        self.assertEqual(self.gate("run").returncode, 1)
        self.assertEqual(self.gate("check").returncode, 1)

    def test_uncommitted_code_is_refused(self):
        self.write("code.txt", "not committed\n")
        self.assertEqual(self.gate("run").returncode, 2)

    def test_a_commit_made_during_the_run_gets_no_pass(self):
        self.commit("scripts/push-gate.cmd", "git commit -q --allow-empty -m during\n")
        self.on_main()
        out = self.gate("run")
        self.assertEqual(out.returncode, 1)
        self.assertIn("HEAD moved during the run", out.stderr)
        self.assertEqual(self.gate("check").returncode, 1)
        self.assertEqual(self.gate("check", "HEAD~1").returncode, 1)

    def test_a_tracked_file_edited_during_the_run_records_nothing(self):
        self.commit("scripts/push-gate.cmd", "echo two > code.txt\n")
        self.on_main()
        out = self.gate("run")
        self.assertEqual(out.returncode, 1)
        self.assertIn("tracked files changed during the run", out.stderr)
        self.assertEqual(self.gate("check").returncode, 1)

    def test_an_unsigned_new_commit_may_not_go_to_main(self):
        self.commit("code.txt", "two\n")
        self.assertEqual(self.gate("run").returncode, 0)
        out = self.gate("check")
        self.assertEqual(out.returncode, 1)
        self.assertIn("UNSIGNED", out.stderr)


class Hook(Sandbox):
    def test_a_push_to_main_without_a_pass_is_refused(self):
        out = self.hook("git push origin main")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no test pass is on record", out.stderr)

    def test_a_push_to_main_with_a_pass_goes_through(self):
        self.assertEqual(self.gate("run").returncode, 0)
        self.assertEqual(self.hook("git push origin main").returncode, 0)

    def test_skipping_forcing_and_chaining_are_refused_even_with_a_pass(self):
        self.assertEqual(self.gate("run").returncode, 0)
        for command in ("git push --no-verify origin main", "git push --force origin main", "git push origin +main",
                        "git commit -m x && git push origin main"):
            self.assertEqual(self.hook(command).returncode, 2, command)

    def test_a_branch_push_and_other_commands_are_left_alone(self):
        for command in ("git push origin claude/some-branch", "git status", "echo git push origin main"):
            self.assertEqual(self.hook(command).returncode, 0, command)


if __name__ == "__main__":
    unittest.main()
