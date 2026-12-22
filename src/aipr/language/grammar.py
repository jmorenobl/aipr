"""The words of procedure.aip that open something, with their aliases."""

ALIASES = {
    "reads": "read",
    "produces": "produce",
    "return": "produce",
    "output": "produce",
    "next": "next_step",
    "go_to": "next_step",
    "run": "run_script",
    "script": "run_script",
    "template": "prompt",
    "uses": "use",
    "asset": "use",
    "reference": "use",
    "trigger_when": "use_when",
    "anti_pattern": "avoid",
    "task": "task_agent",
    "agent_task": "task_agent",
    "questions": "answer_questions",
    "for_each": "for",
    "next_pass": "continue",
    "max": "at_most",
}
"""Each alias and the canonical word it stands for."""

STEP_KINDS = {
    "start": "start",
    "task_agent": "agent",
    "execute": "script",
    "route": "route",
    "aggregate": "aggregate",
    "decide": "decide",
    "end": "end",
}
"""The canonical word that opens each kind of step, and the kind."""

LOOP_WORDS = {"loop": "loop", "for": "for"}

HEADER_WORDS = {
    "requires": "Requires",
    "use_when": "Use_When",
    "do_not_use_when": "Do_Not_Use_When",
    "avoid": "Avoid",
}
"""The clauses of the header, with the name each is called in a diagnostic."""

OPENERS = {**STEP_KINDS, **LOOP_WORDS, **HEADER_WORDS}
"""What may begin something at the top level of the file."""


def canonical(word: str) -> str:
    """The canonical keyword a word writes, whatever its case and alias."""
    lowered = word.lower()
    return ALIASES.get(lowered, lowered)
