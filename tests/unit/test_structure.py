import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.structure import validate_structure

END = 'End "Done." {\n}\n'

WITHOUT_START = """
Procedure hello "Say hello."

Task_Agent greet "Say hello." {
  Produce greeting: string "The greeting."
  Next_Step end
}

End "The greeting." {
  Read greeting
}
"""

START = """
Start {
  Next_Step greet
}
"""


def test_a_procedure_without_start_is_missing_start() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(WITHOUT_START))

    assert str(raised.value) == "error missing_start: the procedure has no Start"


def test_a_procedure_with_a_start_is_accepted() -> None:
    validate_structure(parse_procedure(WITHOUT_START + START))


@pytest.mark.parametrize(
    ("block", "kind_and_name"),
    [
        ('Task_Agent greet "Say hello." {\n}', "Task_Agent greet"),
        ('Execute greet "Say hello." {\n  Run_Script scripts/a.py\n}', "Execute greet"),
        (
            'Decide greet "Judge." {\n  Answer_Questions { ok: true_or_false "Ok?" }\n}',
            "Decide greet",
        ),
        ('Aggregate greet "Sum." {\n}', "Aggregate greet"),
    ],
)
def test_a_step_that_does_not_say_where_it_goes_is_missing_next_step(
    block: str, kind_and_name: str
) -> None:
    source = f'Procedure hello "Say hello."\nStart {{\n  Next_Step greet\n}}\n{block}\n{END}'

    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(source))

    assert str(raised.value) == (
        f"procedure.aip:5: error missing_next_step: {kind_and_name} does not say where it goes; "
        "add Next_Step <step>, or Continue in a loop body"
    )


@pytest.mark.parametrize("clauses", ["  Next_Step end\n", ""], ids=["goes_on", "goes_nowhere"])
def test_an_execute_without_run_script_is_missing_clause_first(clauses: str) -> None:
    block = f'Execute publish "Publish." {{\n{clauses}}}'
    source = f'Procedure hello "Say hello."\nStart {{\n  Next_Step publish\n}}\n{block}\n{END}'

    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(source))

    assert str(raised.value) == (
        "procedure.aip:5: error missing_clause: Execute publish has no Run_Script"
    )


def test_a_start_that_does_not_say_where_it_goes_is_missing_next_step() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(f'Procedure hello "Say hello."\nStart {{\n}}\n{END}'))

    assert str(raised.value) == (
        "procedure.aip:2: error missing_next_step: "
        "Start does not say where it goes; add Next_Step <step>"
    )


@pytest.mark.parametrize(
    ("reads", "count"),
    [("", "no key"), ("  Read a, b\n", "2 keys")],
    ids=["no_read", "two_keys"],
)
def test_a_route_that_does_not_read_one_key_is_route_reads_one(reads: str, count: str) -> None:
    block = f'Route by_tone "Branch." {{\n{reads}  true -> end\n}}'
    source = f'Procedure hello "Say hello."\nStart {{\n  Next_Step by_tone\n}}\n{block}\n{END}'

    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(source))

    assert str(raised.value) == (
        f"procedure.aip:5: error route_reads_one: Route by_tone reads {count}, "
        "and a Route reads one answer"
    )


@pytest.mark.parametrize(
    ("branches", "line"),
    [
        ("  true -> end\n  true -> end\n", 8),
        ("  true -> end\n  false -> end\n  true -> end\n", 9),
    ],
    ids=["next_to_the_first", "after_another_label"],
)
def test_a_second_branch_for_a_label_is_duplicate_branch(branches: str, line: int) -> None:
    block = f'Route by_tone "Branch." {{\n  Read ok\n{branches}}}'
    source = f'Procedure hello "Say hello."\nStart {{\n  Next_Step by_tone\n}}\n{block}\n{END}'

    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(source))

    assert str(raised.value) == (
        f"procedure.aip:{line}: error duplicate_branch: true already has a branch in by_tone"
    )


def test_a_route_that_reads_two_keys_is_reported_before_its_duplicate_branch() -> None:
    block = 'Route by_tone "Branch." {\n  Read a, b\n  true -> end\n  true -> end\n}'
    source = f'Procedure hello "Say hello."\nStart {{\n  Next_Step by_tone\n}}\n{block}\n{END}'

    with pytest.raises(ProcedureError, match="route_reads_one"):
        validate_structure(parse_procedure(source))


@pytest.mark.parametrize(
    "block",
    [
        'Loop again 2 Times {\n  Task_Agent a "A." {\n    Continue\n  }\n  Next_Step end\n}',
        'Route again "Which." {\n  Read ok\n  true -> end\n}',
    ],
)
def test_a_continue_a_route_and_an_end_need_no_next_step(block: str) -> None:
    source = f'Procedure hello "Say hello."\nStart {{\n  Next_Step again\n}}\n{block}\n{END}'

    validate_structure(parse_procedure(source))
