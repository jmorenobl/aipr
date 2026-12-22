"""A step that produces one name twice is refused at the second key."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.producers import validate_duplicate_producers

START = 'Procedure greet "Greet."\n\nStart "Input." {\n  name: string\n  Next_Step hello\n}\n\n'
END = 'End "Done." {\n}\n'


def _agent(produce: str) -> str:
    step = f'Task_Agent hello "Greet." {{\n  Read name\n  {produce}\n  Next_Step end\n}}\n\n'
    return START + step + END


@pytest.mark.parametrize(
    ("source", "problem"),
    [
        pytest.param(
            _agent("Produce greeting: string, greeting: integer"),
            ":10: error duplicate_producer: greeting is produced twice in hello",
            id="one-produce",
        ),
        pytest.param(
            _agent("Produce greeting: string,\n    greeting: string"),
            ":11: error duplicate_producer: greeting is produced twice in hello",
            id="wrapped-after-a-comma",
        ),
        pytest.param(
            _agent("Produce greeting: string\n  Produce greeting: string"),
            ":11: error duplicate_producer: greeting is produced twice in hello",
            id="two-produces",
        ),
        pytest.param(
            START.replace("name: string\n", "name: string\n  name: string\n").replace(
                "hello", "end"
            )
            + END,
            ":5: error duplicate_producer: name is produced twice in start",
            id="two-inputs",
        ),
    ],
)
def test_key_produced_twice_in_a_step_is_refused_at_the_second(source: str, problem: str) -> None:
    with pytest.raises(ProcedureError, match=problem):
        validate_duplicate_producers(parse_procedure(source))
