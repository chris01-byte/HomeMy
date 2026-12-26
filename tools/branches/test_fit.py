"""Tests of fit.py with small repositories of their own. Run: python3 -m unittest discover -s tools/branches"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit  # noqa: E402

NODE = '''class Node:
    def first(self):
        return 1

    def middle(self):
        return 2

    def last(self):
        return 3
'''


class TestFit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root, before = Path(folder.name), os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, before)
        plain = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
        everyone = dict(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null", GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@example.invalid",
                        GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@example.invalid")
        cleaned = mock.patch.dict(os.environ, {**plain, **everyone}, clear=True)
        cleaned.start()
        self.addCleanup(cleaned.stop)
        self.git("init", "-q", "-b", "here")
        self.commit({"src/node.py": NODE, "src/node.yaml": "node:\n  a: 1\n  b: 2\n  c: 3\n  d: 4\n", "docs/a.md": "one\n", "a.json": '{\n "a": 1,\n "b": 2,\n "c": 3,\n "d": 4\n}\n'})
        self.git("branch", "there")

    def git(self, *args):
        return subprocess.run(("git", *args), check=True, capture_output=True, text=True).stdout

    def commit(self, files):
        for path, text in files.items():
            target = self.root / path
            if text is None:
                target.unlink()
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def both(self, here, there):
        """One commit on each branch; ends on 'here'."""
        self.git("checkout", "-q", "there")
        self.commit(there)
        self.git("checkout", "-q", "here")
        self.commit(here)

    def run_fit(self, *branches, **environment):
        out = io.StringIO()
        with mock.patch.dict(os.environ, environment), mock.patch.object(sys, "argv", ["fit.py", *(branches or ("there",))]), contextlib.redirect_stdout(out):
            code = fit.main()
        return code, out.getvalue()

    def joined(self):
        return fit.join(self.git("rev-parse", "here").strip(), "there", self.git("rev-parse", "there").strip())

    # ---------------------------------------------------------------- the verdict

    def test_different_files_fit_and_the_joined_state_is_tested(self):
        self.both({"src/new.py": "a = 1\n"}, {"src/node.py": NODE + "\n    def more(self):\n        return 4\n"})
        code, text = self.run_fit()
        self.assertEqual(code, 0)
        self.assertIn("**Ja**, ohne Konflikt. Hier 1 neuer Commit, dort 1 neuer Commit", text)
        self.assertTrue(self.joined().test)

    def test_nothing_to_test_if_only_one_side_changed_code(self):
        self.both({"docs/b.md": "x\n"}, {"src/new.py": "a = 1\n"})
        self.assertTrue(self.joined().fits)
        self.assertFalse(self.joined().test)

    def test_a_conflict_names_the_file(self):
        self.both({"docs/a.md": "two\n"}, {"docs/a.md": "three\n"})
        code, text = self.run_fit()
        self.assertEqual(code, 1)
        self.assertIn("**Nein.**", text)
        self.assertIn("- `docs/a.md`", text)
        self.assertFalse(self.joined().test)

    def test_a_file_changed_here_and_removed_there_is_a_conflict(self):
        self.both({"src/node.py": NODE + "a = 1\n"}, {"src/node.py": None})
        self.assertEqual(self.joined().conflicts, ["src/node.py"])

    def test_one_side_already_has_everything(self):
        self.commit({"src/new.py": "a = 1\n"})
        self.assertIn("schon enthalten", self.run_fit()[1])
        self.git("checkout", "-q", "there")
        code, text = self.run_fit("here")
        self.assertEqual(code, 0)
        self.assertIn("Dort ist alles von hier enthalten, dazu 1 neuer Commit", text)

    def test_a_branch_that_is_gone_or_checked_out_does_not_disturb(self):
        code, text = self.run_fit("gone", "here")
        self.assertEqual(code, 0)
        self.assertIn("Diesen Zweig gibt es nicht mehr", text)
        self.assertNotIn("### here", text)

    def test_neither_files_nor_branches_change(self):
        self.both({"docs/a.md": "two\n"}, {"docs/a.md": "three\n"})
        before = self.git("for-each-ref"), self.git("status", "--porcelain"), (self.root / "docs/a.md").read_text()
        self.run_fit()
        self.assertEqual(before, (self.git("for-each-ref"), self.git("status", "--porcelain"), (self.root / "docs/a.md").read_text()))

    # ---------------------------------------------------------------- what Git does not say

    def test_a_method_that_both_added_in_different_places(self):
        scan = "    def _scan(self):\n        return {}\n\n"
        self.both({"src/node.py": NODE.replace("    def first", scan.format(1) + "    def first")},
                  {"src/node.py": NODE + "\n" + scan.format(2)})
        self.assertEqual(self.joined().conflicts, [])
        self.assertEqual(self.joined().doubled, {"src/node.py": ["Node._scan"]})
        code, text = self.run_fit()
        self.assertEqual(code, 1)
        self.assertIn("doppelt definiert, ohne dass Git es meldet", text)
        self.assertIn("- `src/node.py`: `Node._scan`", text)

    def test_a_parameter_that_both_added(self):
        self.both({"src/node.yaml": "node:\n  topic: x\n  a: 1\n  b: 2\n  c: 3\n  d: 4\n", "a.json": '{\n "t": 0,\n "a": 1,\n "b": 2,\n "c": 3,\n "d": 4\n}\n'},
                  {"src/node.yaml": "node:\n  a: 1\n  b: 2\n  c: 3\n  d: 4\n  topic: y\n", "a.json": '{\n "a": 1,\n "b": 2,\n "c": 3,\n "t": 9,\n "d": 4\n}\n'})
        self.assertEqual(self.joined().conflicts, [])
        self.assertEqual(self.joined().doubled, {"a.json": ["t"], "src/node.yaml": ["node.topic"]})

    def test_a_constant_that_both_added(self):
        self.both({"src/node.py": "LIMIT = 1\n\n\n" + NODE}, {"src/node.py": NODE + "\n\nLIMIT = 2\n"})
        self.assertEqual(self.joined().doubled, {"src/node.py": ["LIMIT"]})

    def test_beside_a_conflict_in_the_same_file(self):
        new = "    def _scan(self):\n        return 0\n\n"
        self.both({"src/node.py": NODE.replace("return 2", "return 20").replace("    def first", new + "    def first")},
                  {"src/node.py": NODE.replace("return 2", "return 30") + "\n" + new})
        self.assertEqual(self.joined().conflicts, ["src/node.py"])
        self.assertEqual(self.joined().doubled, {"src/node.py": ["Node._scan"]})

    def test_a_file_that_nobody_can_read_afterwards(self):
        text = "def f(\n        a,\n        b,\n        c,\n        d):\n    return a\n"
        self.commit({"src/f.py": text})
        self.git("branch", "-f", "there", "here")
        self.both({"src/f.py": text.replace("        a,\n", "        e,\n        a,\n")}, {"src/f.py": text.replace("        d)", "        d,\n        e)")})
        self.assertEqual((self.joined().conflicts, self.joined().broken), ([], ["src/f.py"]))
        code, text = self.run_fit()
        self.assertEqual(code, 1)
        self.assertIn("nicht mehr lauffähig", text)

    def test_a_file_that_was_broken_before_is_not_blamed_on_the_join(self):
        self.commit({"src/f.py": "one = (\ntwo = 2\nthree = 3\nfour = 4\nfive = 5\n"})
        self.git("branch", "-f", "there", "here")
        self.both({"src/f.py": "zero = 0\none = (\ntwo = 2\nthree = 3\nfour = 4\nfive = 5\n"}, {"src/f.py": "one = (\ntwo = 2\nthree = 3\nfour = 4\nfive = 5\nsix = 6\n"})
        self.assertTrue(self.joined().fits)

    def test_names_that_may_repeat_and_old_doubles(self):
        value = "    @property\n    def value(self):\n        return 1\n\n    @value.setter\n    def value(self, v):\n        pass\n\n"
        old = NODE + "\n    def last(self):\n        return 4\n"
        self.commit({"src/node.py": old})
        self.git("branch", "-f", "there", "here")
        self.both({"src/node.py": old.replace("    def first", value + "    def first")}, {"src/node.py": old + "\n    def more(self):\n        return 5\n"})
        self.assertEqual(self.joined().doubled, {})

    # ---------------------------------------------------------------- on GitHub

    def test_what_github_gets(self):
        self.both({"src/new.py": "a = 1\n"}, {"src/other.py": "a = 1\n"})
        output, summary = self.root / "output", self.root / "summary"
        code, text = self.run_fit("here", "there", GITHUB_ACTIONS="true", GITHUB_REF_NAME="here", GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
        self.assertEqual(code, 0)
        name, value = output.read_text().strip().split("=", 1)
        self.assertEqual((name, json.loads(value)), ("joins", [dict(branch="there", commit=self.git("rev-parse", "there").strip())]))
        self.assertIn("Passen die Zweige zusammen?", summary.read_text())
        self.assertNotIn("::error", text)

    def test_github_shows_the_reason_at_the_push(self):
        self.both({"docs/a.md": "two\n"}, {"docs/a.md": "three\n"})
        output = self.root / "output"
        code, text = self.run_fit(GITHUB_ACTIONS="true", GITHUB_OUTPUT=str(output))
        self.assertEqual(code, 1)
        self.assertIn("::error title=Passt nicht zu there::docs/a.md: Konflikt", text)
        self.assertEqual(output.read_text(), "joins=[]\n")


if __name__ == "__main__":
    unittest.main()
