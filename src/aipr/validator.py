"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from aipr.model import Procedure


def procedure_warnings(procedure: Procedure) -> tuple[str, ...]:
    """Warnings and infos for a valid procedure, by line.

    Each is "procedure.aip:<line>: <severity> <code>: <text>".
    """
    warnings = [
        (
            step.line,
            f"warning decide_reads_nothing: Decide {step.name} has no Read, "
            "so the model judges nothing but its questions",
        )
        for step in procedure.steps
        if step.kind == "decide" and not step.reads
    ]
    infos = [
        (line, f"info unused_name: {name} is a named string, but nothing uses it")
        for name, line in procedure.unused_strings
    ]
    return tuple(f"procedure.aip:{line}: {text}" for line, text in sorted(warnings + infos))
