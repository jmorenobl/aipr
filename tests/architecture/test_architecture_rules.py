"""Rules the agent cannot relax: no silenced linters, no I/O in the core.

ruff (pyproject.toml) bans subprocess, argparse and the outer layers inside the core;
these tests stop that ban from being switched off line by line, and check what ruff
does not see.
"""

import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "aipr"
OUTER = ("cli.py", "cli", "adapters", "__main__.py")
ESCAPES = re.compile(r"#\s*(noqa|type:\s*ignore|pragma:\s*no\s*cover|fmt:\s*(off|skip))", re.I)


def _sources() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def _is_core(path: Path) -> bool:
    return path.relative_to(SRC).parts[0] not in OUTER


def test_no_linter_or_coverage_escapes_in_src() -> None:
    found = [
        f"{path.relative_to(SRC)}:{number}: {line.strip()}"
        for path in _sources()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if ESCAPES.search(line)
    ]
    assert found == [], "fix the code instead of silencing the check:\n" + "\n".join(found)


def _core_trees() -> list[tuple[Path, ast.Module]]:
    return [
        (path.relative_to(SRC), ast.parse(path.read_text(encoding="utf-8")))
        for path in _sources()
        if _is_core(path)
    ]


def _writes_to_terminal(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr in {"stdout", "stderr"}
        and isinstance(node.value, ast.Name)
        and node.value.id == "sys"
    )


def test_core_does_not_write_to_stdout_or_stderr() -> None:
    found = [
        f"{name}:{node.lineno}: sys.{node.attr}"
        for name, tree in _core_trees()
        for node in ast.walk(tree)
        if _writes_to_terminal(node) and isinstance(node, ast.Attribute)
    ]
    assert found == [], "only aipr.cli writes to the terminal:\n" + "\n".join(found)


MUTABLE = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)


def _mutable_module_names(tree: ast.Module) -> list[tuple[int, str]]:
    found = []
    for node in tree.body:
        value = node.value if isinstance(node, ast.Assign | ast.AnnAssign) else None
        targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
        if not isinstance(value, MUTABLE):
            continue
        found += [
            (node.lineno, target.id)
            for target in targets
            if isinstance(target, ast.Name) and not target.id.isupper()
        ]
    return found


def test_core_has_no_global_mutable_state() -> None:
    found = [
        f"{name}:{node.lineno}: global statement"
        for name, tree in _core_trees()
        for node in ast.walk(tree)
        if isinstance(node, ast.Global)
    ]
    found += [
        f"{name}:{line}: module-level mutable {target}"
        for name, tree in _core_trees()
        for line, target in _mutable_module_names(tree)
    ]
    assert found == [], "pass state explicitly; constants are UPPER_CASE:\n" + "\n".join(found)
