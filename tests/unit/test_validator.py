import pytest

from aipr.errors import ProcedureError
from aipr.model import Config, Field, Procedure, Step, StepConfig
from aipr.validator import validate_config, validate_reads

PROCEDURE = Procedure("p", (Step("a", "agent"), Step("s", "start")))


def _flow(reads: tuple[str, ...]) -> Procedure:
    return Procedure(
        "p",
        (
            Step("start", "start", produces=(Field("name", "string"),), next_step="hello"),
            Step("hello", "agent", reads=reads, reads_line=9, next_step="end"),
            Step("end", "end"),
        ),
    )


def test_config_naming_a_task_agent_is_accepted() -> None:
    validate_config(PROCEDURE, Config((("a", StepConfig()),)))


def test_config_naming_a_non_agent_step_is_refused() -> None:
    with pytest.raises(ProcedureError, match=r"unknown_step: aipr\.toml"):
        validate_config(PROCEDURE, Config((("s", StepConfig()),)))


def test_config_naming_a_missing_step_is_refused() -> None:
    with pytest.raises(ProcedureError, match="unknown_step"):
        validate_config(PROCEDURE, Config((("zzz", StepConfig()),)))


def test_reading_a_produced_key_is_accepted() -> None:
    validate_reads(_flow(("name",)))


def test_reading_an_unproduced_key_is_refused_with_its_line() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:9: error unknown_key: mood"):
        validate_reads(_flow(("name", "mood")))
