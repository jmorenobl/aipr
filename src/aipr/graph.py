"""Text and Mermaid rendering of a procedure's flow graph."""

from aipr.model import CONTINUE_TARGET, Loop, Procedure, Step

_END_STEP = "end"
_MERMAID_END_NODE = "End"


def loop_label(loop: Loop) -> str:
    """The loop header label, shared by both formats: the loop without 'Loop' or its name."""
    if loop.form == "times":
        return f"{loop.at_most} Times"
    if loop.form == "for":
        collect = f", Collect {loop.collect} Into {loop.into}" if loop.collect else ""
        return f"Over {loop.items} As {loop.item}, At_Most {loop.at_most}{collect}"
    if loop.form == "over":
        return f"Over {loop.items} As {loop.item}, At_Most {loop.at_most}"
    suffix = ", Else_Exit" if loop.else_exit else ""
    return f"Until {loop.until_condition}, At_Most {loop.at_most}{suffix}"


def _resolve(step: Step, target: str) -> str:
    """Continue goes back to the head of the loop, which is named after the loop."""
    return step.loop if target == CONTINUE_TARGET else target


def _transitions(step: Step) -> list[tuple[str, str]]:
    """The (label, target) pairs leaving a step; the label is empty for a plain jump."""
    if step.branches:
        check = (
            [(f"Confidence_Below {step.confidence_below:g}", step.confidence_target)]
            if step.confidence_target
            else []
        )
        return [(label, _resolve(step, target)) for label, target in [*check, *step.branches]]
    if step.continues:
        return [("", step.loop)]
    if step.next_step:
        return [("", _resolve(step, step.next_step))]
    return []


def _text_flow(step: Step) -> str:
    return ", ".join(
        f"{label} -> {target}" if label else f"-> {target}" for label, target in _transitions(step)
    )


def _text_line(step: Step) -> str:
    return f"{step.name} [{step.kind}] {_text_flow(step)}".rstrip()


def _loop_exit(procedure: Procedure, loop: Loop) -> str:
    """Continue as a loop exit ends the pass of the loop around it, so it points at that loop."""
    if loop.exit != CONTINUE_TARGET:
        return loop.exit
    parent = procedure.parent_loop(loop)
    return parent.name if parent else loop.exit


def _first_element(procedure: Procedure, loop: Loop) -> str:
    """The first thing written in the body: a nested loop when it opens the body, else a step."""
    if not loop.steps:
        return ""
    opening = [
        other
        for other in _loops_starting_at_name(procedure, loop.steps[0])
        if other.line > loop.line
    ]
    return opening[0].name if opening else loop.steps[0]


def _loop_text_line(procedure: Procedure, loop: Loop) -> str:
    first = _first_element(procedure, loop)
    kind = "for" if loop.form == "for" else "loop"
    return (
        f"{loop.name} [{kind}] {loop_label(loop)} -> {first}, exit -> {_loop_exit(procedure, loop)}"
    )


def _loops_starting_at_name(procedure: Procedure, step_name: str) -> list[Loop]:
    """Loops whose body opens at the step, outermost first (the order they are written in)."""
    starting = [loop for loop in procedure.loops if loop.steps and loop.steps[0] == step_name]
    return sorted(starting, key=lambda loop: loop.line)


def _loops_starting_at(procedure: Procedure, step: Step) -> list[Loop]:
    return _loops_starting_at_name(procedure, step.name)


def _mermaid_target(target: str) -> str:
    """The end is drawn as the node End, so the id never collides with Mermaid's reserved word."""
    return _MERMAID_END_NODE if target == _END_STEP else target


def _mermaid_edges(step: Step) -> list[str]:
    return [
        f"    {step.name} -->|{label}| {_mermaid_target(target)}"
        if label
        else f"    {step.name} --> {_mermaid_target(target)}"
        for label, target in _transitions(step)
    ]


def _mermaid_loop_edges(procedure: Procedure, loop: Loop) -> list[str]:
    edges = [f"    {loop.name} --> {_first_element(procedure, loop)}"] if loop.steps else []
    edges.append(f"    {loop.name} -->|exit| {_mermaid_target(_loop_exit(procedure, loop))}")
    return edges


def _mermaid_loop_block(procedure: Procedure, loop: Loop) -> list[str]:
    """The subgraph of a loop; nested loops are subgraphs where their body is written."""
    word = "For" if loop.form == "for" else "Loop"
    nested = {
        child.steps[0]: child
        for child in procedure.loops
        if child.steps and procedure.parent_loop(child) == loop
    }
    lines = [
        f'    subgraph {word}_{loop.name} ["{word} {loop.name}"]',
        f'    {loop.name}{{{{"{loop_label(loop)}"}}}}',
    ]
    position = 0
    while position < len(loop.steps):
        child = nested.get(loop.steps[position])
        if child is None:
            lines.append(f"    {loop.steps[position]}")
            position += 1
        else:
            lines.extend(_mermaid_loop_block(procedure, child))
            position += len(child.steps)
    lines.append("    end")
    return lines


def _reaches_end(procedure: Procedure) -> bool:
    targets = [target for step in procedure.steps for _, target in _transitions(step)]
    targets.extend(_loop_exit(procedure, loop) for loop in procedure.loops)
    return _END_STEP in targets


def render_mermaid_graph(procedure: Procedure) -> str:
    """A Mermaid flowchart with one edge per transition; loops are subgraphs of nodes."""
    lines = ["flowchart TD"]
    for step in procedure.steps:
        for loop in _loops_starting_at(procedure, step):
            if procedure.parent_loop(loop) is None:
                lines.extend(_mermaid_loop_block(procedure, loop))
            lines.extend(_mermaid_loop_edges(procedure, loop))
        lines.extend(_mermaid_edges(step))
    if _reaches_end(procedure):
        lines.append(f"    {_MERMAID_END_NODE}([end])")
    return "\n".join(lines)


def render_text_graph(procedure: Procedure) -> str:
    """One line per step and per loop: name, kind and where the flow goes next."""
    lines: list[str] = []
    for step in procedure.steps:
        lines.extend(
            _loop_text_line(procedure, loop) for loop in _loops_starting_at(procedure, step)
        )
        lines.append(_text_line(step))
    return "\n".join(lines)
