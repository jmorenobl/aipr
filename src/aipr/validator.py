"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from aipr.errors import ProcedureError
from aipr.model import Config, Procedure


def validate_config(procedure: Procedure, config: Config) -> None:
    """Refuse an aipr.toml that configures a step that is not a Task_Agent."""
    agents = {step.name for step in procedure.steps if step.kind == "agent"}
    for name, _ in config.steps:
        if name not in agents:
            raise ProcedureError(f"error unknown_step: aipr.toml: {name} is not a Task_Agent step")
