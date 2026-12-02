"""Two conftest.py files without packages clash on old pytest (6.2.5 in the containers): nobody may `import conftest`."""
import re
from pathlib import Path

TESTS = Path(__file__).resolve().parent
IMPORT_CONFTEST = re.compile(r"^\s*(from|import)\s+conftest\b", re.M)


def test_no_test_module_imports_conftest_by_name():
    """Helpers live in uniquely named modules; `from conftest import x` picks the wrong file when two exist."""
    offenders = [str(p.relative_to(TESTS)) for p in sorted(TESTS.rglob("*.py"))
                 if p.name != Path(__file__).name and IMPORT_CONFTEST.search(p.read_text())]
    assert offenders == [], f"import helpers from a named module, not conftest: {offenders}"
