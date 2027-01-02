"""Acceptance tests of features/graph_json.feature: the flow graph as JSON."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pytest_bdd import parsers, scenario, then, when

from aipr import api

if TYPE_CHECKING:
    from tests.acceptance.conftest import Library, World

FEATURE = "../../features/graph_json.feature"


@scenario(FEATURE, "Steps, branches and gates")
def test_grj_001() -> None: ...


@scenario(FEATURE, "A loop has its own entry, its edges and its steps")
def test_grj_002() -> None: ...


@scenario(
    FEATURE,
    "A Route says which edge its confidence takes, and Continue goes back to the loop",
)
def test_grj_003() -> None: ...


@scenario(FEATURE, "A script says its arguments, and a read is the whole path as written")
def test_grj_006() -> None: ...


@scenario(FEATURE, "The library gives the graph the CLI prints")
def test_grj_004() -> None: ...


@scenario(
    FEATURE,
    "A loop inside another names its parent, and its Continue exit goes to that loop",
)
def test_grj_005() -> None: ...


@dataclass(frozen=True)
class LibraryGraph:
    """What the library gave for a loaded procedure."""

    loaded: api.LoadedProcedure
    graph: api.JsonObject


@then("the output is this JSON object:")
def _output_is_object(world: "World", docstring: str) -> None:
    try:
        printed = json.loads(world.outcome.stdout)
    except json.JSONDecodeError:
        printed = None
    assert printed == json.loads(docstring), world.outcome.output


@when(
    parsers.re(r'^I get the graph of "(?P<name>[^"]+)" through the library$'),
    target_fixture="library_graph",
)
def _get_graph(library: "Library", name: str) -> LibraryGraph:
    loaded = api.load(library.root / name)
    return LibraryGraph(loaded=loaded, graph=api.graph(loaded))


@then(
    parsers.re(r'^the library graph is what "aipr (?P<command>[^"]+)" prints$'),
)
def _library_graph_is_printed(world: "World", library_graph: LibraryGraph, command: str) -> None:
    assert library_graph.graph.get("format_version") == 1, library_graph.graph
    outcome = world.invoke(command.split())
    assert outcome.code == 0, outcome.output
    try:
        printed = json.loads(outcome.stdout)
    except json.JSONDecodeError:
        printed = None
    assert printed == library_graph.graph, outcome.output


@scenario(FEATURE, "An agent step says whether aipr.toml pauses it and which files it may open")
def test_grj_007() -> None: ...


@scenario(FEATURE, "A step says its own words, also when its prompt is a file")
def test_grj_008() -> None: ...
