"""Repo lint tests: the body stays free of robot names, engines, the brain and containers."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # repo root
PACKAGE = ROOT / "robot_body"  # the code under lint
ROBOT_NAMES = re.compile(r"kcare|aiworker|ffw|xarm|robotis", re.IGNORECASE)  # forbidden in code
FORBIDDEN_IMPORTS = {  # engines and ROS: lazy import inside a backend only
    "mujoco", "isaacsim", "isaaclab", "omni", "pxr", "rclpy", "rospy", "sensor_msgs",
    "geometry_msgs", "std_msgs", "control_msgs", "trajectory_msgs", "serial", "torch",
}
BRAIN_PACKAGE = "robot_agent"  # the brain: the body must not know it


def python_files():
    """All python files of the package."""
    return sorted(PACKAGE.rglob("*.py"))


def top_level_imports(path):
    """Module names imported at import time (module level, not inside functions)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.append(node.module)
    return names, tree


def module_level_nodes(tree):
    """Import nodes that run at import time (not inside a function body)."""
    found = []
    stack = list(tree.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue  # lazy imports inside functions are allowed
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found.append(node)
        stack.extend(ast.iter_child_nodes(node))
    return found


def import_roots(node):
    """First path part of every module an import node pulls in."""
    if isinstance(node, ast.Import):
        return [alias.name.split(".")[0] for alias in node.names]
    if node.level == 0 and node.module:
        return [node.module.split(".")[0]]
    return []


class Lint(unittest.TestCase):
    def test_package_has_files(self):
        self.assertTrue(python_files())

    def test_no_robot_names_in_code(self):
        for path in python_files():
            hit = ROBOT_NAMES.search(path.read_text(encoding="utf-8"))
            self.assertIsNone(hit, f"robot name {hit and hit.group()!r} in {path}")

    def test_no_robot_names_in_file_names(self):
        for path in PACKAGE.rglob("*"):
            self.assertIsNone(ROBOT_NAMES.search(path.name), f"robot name in {path}")

    def test_no_engine_or_ros_import_at_import_time(self):
        for path in python_files():
            _, tree = top_level_imports(path)
            for node in module_level_nodes(tree):
                for root in import_roots(node):
                    self.assertNotIn(root, FORBIDDEN_IMPORTS, f"{root} imported at import time in {path}")

    def test_no_robot_agent_import_anywhere(self):
        for path in python_files():
            names, _ = top_level_imports(path)
            for name in names:
                self.assertNotEqual(name.split(".")[0], BRAIN_PACKAGE, f"brain import in {path}")

    def test_no_dockerfile_or_compose(self):
        skip = {".git", ".venv", "__pycache__"}
        for path in ROOT.rglob("*"):
            if skip & set(path.relative_to(ROOT).parts):
                continue  # ignore tooling folders
            name = path.name.lower()
            bad = name.startswith("dockerfile") or "compose" in name and name.endswith((".yml", ".yaml"))
            self.assertFalse(bad, f"container file {path}: containers belong to the robot repos")


if __name__ == "__main__":
    unittest.main()
