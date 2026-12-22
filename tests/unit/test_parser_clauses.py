"""Unit tests of the clauses each kind of step takes, their order and their number."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure

TAKES = {
    "Start": "<key>: <type> and Next_Step",
    "Decide": "Read, Answer_Questions, History, Produce, Next_Step and Continue",
    "Route": "Read, Confidence_Below and <value> -> <target>",
    "Aggregate": "Read, Aggregations, Produce, Next_Step and Continue",
    "Execute": "Read, Run_Script, Command, Use, Produce, Next_Step and Continue",
    "Task_Agent": "Read, Prompt, Use, Produce, Next_Step and Continue",
    "End": "Read",
}

CLAUSES = {
    "Read": "Read a",
    "<key>: <type>": "k: string",
    "Produce": "Produce k",
    "Next_Step": "Next_Step end",
    "Continue": "Continue",
    "Answer_Questions": 'Answer_Questions {\n    q: true_or_false "Q?"\n  }',
    "History": "History true",
    "Aggregations": "Aggregations {\n    a: all b == c\n  }",
    "Run_Script": "Run_Script scripts/a.py",
    "Command": 'Command "python scripts/a.py"',
    "Use": "Use assets/a.md",
    "Prompt": "Prompt assets/a.md",
    "Confidence_Below": "Confidence_Below 0.5 -> end",
    "<value> -> <target>": "yes -> end",
    "When": "When yes -> end",
}
"""Each clause of the language by the name a diagnostic gives it, and a line that writes it."""


def _listed(kind: str) -> list[str]:
    return TAKES[kind].replace(" and Next_Step", ", Next_Step").replace(" and ", ", ").split(", ")


def _taken(kind: str) -> list[str]:
    """What the kind reads: what it lists, and the spellings the list does not repeat."""
    extra = {"Route": ["When"], "Execute": ["<key>: <type>"], "Task_Agent": ["<key>: <type>"]}
    return _listed(kind) + extra.get(kind, [])


def _step(kind: str, *lines: str) -> str:
    """A procedure whose line 4 is the first of `lines`, inside a loop so Continue may be."""
    body = "".join(f"  {line}\n" for line in lines)
    if kind in ("Start", "End"):
        other = "End {\n}\n" if kind == "Start" else ""
        return f'Procedure p "P."\n\n{kind} {{\n{body}}}\n{other}'
    return (
        f'Procedure p "P."\nLoop l 2 Times {{\n{kind} s {{\n{body}}}\n'
        'Task_Agent t "T." {\n}\nNext_Step end\n}\nEnd {\n}\n'
    )


def _error(text: str) -> str:
    with pytest.raises(ProcedureError) as raised:
        parse_procedure(text)
    return str(raised.value)


def _written(kind: str, name: str) -> list[str]:
    """The lines that write a clause; a continued field needs its Produce first."""
    if name == "<key>: <type>" and kind != "Start":
        return ["Produce j: string", CLAUSES[name]]
    if name == "Produce" and kind in ("Execute", "Task_Agent"):
        return ["Produce k: string"]
    return [CLAUSES[name]]


@pytest.mark.parametrize(
    ("kind", "name"), [(kind, name) for kind in TAKES for name in _taken(kind)]
)
def test_a_kind_reads_each_of_its_clauses(kind: str, name: str) -> None:
    parse_procedure(_step(kind, *_written(kind, name)))


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        (kind, name)
        for kind in TAKES
        for name in CLAUSES
        # `Input` is Read everywhere but in Start, so Read alone is foreign to Start.
        if name not in _taken(kind)
    ],
)
def test_a_clause_of_another_kind_is_refused_with_the_list_of_the_kind(
    kind: str, name: str
) -> None:
    assert _error(_step(kind, CLAUSES[name])) == (
        f"procedure.aip:4: error syntax_error: '{name}' is not a clause of {kind}, "
        f"which takes {TAKES[kind]}"
    )


def test_a_clause_is_refused_before_the_rest_of_it_is_read() -> None:
    assert "is not a clause of End" in _error(_step("End", "Run_Script }"))


@pytest.mark.parametrize("name", ["template", "PROMPT"])
def test_a_refused_clause_is_named_by_its_canonical_keyword(name: str) -> None:
    assert "'Prompt' is not a clause of Execute" in _error(_step("Execute", f"{name} a"))


@pytest.mark.parametrize("kind", [kind for kind in TAKES if kind != "Start"])
def test_input_is_read_outside_start(kind: str) -> None:
    assert parse_procedure(_step(kind, "Input a")).steps[-1 if kind == "End" else 0].reads == ("a",)


def test_input_writes_an_input_of_start() -> None:
    start = parse_procedure(_step("Start", "Input a: string")).step("start")
    assert [field.name for field in start.produces] == ["a"]


_ORDER = "the order of a step is Read, the lines of its kind, Produce, then where it goes"
_PARTS = [
    ["Read a"],
    ["Use assets/a.md"],
    ["Produce k: string"],
    ["Next_Step end"],
]
_PART_NAMES = ["Read", "Use", "Produce", "Next_Step"]
_PAIRS = [(low, high) for low in range(4) for high in range(low + 1, 4)]


@pytest.mark.parametrize(("low", "high"), _PAIRS)
def test_two_parts_in_order_are_read(low: int, high: int) -> None:
    parse_procedure(_step("Task_Agent", *_PARTS[low], *_PARTS[high]))


@pytest.mark.parametrize(("low", "high"), _PAIRS)
def test_two_parts_out_of_order_are_refused(low: int, high: int) -> None:
    assert _error(_step("Task_Agent", *_PARTS[high], *_PARTS[low])) == (
        f"procedure.aip:5: error syntax_error: '{_PART_NAMES[low]}' is written after "
        f"'{_PART_NAMES[high]}': {_ORDER}"
    )


def test_a_route_has_its_own_order() -> None:
    assert _error(_step("Route", "When yes -> end", "Read a")) == (
        "procedure.aip:5: error syntax_error: 'Read' is written after 'When': "
        "the order of a Route is Read, then its check and its branches"
    )


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        ("Start", "Next_Step"),
        ("Decide", "Answer_Questions"),
        ("Decide", "History"),
        ("Decide", "Produce"),
        ("Decide", "Next_Step"),
        ("Decide", "Continue"),
        ("Route", "Confidence_Below"),
        ("Aggregate", "Aggregations"),
        ("Aggregate", "Produce"),
        ("Execute", "Run_Script"),
        ("Execute", "Command"),
        ("Execute", "Next_Step"),
        ("Task_Agent", "Prompt"),
        ("Task_Agent", "Continue"),
    ],
)
def test_a_clause_that_names_one_thing_is_written_once(kind: str, name: str) -> None:
    step = "start" if kind == "Start" else "s"
    message = f"'{name}' is written twice in {step}, which takes it once"

    assert message in _error(_step(kind, CLAUSES[name], CLAUSES[name]))


@pytest.mark.parametrize(
    ("kind", "lines"),
    [
        ("Start", ["a: string", "b: string"]),
        ("Route", ["yes -> end", "no -> end", "When maybe -> end"]),
        ("Execute", ["Read a", "Read b", "Use assets/a.md", "Use assets/b.md"]),
        ("Task_Agent", ["Produce a: string", "Produce b: string", "c: string"]),
    ],
)
def test_a_clause_that_repeats_by_design_is_read_again(kind: str, lines: list[str]) -> None:
    parse_procedure(_step(kind, *lines))


@pytest.mark.parametrize("kind", ["Execute", "Task_Agent"])
def test_a_field_with_no_produce_before_it_is_refused(kind: str) -> None:
    assert _error(_step(kind, "k: string")) == (
        "procedure.aip:4: error syntax_error: '<key>: <type>' continues a Produce, "
        "and s has written none"
    )


@pytest.mark.parametrize(
    ("after", "found"),
    [
        ('Task_Agent b "B." {\n  }', "'Task_Agent'"),
        ("Loop m 2 Times {\n  }", "'Loop'"),
        ("Next_Step end", "'Next_Step'"),
    ],
    ids=["step", "loop", "second_exit"],
)
@pytest.mark.parametrize(
    ("header", "block"),
    [("Loop l 2 Times {", "Loop l"), ("For l Over xs As x, At_Most 2 {", "For l")],
)
def test_nothing_follows_the_exit_line_of_a_loop(
    header: str, block: str, after: str, found: str
) -> None:
    text = f'Procedure p "P."\n{header}\n  Next_Step end\n  {after}\n}}\n'

    assert _error(text) == (
        f"procedure.aip:4: error syntax_error: expected '}}' after the exit line of {block}, "
        f"got {found}"
    )


def test_a_named_string_after_the_exit_line_keeps_its_own_error() -> None:
    text = 'Procedure p "P."\nLoop l 2 Times {\n  Next_Step end\n  s = "x"\n}\n'

    assert "a named string is written at top level" in _error(text)


@pytest.mark.parametrize(
    ("header", "message"),
    [
        (
            "Loop l Until ok, At_Most 2, max 3",
            "'At_Most' is written twice in the header of Loop l, which takes it once",
        ),
        (
            "Loop l Until ok, At_Most 2, Else_Fail, Else_Fail",
            "'Else_Fail' is written twice in the header of Loop l, which takes it once",
        ),
        (
            "Loop l Until ok, At_Most 2, Else_Exit, Else_Fail",
            "'Else_Fail' is written after 'Else_Exit' in the header of Loop l, "
            "which takes one of the two",
        ),
        (
            "For l Over xs As x, At_Most 2, Collect a Into b, Collect a Into c",
            "'Collect' is written twice in the header of For l, which takes it once",
        ),
    ],
)
def test_an_option_of_a_loop_header_is_written_once(header: str, message: str) -> None:
    text = f'Procedure p "P."\n{header} {{\n  Next_Step end\n}}\n'

    assert _error(text) == f"procedure.aip:2: error syntax_error: {message}"
