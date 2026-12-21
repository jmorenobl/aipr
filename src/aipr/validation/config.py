"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from aipr.errors import config_diagnostic, diagnostic, folder_diagnostic
from aipr.model import Config, Procedure
from aipr.resources import is_unsafe


def validate_requires_declared(procedure: Procedure) -> None:
    """Refuse a procedure that runs a script but declares no Requires in its header."""
    first = next((step for step in procedure.steps if step.kind == "script"), None)
    if first is None or procedure.requires:
        return
    raise diagnostic(
        first.line,
        f"missing_requires: Execute {first.name} runs a "
        "script, but the header declares no Requires; add Requires <interpreter> <version>, "
        "such as Requires python 3.10",
    )


def validate_safe_checks(config: Config) -> None:
    """Refuse a check path that is absolute or climbs out with '..'."""
    for name, settings in config.steps:
        for check in settings.checks:
            if is_unsafe(check):
                raise config_diagnostic(
                    f"unsafe_path: {check} in {name} must be relative to the procedure folder"
                )


def validate_config(procedure: Procedure, config: Config) -> None:
    """Refuse an aipr.toml that configures a step that is not a Task_Agent."""
    agents = {step.name for step in procedure.steps if step.kind == "agent"}
    for name, _ in config.steps:
        if name not in agents:
            raise folder_diagnostic(f"unknown_step: aipr.toml: {name} is not a Task_Agent step")
