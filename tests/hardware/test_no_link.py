"""The hardware module must never reach a real link."""
import pathlib
import re

PKG = pathlib.Path(__file__).resolve().parents[2] / "robot_body" / "backend"
BAD = re.compile(r"^\s*(import|from)\s+(rclpy|serial|socket|requests|urllib|subprocess)\b", re.M)


def test_hardware_files_import_no_link_library():
    for name in ("hardware.py", "transport.py", "safety.py"):
        assert not BAD.search((PKG / name).read_text()), name
