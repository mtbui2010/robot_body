"""The `python -m robot_body.profile check` command over the fixtures (good, broken, deterministic)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]  # repo root
FIX = ROOT / "tests" / "fixtures" / "profiles"  # fixture profiles (test copies)


def run_check(path, *flags):
    """Run the checker command and return the finished process."""
    cmd = [sys.executable, "-m", "robot_body.profile", "check", str(path), *flags]
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)


def test_first_robot_fixture_has_11_joints_in_state_order():
    done = run_check(FIX / "kcare.yaml", "--json")
    assert done.returncode == 0, done.stderr
    names = [j["name"] for j in json.loads(done.stdout)["joints"]]
    assert len(names) == 11 and names[:3] == ["lift_joint", "head_joint1", "head_joint2"]
    assert names[-1] == "virtual_gripper_joint"


def test_second_robot_fixture_has_19_joints():
    done = run_check(FIX / "aiworker.yaml", "--json")
    assert done.returncode == 0, done.stderr
    assert len(json.loads(done.stdout)["joints"]) == 19


def test_at_least_five_broken_fixtures():
    assert len(sorted(FIX.glob("broken_*.yaml"))) >= 5


@pytest.mark.parametrize("path", sorted(FIX.glob("broken_*.yaml")), ids=lambda p: p.stem)
def test_each_broken_fixture_exits_nonzero_with_a_reason(path):
    done = run_check(path)
    assert done.returncode != 0
    assert (done.stdout + done.stderr).strip()  # a reason is printed


def test_output_is_deterministic():
    first = run_check(FIX / "kcare.yaml", "--json").stdout
    second = run_check(FIX / "kcare.yaml", "--json").stdout
    assert first and first == second


def test_ok_run_without_json_prints_summary():
    done = run_check(FIX / "kcare.yaml")
    assert done.returncode == 0 and "11 joints" in done.stdout


def test_missing_file_exits_nonzero():
    assert run_check(FIX / "does_not_exist.yaml").returncode != 0


def test_fixture_facts_are_all_sourced_or_assumed_with_note():
    """Both robot fixtures pass the checker, which enforces source on every fact."""
    for name in ("kcare", "aiworker"):
        assert run_check(FIX / f"{name}.yaml").returncode == 0


def test_aiworker_fixture_records_the_joint_count_mismatch():
    """The fixture says why it has 19 joints while the older action.dim is 17."""
    text = (FIX / "aiworker.yaml").read_text(encoding="utf-8")
    assert "17" in text and "19" in text
