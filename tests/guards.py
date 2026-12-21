"""Static scanners for the example's rule that its code holds no key (no tests of their own).

Over every Python file under scripts/ and tests/:

- no file names the CLI's seed variable, in code, a string or a comment, or builds its name from
  string literals (with ``+``, ``str.join`` over literals, or an f-string of literals: each
  constant string expression is folded before it is matched), except tests/conftest.py, and there
  only as a plain string that is the first argument of ``monkeypatch.setenv`` or
  ``monkeypatch.delenv``, and this file, which builds the name once, as ``SEED_VARIABLE``;
- no call passes ``env=`` (a child process gets the inherited environment, unchanged);
- nothing changes ``os.environ``: no item set or deleted, no mutating method, no ``putenv`` or
  ``unsetenv``, no exec or spawn call that takes an environment.

Each scanner takes a root directory and returns one line per offence, so a test can drive it over
the repository and over a tree of planted offenders. The variable's name is built here rather than
written out, so this file does not name it; the scanner allows that one construction, the value
of the module-level ``SEED_VARIABLE`` assignment in tests/guards.py, and no other.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

SEED_VARIABLE = "_".join(("TYPEDSTANDARDS", "SIGNING", "SEED", "B64"))

#: The one file that may name the variable, relative to the scanned root.
SEED_FIXTURE = "tests/conftest.py"
#: This file, which may build the name once, as the value of SEED_VARIABLE.
SEED_GUARD = "tests/guards.py"
SEED_SETTERS = frozenset({"setenv", "delenv"})

ENV_CALLS = frozenset(
    {
        "putenv",
        "unsetenv",
        "execve",
        "execle",
        "execlpe",
        "execvpe",
        "spawnve",
        "spawnle",
        "spawnlpe",
        "spawnvpe",
        "posix_spawn",
        "posix_spawnp",
    }
)
ENVIRON_MUTATORS = frozenset({"update", "pop", "popitem", "setdefault", "clear", "__setitem__", "__delitem__"})
SCANNED = ("scripts", "tests")


def python_files(root: Path) -> Iterator[Path]:
    for directory in SCANNED:
        base = root / directory
        if base.is_dir():
            yield from sorted(path for path in base.rglob("*.py") if "__pycache__" not in path.parts)


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    if isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _is_environ(node: ast.AST) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr == "environ") or (
        isinstance(node, ast.Name) and node.id == "environ"
    )


def _allowed_seed_constants(tree: ast.AST) -> set[int]:
    """The ids of string constants that are the first argument of monkeypatch.setenv/delenv."""
    allowed: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in SEED_SETTERS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "monkeypatch"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == SEED_VARIABLE
        ):
            allowed.add(id(node.args[0]))
    return allowed


def _allowed_seed_construction(tree: ast.AST) -> set[int]:
    """The id of the value of this file's module-level ``SEED_VARIABLE = ...`` assignment."""
    allowed: set[int] = set()
    for node in getattr(tree, "body", []):
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "SEED_VARIABLE"
        ):
            allowed.add(id(node.value))
    return allowed


def fold(node: ast.AST) -> str | None:
    """The string a constant string expression evaluates to, or None: a string literal (adjacent
    literals are one), ``+`` of two such expressions, ``<sep>.join`` over a list or tuple of them,
    and an f-string whose every part is a literal or a plain ``{expression}`` of one."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = fold(node.left), fold(node.right)
        return None if left is None or right is None else left + right
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if isinstance(value, ast.FormattedValue):
                if value.conversion != -1 or value.format_spec is not None:
                    return None
                part = fold(value.value)
            else:
                part = fold(value)
            if part is None:
                return None
            parts.append(part)
        return "".join(parts)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "join"
        and len(node.args) == 1
        and not node.keywords
        and isinstance(node.args[0], (ast.List, ast.Tuple))
    ):
        separator = fold(node.func.value)
        items = [fold(item) for item in node.args[0].elts]
        if separator is None or any(item is None for item in items):
            return None
        return separator.join(item for item in items if item is not None)
    return None


def seed_references(root: Path) -> list[str]:
    """Every line naming the seed variable, or building its name from string literals, outside the
    fixture's setenv and delenv calls and this file's SEED_VARIABLE."""
    found: list[str] = []
    for path in python_files(root):
        where = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(path))
        allowed = _allowed_seed_constants(tree) if where == SEED_FIXTURE else set()
        built = _allowed_seed_construction(tree) if where == SEED_GUARD else set()
        allowed_lines: set[int] = set()
        flagged_lines: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and SEED_VARIABLE in node.value:
                if id(node) in allowed:
                    allowed_lines.add(node.lineno)
                else:
                    found.append(f"{where}:{node.lineno}: a string holds the seed variable's name")
                    flagged_lines.add(node.lineno)
            elif isinstance(node, (ast.BinOp, ast.JoinedStr, ast.Call)) and id(node) not in built:
                value = fold(node)
                if value is not None and SEED_VARIABLE in value and node.lineno not in flagged_lines:
                    found.append(f"{where}:{node.lineno}: builds the seed variable's name from string literals")
                    flagged_lines.add(node.lineno)
        for number, line in enumerate(text.splitlines(), 1):
            if SEED_VARIABLE in line and number not in allowed_lines:
                entry = f"{where}:{number}: names the seed variable"
                if not any(f.startswith(f"{where}:{number}:") for f in found):
                    found.append(entry)
    return found


def env_overrides(root: Path) -> list[str]:
    """Every call that passes ``env=``, and every change to the process environment."""
    found: list[str] = []
    for path in python_files(root):
        where = path.relative_to(root).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if keyword.arg == "env":
                        found.append(f"{where}:{node.lineno}: a call passes env=")
                    elif (
                        keyword.arg is None
                        and isinstance(keyword.value, ast.Dict)
                        and any(isinstance(k, ast.Constant) and k.value == "env" for k in keyword.value.keys)
                    ):
                        found.append(f"{where}:{node.lineno}: a call passes env= through **")
                name = _call_name(node)
                if name in ENV_CALLS:
                    found.append(f"{where}:{node.lineno}: calls {name}")
                if name in ENVIRON_MUTATORS and isinstance(node.func, ast.Attribute) and _is_environ(node.func.value):
                    found.append(f"{where}:{node.lineno}: changes os.environ ({name})")
            targets: list[ast.AST] = []
            if isinstance(node, (ast.Assign, ast.Delete)):
                targets = list(node.targets)
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            for target in targets:
                if isinstance(target, ast.Subscript) and _is_environ(target.value):
                    found.append(f"{where}:{node.lineno}: changes os.environ (item)")
                elif isinstance(target, ast.Attribute) and target.attr == "environ":
                    found.append(f"{where}:{node.lineno}: replaces os.environ")
    return found
