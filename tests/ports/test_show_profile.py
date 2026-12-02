"""`ports show --profile FILE`: the slot comes from the robot's profile (ports.slot), so a Makefile need not copy it."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOY_PROFILE = ROOT / "tests" / "fixtures" / "toy_robot" / "profile" / "toy.yaml"


def show(*args):
    """Run `python -m robot_body.ports show ARGS` from the repo root."""
    return subprocess.run([sys.executable, "-m", "robot_body.ports", "show", *args], cwd=ROOT, capture_output=True, text=True)


def test_profile_slot_gives_the_same_ports_as_the_explicit_slot():
    by_profile = show("--profile", str(TOY_PROFILE), "--distro", "humble", "--field", "api")
    assert by_profile.returncode == 0, by_profile.stderr
    assert by_profile.stdout == show("--slot", "2", "--distro", "humble", "--field", "api").stdout == "8021\n"


def test_neither_slot_nor_profile_is_an_error():
    assert show("--distro", "humble").returncode != 0


def test_profile_without_a_slot_is_an_error(tmp_path):
    bare = tmp_path / "bare.yaml"
    bare.write_text("name: bare\nports: {}\n")
    assert show("--profile", str(bare), "--distro", "humble").returncode != 0
