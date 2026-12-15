"""The shape a parsed procedure must have; pure, no I/O."""

from aipr.errors import ProcedureError
from aipr.model import Procedure


def validate_structure(procedure: Procedure) -> None:
    """Refuse a procedure with no Start step."""
    if all(step.kind != "start" for step in procedure.steps):
        raise ProcedureError("error missing_start: the procedure has no Start")
