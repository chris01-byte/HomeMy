#!/usr/bin/env python3
"""Do the branches of the sessions still fit together?

Several sessions work on this robot at once, each on a branch of its own (AGENTS.md). After every push this joins the
pushed state with the other branches, without changing any of them, and says

- which files Git cannot join,
- what is defined twice afterwards although neither side defines it twice. Git joins such files without a word, and the
  later definition silently wins (2026-12-24: ``_scan`` in a filter, ``scan_topic`` in its parameters),
- which files nobody could read any more afterwards,
- whether both sides changed code. Then only the tests of the joined state can tell whether it works.

    python3 tools/branches/fit.py claude/l2-integration claude/fahrsimulation        # HEAD with each of them

Exit code 1 if something does not fit. On GitHub it also writes the summary of the run, in German for the owner, and the
output ``joins``: the branches whose joined state must be tested. Needs Git 2.38 and PyYAML.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import warnings
from collections import Counter
from dataclasses import dataclass, field

import yaml

CODE = ("src/", "hardware/arm-body-model/", "firmware/pmu-esp32/", "contracts/hardware/pmu-",
        ".github/workflows/ros-checks.yml")                                             # what the ROS checks test
MAY_REPEAT = {"setter", "getter", "deleter", "register", "overload"}                    # decorators of repeated names
HUNK = re.compile(r"^<{7}[^\n]*\n(.*?)^={7}\n(.*?)^>{7}[^\n]*\n", re.S | re.M)


def git(*args: str, ok: tuple = (0,)) -> subprocess.CompletedProcess:
    done = subprocess.run(("git", *args), capture_output=True, text=True, errors="replace")
    if done.returncode not in ok:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done


def names(*args: str) -> set[str]:
    return set(git(*args, "-z").stdout.split("\0")) - {""}


# ------------------------------------------------------------ what is defined twice


def _python(text: str) -> list[str]:
    found = []

    def look(body: list, inside: str) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                decorators = {getattr(d, "attr", getattr(d, "id", "")) for d in
                              (d.func if isinstance(d, ast.Call) else d for d in node.decorator_list)}
                if not decorators & MAY_REPEAT:
                    found.append(inside + node.name)
                look(node.body, f"{inside}{node.name}.")
            elif isinstance(node, ast.Assign) and not inside.endswith("()."):
                found.extend(inside + t.id for t in node.targets if isinstance(t, ast.Name) and t.id.isupper())

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        compile(text, "file", "exec", dont_inherit=True)        # finds more than reading it, such as a parameter that comes twice
        look(ast.parse(text).body, "")
    return found


def _yaml(text: str) -> list[str]:
    found = []

    def look(node, inside: str) -> None:
        if isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                found.append(f"{inside}{key.value}")
                look(value, f"{inside}{key.value}.")
        elif isinstance(node, yaml.SequenceNode):
            for i, value in enumerate(node.value):
                look(value, f"{inside}{i}.")

    for i, document in enumerate(yaml.compose_all(text, Loader=yaml.SafeLoader)):
        look(document, f"{i}:" if i else "")
    return found


def _json(text: str) -> list[str]:
    found = []

    def look(pairs: list) -> dict:
        found.extend(key for key, n in Counter(key for key, _ in pairs).items() if n > 1 for _ in range(2))
        return dict(pairs)

    json.loads(text, object_pairs_hook=look)        # a name may come back in another object: only what is twice in one counts
    return found


READERS = {".py": _python, ".yaml": _yaml, ".yml": _yaml, ".json": _json}


def twice(path: str, text: str) -> set[str] | None:
    """Names that this file defines more than once in the same place, None if nobody can read it."""

    reader = READERS.get(os.path.splitext(path)[1])
    if reader is None:
        return set()
    try:
        return {name for name, n in Counter(reader(text)).items() if n > 1}
    except (SyntaxError, ValueError, yaml.YAMLError):
        return None


# ------------------------------------------------------------ joining


@dataclass
class Join:
    branch: str
    commit: str = ""
    new_here: int = 0                               # commits that the other branch does not have
    new_there: int = 0
    conflicts: list = field(default_factory=list)
    doubled: dict = field(default_factory=dict)     # path -> names
    broken: list = field(default_factory=list)      # nobody could read them any more
    test: bool = False                              # both sides changed code: test the joined state

    @property
    def fits(self) -> bool:
        return not (self.conflicts or self.doubled or self.broken)


def _read(commit: str, path: str) -> str:
    return git("show", f"{commit}:{path}", ok=(0, 128)).stdout       # 128: the file does not exist there


def join(ours: str, branch: str, theirs: str) -> Join:
    """What happens if ``theirs`` is merged into ``ours``. Nothing is changed, neither files nor branches."""

    count = lambda a, b: int(git("rev-list", "--count", f"{a}..{b}").stdout)        # noqa: E731
    result = Join(branch, theirs, count(theirs, ours), count(ours, theirs))
    if not result.new_here or not result.new_there:
        return result                               # one of them already has everything
    done = git("-c", "merge.conflictStyle=merge", "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z",
               ours, theirs, ok=(0, 1))
    tree, *conflicts = done.stdout.rstrip("\0").split("\0")
    result.conflicts = sorted(set(conflicts))
    base = git("merge-base", ours, theirs).stdout.strip()
    here, there = (names("diff", "--name-only", base, side) for side in (ours, theirs))
    for path in sorted(here & there):
        joined = _read(tree, path)
        # In a file with conflicts people look at the conflicts, and not at what Git joined beside them.
        sides = [twice(path, HUNK.sub(rf"\{i}", joined)) for i in (1, 2)]
        before = [twice(path, _read(side, path)) for side in (ours, theirs)]
        if None in before:
            continue                                # it was like that, or it is gone
        if None in sides:
            result.broken.append(path)
        elif new := set.union(*sides) - set.union(*before):
            result.doubled[path] = sorted(new)
    result.test = result.fits and all(any(p.startswith(CODE) for p in side) for side in (here, there))
    return result


# ------------------------------------------------------------ telling


def commits(n: int) -> str:
    return "1 neuer Commit" if n == 1 else f"{n} neue Commits"


def report(j: Join) -> str:
    head = f"### {j.branch}\n\n"
    if not j.commit:
        return head + "Diesen Zweig gibt es nicht mehr.\n"
    if not j.new_there:
        return head + "**Ja.** Alles von dort ist hier schon enthalten.\n"
    if not j.new_here:
        return head + f"**Ja.** Dort ist alles von hier enthalten, dazu {commits(j.new_there)}.\n"
    since = f"Hier {commits(j.new_here)}, dort {commits(j.new_there)} (`{j.commit[:7]}`)."
    if j.fits:
        rest = ("Beide Seiten haben Code geändert, deshalb laufen jetzt die Tests mit dem gemeinsamen Stand." if j.test
                else "Nur eine Seite hat Code geändert, deshalb genügen deren eigene Tests.")
        return head + f"**Ja**, ohne Konflikt. {since} {rest}\n"
    lines = [f"**Nein.** {since} Zusammenführen geht jetzt vor neuer Arbeit (`AGENTS.md`).\n"]
    if j.conflicts:
        lines += ["Git kann diese Dateien nicht zusammenführen:\n", *(f"- `{p}`" for p in j.conflicts), ""]
    if j.doubled:
        lines += ["Das wäre danach doppelt definiert, ohne dass Git es meldet:\n",
                  *(f"- `{p}`: {', '.join(f'`{n}`' for n in found)}" for p, found in j.doubled.items()), ""]
    if j.broken:
        lines += ["Diese Dateien wären danach nicht mehr lauffähig:\n", *(f"- `{p}`" for p in j.broken), ""]
    return head + "\n".join(lines)


def write(variable: str, text: str) -> None:
    if path := os.environ.get(variable):
        with open(path, "a", encoding="utf-8") as target:
            target.write(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("branches", nargs="+", help="branches on origin, or commits; the one that is checked out is left out")
    parser.add_argument("--ours", default="HEAD", help="the state to join them with")
    args = parser.parse_args()

    def commit(name: str) -> str:
        return git("rev-parse", "--verify", "--quiet", f"{name}^{{commit}}", ok=(0, 1)).stdout.strip()

    ours, joins = commit(args.ours), []
    own = os.environ.get("GITHUB_REF_NAME") or git("branch", "--show-current").stdout.strip()
    for branch in args.branches:
        theirs = commit(f"origin/{branch}") or commit(branch)
        if branch != own and theirs != ours:
            joins.append(join(ours, branch, theirs) if theirs else Join(branch))
    text = "## Passen die Zweige zusammen?\n\n" + "\n".join(map(report, joins))
    print(text)
    write("GITHUB_STEP_SUMMARY", text)
    write("GITHUB_OUTPUT", "joins=" + json.dumps([dict(branch=j.branch, commit=j.commit) for j in joins if j.test]) + "\n")
    for j in joins:
        if os.environ.get("GITHUB_ACTIONS") and not j.fits:
            reasons = [*(f"{p}: Konflikt" for p in j.conflicts), *(f"{p}: {' '.join(n)} doppelt" for p, n in j.doubled.items()),
                       *(f"{p}: nicht mehr lauffähig" for p in j.broken)]
            print(f"::error title=Passt nicht zu {j.branch}::{', '.join(reasons)}")
    return 0 if all(j.fits for j in joins) else 1


if __name__ == "__main__":
    sys.exit(main())
