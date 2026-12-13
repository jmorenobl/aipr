"""Text rendering of a procedure's flow graph."""

from aipr.model import Procedure, Step


def _flow(step: Step) -> str:
    if step.branches:
        return ", ".join(f"{label} -> {target}" for label, target in step.branches)
    return f"-> {step.next_step}" if step.next_step else ""


def _line(step: Step) -> str:
    return f"{step.name} [{step.kind}] {_flow(step)}".rstrip()


_END_STEP = "end"
_MERMAID_END_NODE = "End"


def _mermaid_target(target: str) -> str:
    """The end is drawn as the node End, so the id never collides with Mermaid's reserved word."""
    return _MERMAID_END_NODE if target == _END_STEP else target


def _mermaid_edges(step: Step) -> list[str]:
    if step.branches:
        return [
            f"    {step.name} -->|{label}| {_mermaid_target(target)}"
            for label, target in step.branches
        ]
    if step.next_step:
        return [f"    {step.name} --> {_mermaid_target(step.next_step)}"]
    return []


def _reaches_end(step: Step) -> bool:
    targets = [target for _, target in step.branches]
    if step.next_step:
        targets.append(step.next_step)
    return _END_STEP in targets


def render_mermaid_graph(procedure: Procedure) -> str:
    """A Mermaid flowchart with one edge per transition; branch edges carry their label."""
    lines = ["flowchart TD"]
    for step in procedure.steps:
        lines.extend(_mermaid_edges(step))
    if any(_reaches_end(step) for step in procedure.steps):
        lines.append(f"    {_MERMAID_END_NODE}([end])")
    return "\n".join(lines)


def render_text_graph(procedure: Procedure) -> str:
    """One line per step: its name, its kind and where the flow goes next."""
    return "\n".join(_line(step) for step in procedure.steps)
