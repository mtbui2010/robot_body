"""Style lint from the owner rules: line width, function and file length, a comment on meaningful code."""
import ast
import io
import tokenize
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "robot_body"
MAX_COLUMNS = 100  # owner rule: a same-line comment only when the line stays within this
MAX_FUNCTION_LINES = 80
MAX_FILE_LINES = 600
CLUSTER = 3  # statements one comment-only line may cover (one comment per cluster)
HEADER_COVERS = 2  # statements a commented if/for/with header covers inside its body
MIN_COMMENT_SHARE = 0.5 # share of meaningful statements that carry or sit under a comment


def python_files():
    """All python files of the package."""
    return sorted(PACKAGE.rglob("*.py"))


def documented_headers(tree):
    """Line numbers of docstrings and of the def/class headers they document (no comment needed)."""
    covered = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
                    and isinstance(first.value.value, str):
                covered.update(range(first.lineno, first.end_lineno + 1))
                if not isinstance(node, ast.Module):  # the header is explained by its docstring
                    covered.add(node.lineno)
    return covered


def comment_lines(text):
    """Line numbers that hold a comment token (own line or trailing)."""
    found = set()
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT:
            found.add(token.start[0])
    return found


def own_lines(node):
    """The lines a statement owns: a compound statement only up to its body, a simple one entirely."""
    body = getattr(node, "body", None)
    if isinstance(body, list) and body:
        return range(node.lineno, body[0].lineno)  # the header (may span lines)
    return range(node.lineno, node.end_lineno + 1)


def meaningful_statements(tree):
    """Statements that need a comment: not imports, docstrings, documented headers or bare keywords."""
    skip = documented_headers(tree)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.stmt) or node.lineno in skip:
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Pass, ast.Continue, ast.Break)):
            continue
        if isinstance(node, ast.Return) and node.value is None:
            continue
        if isinstance(node, ast.AnnAssign) and node.value is None:  # a bare field declaration
            continue
        if isinstance(node, (ast.Try, ast.ClassDef)):  # a bare `try:` or a class header says little
            continue
        found.append(node)
    return sorted(found, key=lambda n: n.lineno)


def comment_share(path):
    """(meaningful statements, statements covered by a comment).

    Covered = a comment on one of its own lines, or a comment-only line just above it that heads a
    cluster of up to CLUSTER statements with no blank line between."""
    starts, bare = statement_coverage(path)
    return len(starts), len(starts) - len(bare)


def statement_coverage(path):
    """({line: statement}, [lines of statements no comment covers]); a commented compound
    header (if, for, def without docstring, ...) also covers the first statements of its body."""
    text = path.read_text(encoding="utf-8")
    comments = comment_lines(text)
    starts = {node.lineno: node for node in meaningful_statements(ast.parse(text))}
    bare, cover = [], 0
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            cover = 0  # a blank line ends the cluster
        elif stripped.startswith("#"):
            cover = CLUSTER  # a comment-only line heads a new cluster
        elif number in starts:
            node = starts[number]
            own = any(n in comments for n in own_lines(node))
            if not (cover > 0 or own):
                bare.append(number)
            cover = max(cover - 1, 0)
            if own and isinstance(getattr(node, "body", None), list):
                cover = max(cover, HEADER_COVERS)  # the commented header explains its body start
    return starts, bare


class Style(unittest.TestCase):
    def test_lines_are_at_most_100_columns(self):
        for path in python_files():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertLessEqual(len(line), MAX_COLUMNS, f"{path}:{number} is {len(line)} columns")

    def test_files_are_at_most_600_lines(self):
        for path in python_files():
            count = len(path.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(count, MAX_FILE_LINES, f"{path} has {count} lines")

    def test_functions_are_at_most_80_lines(self):
        for path in python_files():
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    size = node.end_lineno - node.lineno + 1
                    self.assertLessEqual(size, MAX_FUNCTION_LINES, f"{path}:{node.name} has {size} lines")

    def test_meaningful_statements_carry_a_comment(self):
        short = []
        for path in python_files():
            meaningful, covered = comment_share(path)
            if meaningful and covered / meaningful < MIN_COMMENT_SHARE:
                short.append(f"{path.relative_to(ROOT)} {covered}/{meaningful}")
        self.assertEqual(short, [], "files below the comment share: " + "; ".join(short))


if __name__ == "__main__":
    unittest.main()
