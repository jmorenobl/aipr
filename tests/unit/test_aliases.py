import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import CONTINUE_TARGET


@pytest.mark.parametrize("word", ["Agent_Task", "agent_task", "AGENT_TASK"])
def test_agent_task_opens_an_agent_step_in_any_case(word: str) -> None:
    text = (
        'Procedure greet "Greet someone."\n'
        'Start "Input." {\n  Next_Step hello\n}\n'
        f'{word} hello "Greet." {{\n  Next_Step end\n}}\n'
        'End "Done." {\n}\n'
    )

    procedure = parse_procedure(text)

    assert [(step.name, step.kind) for step in procedure.steps][1] == ("hello", "agent")


def _agent_with(clause: str) -> str:
    return (
        'Procedure greet "Greet someone."\n'
        'Start "Input." {\n  Next_Step hello\n}\n'
        f'Task_Agent hello "Greet." {{\n  {clause}\n  Next_Step end\n}}\n'
        'End "Done." {\n}\n'
    )


@pytest.mark.parametrize(
    "word",
    ["Uses", "uses", "USES", "Asset", "asset", "ASSET", "Reference", "reference", "REFERENCE"],
)
def test_an_alias_of_use_names_files_of_either_directory_in_any_case(word: str) -> None:
    text = _agent_with(f'{word} assets/a.md, references/b.md "When to read it."')

    step = parse_procedure(text).steps[1]

    assert (step.uses, step.references) == (
        ("assets/a.md", "references/b.md"),
        (("references/b.md", "When to read it."),),
    )


@pytest.mark.parametrize("word", ["Uses", "Asset", "Reference"])
def test_an_alias_of_use_without_a_path_names_use(word: str) -> None:
    text = _agent_with(word).replace("\n  Next_Step end", "")

    with pytest.raises(ProcedureError, match="expected a path after 'Use', got '}'"):
        parse_procedure(text)


@pytest.mark.parametrize("word", ["Next_Pass", "next_pass", "NEXT_PASS"])
def test_next_pass_ends_a_pass_as_a_clause_and_as_a_branch_target_in_any_case(word: str) -> None:
    text = (
        'Procedure polish "Polish."\n'
        'Start "Input." {\n  Next_Step refine\n}\n'
        "Loop refine 2 Times {\n"
        f'  Route by_good "Improve?" {{\n    true -> {word}\n    false -> improve\n  }}\n'
        f'  Task_Agent improve "Improve." {{\n    {word}\n  }}\n'
        "  Next_Step end\n}\n"
        'End "Done." {\n}\n'
    )

    steps = {step.name: step for step in parse_procedure(text).steps}

    assert (steps["by_good"].branches[0], steps["improve"].continues) == (
        ("true", CONTINUE_TARGET),
        True,
    )


@pytest.mark.parametrize("word", ["Go_To", "go_to", "GO_TO"])
def test_go_to_says_where_a_step_goes_and_where_a_loop_exits_in_any_case(word: str) -> None:
    text = (
        'Procedure polish "Polish."\n'
        f'Start "Input." {{\n  {word} refine\n}}\n'
        "Loop refine 2 Times {\n"
        '  Task_Agent improve "Improve." {\n    Continue\n  }\n'
        f"  {word} end\n}}\n"
        'End "Done." {\n}\n'
    )

    procedure = parse_procedure(text)

    assert (procedure.steps[0].next_step, procedure.loops[0].exit) == ("refine", "end")
