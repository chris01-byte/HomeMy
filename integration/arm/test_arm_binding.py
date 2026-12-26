"""The arm is bound in at one commit and not copied. Needs nothing but Python; --online also asks the arm repository.

    python integration/arm/test_arm_binding.py [--online]
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def pinned():
    text = (HERE / "roboterarm-robstride.repos").read_text(encoding="utf-8")
    return tuple(re.search(rf"^ *{key}: *(\S+)$", text, re.MULTILINE).group(1) for key in ("url", "version"))


def packages(folder):
    """Names of the ROS packages below a folder."""
    found = (re.search(r"<name>\s*([^<\s]+)", p.read_text(encoding="utf-8")) for p in folder.rglob("package.xml"))
    return {m.group(1) for m in found if m}


def test_the_commit_is_a_full_one():
    url, version = pinned()
    assert url == "https://github.com/chris01-byte/roboterarm-robstride.git"
    assert re.fullmatch(r"[0-9a-f]{40}", version), "a branch or a short commit can change under HomeMy's feet"


def test_no_package_of_the_arm_is_copied_in_here():
    copies = {n for n in packages(REPO / "src") if n.startswith("roboterarm_") or n == "homemy_gripper"}
    assert not copies, f"{sorted(copies)} belong to the arm repository"


def ask_the_arm_repository():
    """The pinned commit lies on the arm's main, and no package has the name of one in here."""
    url, version = pinned()
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["git", "clone", "-q", "--single-branch", "--branch", "main", url, folder], check=True)
        on_main = subprocess.run(["git", "-C", folder, "merge-base", "--is-ancestor", version, "origin/main"])
        assert on_main.returncode == 0, f"{version} is not on the main of the arm repository"
        subprocess.run(["git", "-C", folder, "checkout", "-q", version], check=True)
        double = packages(Path(folder) / "src") & packages(REPO / "src")
        assert not double, f"{sorted(double)} exist in both repositories, colcon would not build them together"


if __name__ == "__main__":
    checks = [test_the_commit_is_a_full_one, test_no_package_of_the_arm_is_copied_in_here]
    for check in checks + ([ask_the_arm_repository] if "--online" in sys.argv else []):
        check()
        print("ok", check.__name__)
