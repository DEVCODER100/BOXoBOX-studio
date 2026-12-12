"""Hard rule: the app talks to RAMEN and BOXoBOX only through their command-line tools."""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
# Anything not on this list fails, so the tools' modules (lexer, parser, ...) cannot slip in.
ALLOWED = set(sys.stdlib_module_names) | {"PySide6", "studio", "pytest", "setuptools"}


def python_files():
    skip = {".venv", "build"}
    files = [p for p in ROOT.rglob("*.py") if not skip & set(p.relative_to(ROOT).parts)]
    assert len(files) > 10
    return files


def imported_modules(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            yield node.module


def test_no_code_imports_ramen_or_boxobox():
    for path in python_files():
        for name in imported_modules(path):
            top = name.split(".")[0]
            assert top not in ("ramen", "boxobox"), f"{path}: imports {name}"
            assert top in ALLOWED, f"{path}: unexpected import {name}"


def test_the_app_has_no_dynamic_imports():
    for path in (ROOT / "src").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for word in ("importlib", "__import__", "sys.path"):
            assert word not in text, f"{path}: uses {word}"
