"""Text rendering of a procedure's flow graph."""

from aipr.model import Procedure, Step


def _flow(step: Step) -> str:
    if step.branches:
        return ", ".join(f"{label} -> {target}" for label, target in step.branches)
    return f"-> {step.next_step}" if step.next_step else ""


def _line(step: Step) -> str:
    return f"{step.name} [{step.kind}] {_flow(step)}".rstrip()


def render_text_graph(procedure: Procedure) -> str:
    """One line per step: its name, its kind and where the flow goes next."""
    return "\n".join(_line(step) for step in procedure.steps)
