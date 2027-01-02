"""The packages of aipr and what each may import: the map of the code, kept true.

A new package, or a new arrow between two, is a design decision: it gets its line here.
A new module goes in a package; the root holds the entry points and the shared kernel.
"""

import ast
from collections.abc import Iterator
from graphlib import TopologicalSorter
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "aipr"
KERNEL = {
    "envelope",
    "errors",
    "jsonio",
    "model",
    "paths",
    "ports",
    "resources",
    "templates",
}
MAY_IMPORT: dict[str, set[str]] = {
    "kernel": set(),
    "language": {"kernel"},
    "validation": {"kernel"},
    "runs": {"kernel"},
    "loading": {"kernel", "language", "validation", "runs"},
    "execution": {"kernel", "runs"},
    "views": {"kernel", "runs"},
    "authoring": {"kernel", "language"},
    "benchmark": {"kernel", "execution", "validation"},
    "examples": {"kernel"},
    "api": {"kernel", "authoring", "loading", "execution", "runs", "validation", "views"},
    "adapters": {"kernel", "loading", "runs"},
}
# The composition root wires everything, so it has no line above.
UNRESTRICTED = {"cli", "__main__"}


def _node(name: str) -> str:
    return "kernel" if name in KERNEL else name


def _modules() -> Iterator[tuple[Path, str]]:
    """Every module of aipr with the package, or root module, it belongs to."""
    for path in sorted(SRC.rglob("*.py")):
        inside = path.relative_to(SRC)
        if inside.name != "__init__.py" or len(inside.parts) > 1:
            yield inside, _node(inside.with_suffix("").parts[0])


def _imported(tree: ast.Module) -> Iterator[tuple[int, str]]:
    """The line and the package of every import of aipr, wherever in the module it is."""
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module == "aipr":
            names = [f"aipr.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        for name in names:
            root, _, rest = name.partition(".")
            if root == "aipr":
                yield node.lineno, _node(rest.partition(".")[0])


def test_every_module_belongs_to_a_known_package() -> None:
    known = set(MAY_IMPORT) | UNRESTRICTED
    found = [str(path) for path, package in _modules() if package not in known]
    assert found == [], "put it in a package, or add the package to MAY_IMPORT:\n" + "\n".join(
        found
    )


def test_packages_import_only_what_the_map_allows() -> None:
    found = [
        f"{path}:{line}: {package} may not import {target or 'aipr itself'}"
        for path, package in _modules()
        if package in MAY_IMPORT
        for line, target in _imported(ast.parse((SRC / path).read_text(encoding="utf-8")))
        if target != package and target not in MAY_IMPORT[package]
    ]
    assert found == [], "dependencies follow MAY_IMPORT:\n" + "\n".join(found)


def test_the_map_has_no_cycles() -> None:
    TopologicalSorter(MAY_IMPORT).prepare()
