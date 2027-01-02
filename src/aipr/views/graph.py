"""Text and Mermaid rendering of a procedure's flow graph."""

from dataclasses import dataclass

from aipr.model import CONTINUE_TARGET, Config, JsonObject, JsonValue, Loop, Procedure, Step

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


@dataclass(frozen=True)
class Edge:
    """One transition of the flow: where it leaves, where it goes and how it is taken."""

    source: str
    target: str
    kind: str
    """`next`, `branch`, `confidence`, `body` or `exit`."""
    label: str | None = None


def _transitions(step: Step) -> list[Edge]:
    """The edges leaving a step, in the order they are written."""
    if step.branches:
        check = (
            [
                Edge(
                    step.name,
                    _resolve(step, step.confidence_target),
                    "confidence",
                    f"Confidence_Below {step.confidence_below:g}",
                )
            ]
            if step.confidence_target
            else []
        )
        branches = [
            Edge(step.name, _resolve(step, target), "branch", label)
            for label, target in step.branches
        ]
        return [*check, *branches]
    if step.continues:
        return [Edge(step.name, step.loop, "next")]
    if step.next_step:
        return [Edge(step.name, _resolve(step, step.next_step), "next")]
    return []


def _text_flow(step: Step) -> str:
    return ", ".join(
        f"{edge.label} -> {edge.target}" if edge.label else f"-> {edge.target}"
        for edge in _transitions(step)
    )


def _text_line(step: Step) -> str:
    return f"{step.name} [{step.kind}] {_text_flow(step)}".rstrip()


def _loop_exit(procedure: Procedure, loop: Loop) -> str:
    """Continue as a loop exit ends the pass of the loop around it, so it points at that loop."""
    if loop.exit != CONTINUE_TARGET:
        return loop.exit
    parent = procedure.parent_loop(loop)
    return parent.name if parent else loop.exit


def _loop_text_line(procedure: Procedure, loop: Loop) -> str:
    first = procedure.first_element(loop)
    kind = "for" if loop.form == "for" else "loop"
    return (
        f"{loop.name} [{kind}] {loop_label(loop)} -> {first}, exit -> {_loop_exit(procedure, loop)}"
    )


def _loops_starting_at(procedure: Procedure, step_name: str) -> list[Loop]:
    """Loops whose body opens at the step, outermost first (the order they are written in)."""
    starting = [loop for loop in procedure.loops if loop.steps and loop.steps[0] == step_name]
    return sorted(starting, key=lambda loop: loop.line)


def _mermaid_target(target: str) -> str:
    """The end is drawn as the node End, so the id never collides with Mermaid's reserved word."""
    return _MERMAID_END_NODE if target == _END_STEP else target


def _loop_edges(procedure: Procedure, loop: Loop) -> list[Edge]:
    body = [Edge(loop.name, procedure.first_element(loop), "body")] if loop.steps else []
    return [*body, Edge(loop.name, _loop_exit(procedure, loop), "exit")]


def _edges_at(procedure: Procedure, step: Step) -> list[Edge]:
    """The edges drawn where a step is: those of the loops it opens, then its own."""
    edges: list[Edge] = []
    for loop in _loops_starting_at(procedure, step.name):
        edges.extend(_loop_edges(procedure, loop))
    edges.extend(_transitions(step))
    return edges


def _all_edges(procedure: Procedure) -> list[Edge]:
    """The one walk over the flow that every graph format draws its edges from."""
    return [edge for step in procedure.steps for edge in _edges_at(procedure, step)]


def _mermaid_edge(edge: Edge) -> str:
    label = "exit" if edge.kind == "exit" else edge.label
    arrow = f"-->|{label}|" if label else "-->"
    return f"    {edge.source} {arrow} {_mermaid_target(edge.target)}"


def _mermaid_loop_block(procedure: Procedure, loop: Loop) -> list[str]:
    """The subgraph of a loop; nested loops are subgraphs where their body is written."""
    word = loop.word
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


def render_mermaid_graph(procedure: Procedure) -> str:
    """A Mermaid flowchart with one edge per transition; loops are subgraphs of nodes."""
    lines = ["flowchart TD"]
    for step in procedure.steps:
        for loop in _loops_starting_at(procedure, step.name):
            if procedure.parent_loop(loop) is None:
                lines.extend(_mermaid_loop_block(procedure, loop))
        lines.extend(_mermaid_edge(edge) for edge in _edges_at(procedure, step))
    if any(edge.target == _END_STEP for edge in _all_edges(procedure)):
        lines.append(f"    {_MERMAID_END_NODE}([end])")
    return "\n".join(lines)


def _json_edge(edge: Edge) -> JsonObject:
    return {"from": edge.source, "to": edge.target, "kind": edge.kind, "label": edge.label}


def _gates(config: Config, step: Step) -> list[JsonValue]:
    """The gates an agent step goes through, in the order they run."""
    settings = config.for_step(step.name)
    gates: list[JsonValue] = ["type"]
    if settings.checks:
        gates.append("check")
    if settings.judge:
        gates.append("judge")
    return gates


def _json_node(config: Config, step: Step) -> JsonObject:
    """A step as written: paths and templates are not filled in, since nothing has run."""
    node: JsonObject = {
        "id": step.name,
        "kind": step.kind,
        "loop": step.loop or None,
        "description": step.description,
        "instruction": step.instruction,
        "reads": list(step.reads),
        "produces": [item.name for item in step.produces],
    }
    if step.kind == "script":
        node |= {"script": step.script, "arguments": list(step.arguments)}
    if step.kind == "agent":
        settings = config.for_step(step.name)
        node |= {
            "gates": _gates(config, step),
            "checks": list(settings.checks),
            "judge": settings.judge or None,
            "criteria": settings.criteria or None,
            "pause": settings.pause,
            "references": [path for path, _ in step.references],
        }
    return node


def _loops_as_written(procedure: Procedure) -> list[Loop]:
    """The loops in the order of the file, even when several share a line."""
    position = {step.name: number for number, step in enumerate(procedure.steps)}
    # The parser keeps a loop when it closes: of those that open at one step, the outer comes last.
    outer_first = procedure.loops[::-1]
    return sorted(outer_first, key=lambda loop: position[loop.steps[0]])


def _json_loop(loop: Loop) -> JsonObject:
    """A loop, with each key it reads, gives to its passes or writes; null for what it lacks."""
    return {
        "id": loop.name,
        "form": loop.form,
        "label": loop_label(loop),
        "at_most": loop.at_most,
        "parent": loop.parent or None,
        "until": loop.until or None,
        "items": loop.items or None,
        "item": loop.item or None,
        "collect": loop.collect or None,
        "into": loop.into or None,
    }


def graph_data(procedure: Procedure, config: Config) -> JsonObject:
    """The flow graph as data: nodes, the edges Mermaid draws, in its order, and the loops."""
    nodes: list[JsonValue] = [_json_node(config, step) for step in procedure.steps]
    edges: list[JsonValue] = [_json_edge(edge) for edge in _all_edges(procedure)]
    loops: list[JsonValue] = [_json_loop(loop) for loop in _loops_as_written(procedure)]
    return {
        "format_version": 1,
        "name": procedure.name,
        "nodes": nodes,
        "edges": edges,
        "loops": loops,
    }


def render_text_graph(procedure: Procedure) -> str:
    """One line per step and per loop: name, kind and where the flow goes next."""
    lines: list[str] = []
    for step in procedure.steps:
        lines.extend(
            _loop_text_line(procedure, loop) for loop in _loops_starting_at(procedure, step.name)
        )
        lines.append(_text_line(step))
    return "\n".join(lines)
