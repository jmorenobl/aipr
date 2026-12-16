"""Whether the run has what a loop header reads when it looks at it; pure, no I/O.

Each problem is "<code>: <message>", or empty when there is none.
"""

from aipr.model import Loop, Procedure


def _pass_keys(procedure: Procedure, loop: Loop) -> set[str]:
    """The keys the body of `loop` writes that are still there when the pass is over.

    What a pass of a nested For writes is lost when that For exits.
    """
    lost = {
        name
        for inner in procedure.loops
        if inner.form == "for" and inner.line > loop.line and inner.exit_line < loop.exit_line
        for name in inner.steps
    }
    return {
        field.name
        for step in procedure.steps
        if step.name in loop.steps and step.name not in lost
        for field in step.produces
    }


def until_problem(procedure: Procedure, loop: Loop, head_keys: set[str]) -> str:
    """Why an Until may find no answer to look at.

    `head_keys` holds the keys every path to the loop carries.
    """
    if loop.until_key in head_keys | _pass_keys(procedure, loop):
        return ""
    return (
        f"unavailable_key: {loop.until} is the Until of Loop {loop.name} "
        "but neither every path to the loop nor a pass of its body produces it"
    )
