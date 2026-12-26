"""No test module may skip itself while it is imported.

The launch_testing plugin of ROS imports every test module to look for launch tests. If one raises pytest's Skipped
there, pytest gives up on the whole folder: "collected 0 items / 1 skipped", and the run stays green. From
2026-12-23 on this hid all tests of homemy_simulation on the build server, which had no MuJoCo.

Use pytestmark = pytest.mark.skipif(...) instead, or importorskip inside the test. Without ROS there is no such
plugin, so a module that needs ROS itself may skip itself.
"""

import ast
import pathlib

SRC = pathlib.Path(__file__).resolve().parents[2]


def skips_on_import(path: pathlib.Path):
    """Packages whose absence makes this module skip itself with pytest.importorskip."""

    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.Expr, ast.Assign)) and isinstance(node.value, ast.Call):
            called = node.value.func
            if getattr(called, "attr", getattr(called, "id", "")) == "importorskip":
                yield ast.literal_eval(node.value.args[0])


def test_no_module_takes_its_whole_folder_with_it():
    found = {path.relative_to(SRC).as_posix(): missing for path in sorted(SRC.glob("homemy_*/test/test_*.py"))
             if (missing := [name for name in skips_on_import(path) if name != "rclpy"])}
    assert found == {}
