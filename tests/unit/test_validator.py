import pytest

from aipr.errors import ProcedureError
from aipr.model import Config, Procedure, Step, StepConfig
from aipr.validator import validate_config

PROCEDURE = Procedure("p", (Step("a", "agent"), Step("s", "start")))


def test_config_naming_a_task_agent_is_accepted() -> None:
    validate_config(PROCEDURE, Config((("a", StepConfig()),)))


def test_config_naming_a_non_agent_step_is_refused() -> None:
    with pytest.raises(ProcedureError, match=r"unknown_step: aipr\.toml"):
        validate_config(PROCEDURE, Config((("s", StepConfig()),)))


def test_config_naming_a_missing_step_is_refused() -> None:
    with pytest.raises(ProcedureError, match="unknown_step"):
        validate_config(PROCEDURE, Config((("zzz", StepConfig()),)))
