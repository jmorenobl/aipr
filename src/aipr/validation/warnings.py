"""Warnings and infos for a valid procedure; pure, no I/O."""

from aipr.errors import Diagnostic, diagnostic_text
from aipr.model import Procedure


def procedure_warnings(procedure: Procedure) -> tuple[Diagnostic, ...]:
    """Warnings and infos for a valid procedure, by line and, within a line, by text."""
    warnings = [
        Diagnostic(
            severity="warning",
            code="decide_reads_nothing",
            message=(
                f"Decide {step.name} has no Read, so the model judges nothing but its questions"
            ),
            file="procedure.aip",
            line=step.line,
        )
        for step in procedure.steps
        if step.kind == "decide" and not step.reads
    ]
    infos = [
        Diagnostic(
            severity="info",
            code="unused_name",
            message=f"{name} is a named string, but nothing uses it",
            file="procedure.aip",
            line=line,
        )
        for name, line in procedure.unused_strings
    ]
    return tuple(
        sorted(warnings + infos, key=lambda found: (found.line or 0, diagnostic_text(found)))
    )
