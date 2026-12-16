import pytest

from aipr.parser import parse_procedure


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
