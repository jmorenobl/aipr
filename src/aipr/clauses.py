"""The clauses of a step block: one table, by kind of step and by clause."""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field, fields
from typing import Any

from aipr.card import Card, Once, series
from aipr.commands import split_command
from aipr.conditions import NUMBER, read_condition
from aipr.cursor import Cursor, describe
from aipr.errors import ProcedureError
from aipr.grammar import HEADER_WORDS, STEP_KINDS, canonical
from aipr.lexer import Token, syntax_error
from aipr.model import CONTINUE_TARGET, Aggregation, Field, Question, Step

UNTYPED_PRODUCERS = {"aggregate": "aggregate", "decide": "decision"}
"""The step kinds whose Produce names a key without a type, and the type the key gets."""
AGGREGATION_MODES = ("all", "any", "none")
QUESTION_TYPES = ("true_or_false", "choice", "score")
LANGUAGE_TYPES = frozenset(
    {
        *QUESTION_TYPES,
        "decision",
        "aggregation",
        "string",
        "integer",
        "float",
        "number",
        "boolean",
        "list",
        "array",
        "object",
    }
)


@dataclass
class StepDraft:
    """A step being read; turned into a frozen Step when its block closes."""

    kind: str
    name: str
    instruction: str
    line: int
    reads: list[str] = field(default_factory=list)
    produces: list[Field] = field(default_factory=list)
    next_step: str = ""
    script: str = ""
    branches: list[tuple[str, str]] = field(default_factory=list)
    reads_line: int = 0
    uses: list[str] = field(default_factory=list)
    prompt_file: str = ""
    next_line: int = 0
    continues: bool = False
    continue_line: int = 0
    branch_lines: list[int] = field(default_factory=list)
    aggregations: list[Aggregation] = field(default_factory=list)
    confidence_below: float | None = None
    confidence_target: str = ""
    confidence_line: int = 0
    questions: list[Question] = field(default_factory=list)
    references: list[tuple[str, str]] = field(default_factory=list)
    history: bool = False
    script_line: int = 0
    prompt_line: int = 0
    uses_lines: list[int] = field(default_factory=list)
    command: tuple[str, ...] = ()
    command_line: int = 0
    typed_reads: list[Field] = field(default_factory=list)

    def freeze(self) -> Step:
        """The step as parsed: each field Step also has, lists made tuples."""
        kept = {name.name for name in fields(Step)}
        values = {name.name: getattr(self, name.name) for name in fields(self) if name.name in kept}
        return Step(**{key: _frozen(value) for key, value in values.items()})


def _frozen(value: Any) -> Any:
    """A list as a tuple; anything else as it is."""
    return tuple(value) if isinstance(value, list) else value


type Handler = Callable[[Cursor, StepDraft, Token], None]
"""Reads the rest of a clause; the keyword is the token that opened it, already consumed."""


def belongs_in_header(keyword: Token) -> ProcedureError:
    return syntax_error(
        keyword.line,
        f"'{HEADER_WORDS[canonical(keyword.text)]}' belongs in the header, before the first "
        "step: the header is the lines under 'Procedure <name>', and it ends at the first "
        "step, loop or named string",
    )


def read_labels(cursor: Cursor, line: int) -> tuple[str, ...]:
    """`[a, b]`: the opening bracket is next."""
    cursor.advance()
    if cursor.accept("]"):
        return ()
    labels = [cursor.expect_word("a label after '['", line).text]
    while not cursor.accept("]"):
        if not cursor.accept(","):
            raise cursor.expected(f"',' or ']' after the label {labels[-1]}", line)
        labels.append(cursor.expect_word("a label after ','", line).text)
    return tuple(labels)


def _read_type(cursor: Cursor, types: Collection[str], name: str, line: int) -> str:
    """The type after `name:`. Types are not keywords: their case counts."""
    token = cursor.peek()
    if token is None or not cursor.at_word() or token.text not in types:
        raise cursor.expected(f"a type after '{name}:'", line)
    return cursor.advance().text


def read_field(cursor: Cursor, line: int, opener: str) -> Field:
    """`name: type [labels] [description]`, the name being next."""
    name = cursor.expect_word(f"a key after '{opener}'", line)
    cursor.expect_sign(":", f"':' after '{name.text}'", line)
    kind = _read_type(cursor, LANGUAGE_TYPES, name.text, line)
    labels = read_labels(cursor, line) if cursor.at_sign("[") else ()
    return Field(name.text, kind, cursor.description(line), labels, line, name.line)


def _typed_read(cursor: Cursor, path: str, line: int) -> Field:
    """`: type [description]` after the path of a Read, the colon consumed."""
    kind = _read_type(cursor, LANGUAGE_TYPES, path, line)
    if cursor.at_sign("["):
        raise syntax_error(line, f"a Read never lists labels: they go where {path} is produced")
    return Field(path, kind, cursor.description(line), line=line)


def _read(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    def read_item(what: str) -> str:
        path = cursor.list_word(what, keyword.line).text
        if cursor.accept(":"):
            draft.typed_reads.append(_typed_read(cursor, path, keyword.line))
        return path

    draft.reads.extend(cursor.comma_separated("a key", keyword.text, read_item))
    draft.reads_line = keyword.line


def _input(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    draft.produces.append(read_field(cursor, keyword.line, keyword.text))


def _require_type(cursor: Cursor, step: str, line: int) -> None:
    """A key with no colon after it has no type, whatever comes next."""
    key = cursor.peek()
    if key is not None and cursor.at_word() and not cursor.at_sign(":", 1):
        raise ProcedureError(
            f"procedure.aip:{line}: error missing_type: {key.text} is produced in {step} "
            f"without a type; write {key.text}: <type>"
        )


def _produced_fields(cursor: Cursor, draft: StepDraft, line: int, opener: str) -> None:
    """`<field> {, <field>}`: the keys of a Produce, or of a line that continues it."""

    def read_item(what: str) -> Field:
        # Only after a comma: there a keyword is the next clause, not a key without its type.
        if cursor.at_sign(",", -1):
            cursor.require_list_word(what, line)
        _require_type(cursor, draft.name, line)
        return read_field(cursor, line, opener)

    draft.produces.extend(cursor.comma_separated("a key", opener, read_item))


def _produce(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    if draft.kind not in UNTYPED_PRODUCERS:
        _produced_fields(cursor, draft, keyword.line, keyword.text)
        return
    key = cursor.expect_word(f"a key after '{keyword.text}'", keyword.line)
    if cursor.at_sign(":"):
        label = draft.kind.capitalize()
        raise syntax_error(
            keyword.line, f"the Produce of {label} {draft.name} takes a key without a type"
        )
    field_type = UNTYPED_PRODUCERS[draft.kind]
    draft.produces.append(Field(key.text, field_type, line=keyword.line))


def _next_step(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    draft.next_step = cursor.expect_word(f"a step after '{keyword.text}'", keyword.line).text
    draft.next_line = keyword.line


def _path_clause(cursor: Cursor, keyword: Token, name: str) -> str:
    return cursor.expect_word(f"a path after '{name}'", keyword.line).text


def _run_script(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    draft.script = _path_clause(cursor, keyword, "Run_Script")
    draft.script_line = keyword.line


def _command(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    if not cursor.has_description():
        raise cursor.expected("a string after 'Command'", keyword.line)
    draft.command = split_command(cursor.description(keyword.line), draft.name, keyword.line)
    draft.command_line = keyword.line


def _prompt(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    draft.prompt_file = _path_clause(cursor, keyword, "Prompt")
    draft.prompt_line = keyword.line


def _use(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    def read_item(what: str) -> tuple[str, str]:
        return cursor.list_word(what, keyword.line).text, cursor.description(keyword.line)

    for path, described in cursor.comma_separated("a path", "Use", read_item):
        draft.uses.append(path)
        draft.uses_lines.append(keyword.line)
        if path.startswith("references/"):
            draft.references.append((path, described))


def _continue(_cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    draft.continues = True
    draft.continue_line = keyword.line


def branch_target(cursor: Cursor, line: int) -> str:
    """The destination after `->`; `Continue` is the loop's, not a step's."""
    target = cursor.expect_word("a step after '->'", line).text
    return CONTINUE_TARGET if canonical(target) == "continue" else target


def _confidence_below(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    bar = cursor.peek()
    well_formed = (
        bar is not None
        and cursor.at_word()
        and NUMBER.fullmatch(bar.text) is not None
        and cursor.at_sign("->", 1)
        and cursor.at_word(2)
    )
    if bar is None or not well_formed:
        raise syntax_error(
            keyword.line,
            "Confidence_Below needs a bar and a target: Confidence_Below <n> -> <step>",
        )
    cursor.advance()
    cursor.advance()
    draft.confidence_below = float(bar.text)
    draft.confidence_target = branch_target(cursor, keyword.line)
    draft.confidence_line = keyword.line


def read_branch(cursor: Cursor, draft: StepDraft, label: Token, line: int) -> None:
    """`label -> target`, the label consumed; `line` is that of the branch's first word."""
    cursor.expect_sign("->", f"'->' after '{label.text}'", line)
    draft.branches.append((label.text, branch_target(cursor, line)))
    draft.branch_lines.append(line)


def _when(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    label = cursor.expect_word("a value after 'When'", keyword.line)
    read_branch(cursor, draft, label, keyword.line)


def _aggregation(cursor: Cursor) -> Aggregation:
    name = cursor.advance()
    cursor.advance()
    mode = cursor.expect_one_of(
        AGGREGATION_MODES, f"all, any or none after '{name.text}:'", name.line
    )
    source = cursor.expect_word(f"a source after '{mode.text}'", name.line)
    condition = read_condition(cursor, name.line)
    return Aggregation(
        name=name.text,
        mode=mode.text.lower(),
        source=source.text,
        operator=condition.operator,
        value=condition.value,
        bar=float(condition.bar) if condition.bar else None,
        line=name.line,
    )


def _block_open(cursor: Cursor, keyword: Token) -> None:
    cursor.expect_sign("{", f"'{{' after '{keyword.text}'", keyword.line)


def _entry_ahead(cursor: Cursor) -> bool:
    """A word and a colon: the start of an aggregation, a question or a criterion."""
    return cursor.at_word() and cursor.at_sign(":", 1)


def _aggregations(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    _block_open(cursor, keyword)
    while not cursor.accept("}"):
        if not _entry_ahead(cursor):
            token = cursor.peek()
            raise cursor.expected("an aggregation or '}'", token.line if token else keyword.line)
        draft.aggregations.append(_aggregation(cursor))


def _question(cursor: Cursor) -> Question:
    name = cursor.advance()
    cursor.advance()
    kind = _read_type(cursor, QUESTION_TYPES, name.text, name.line)
    labels = read_labels(cursor, name.line) if cursor.at_sign("[") else ()
    instruction = cursor.description(name.line)
    return Question(name.text, kind, labels, instruction, line=name.line)


def _criterion(cursor: Cursor, question: Question) -> Question:
    label = cursor.advance()
    cursor.advance()
    text = cursor.description(label.line)
    return Question(
        question.name,
        question.type,
        question.labels,
        question.instruction,
        (*question.criteria, (label.text, text)),
        question.line,
        (*question.criteria_lines, label.line),
    )


def _criterion_text_ahead(cursor: Cursor) -> bool:
    """Whether what follows `<word> :` is the text of a criterion, not the type of a question.

    A named string for that text is a word that writes no type and is followed by neither
    labels nor an instruction.
    """
    if cursor.at_string(2):
        return True
    word = cursor.peek(2)
    return (
        word is not None
        and cursor.has_description(2)
        and word.text.lower() not in LANGUAGE_TYPES
        and not cursor.at_sign("[", 3)
        and not cursor.at_string(3)
    )


def _questions(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    _block_open(cursor, keyword)
    while not cursor.accept("}"):
        if not _entry_ahead(cursor) or (cursor.at_string(2) and not draft.questions):
            token = cursor.peek()
            raise cursor.expected("a question or '}'", token.line if token else keyword.line)
        if draft.questions and _criterion_text_ahead(cursor):
            draft.questions[-1] = _criterion(cursor, draft.questions[-1])
        else:
            draft.questions.append(_question(cursor))


def _history(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    value = cursor.peek()
    if value is None or not cursor.at_word() or value.text not in ("true", "false"):
        raise syntax_error(
            keyword.line,
            f"expected true or false after '{keyword.text}', got {describe(value)}",
        )
    cursor.advance()
    draft.history = value.text == "true"


def _continued_field(cursor: Cursor, draft: StepDraft, name: Token) -> None:
    """A `key: type` line under a Produce, which adds its keys to it."""
    if not draft.produces:
        raise syntax_error(
            name.line, f"'<key>: <type>' continues a Produce, and {draft.name} has written none"
        )
    _produced_fields(cursor, draft, name.line, name.text)


def _branch(cursor: Cursor, draft: StepDraft, label: Token) -> None:
    cursor.advance()
    read_branch(cursor, draft, label, label.line)


FIELD = "field"
"""The clause no keyword opens: a word followed by ':'."""
BRANCH = "branch"
"""The clause no keyword opens: a word followed by '->'."""
UNOPENED = frozenset({FIELD, BRANCH})
"""Their readers find the first word of the clause still ahead."""

_READ_PART, _KIND_PART, _PRODUCE_PART, _EXIT_PART = 1, 2, 3, 4
_A_FIELD = "<key>: <type>"
_A_BRANCH = "<value> -> <target>"


@dataclass(frozen=True)
class Clause:
    """One clause as one kind of step takes it."""

    read: Handler
    part: int
    shown: str
    once: str = ""
    """The group of which a step writes one clause only; empty when the clause repeats."""
    listed: bool = True
    """Whether the clause is named among those its kind takes."""


_READS = dict.fromkeys(("read", "input"), Clause(_read, _READ_PART, "Read"))
_USES = {"use": Clause(_use, _KIND_PART, "Use")}
_TYPED_PRODUCE = {
    "produce": Clause(_produce, _PRODUCE_PART, "Produce"),
    FIELD: Clause(_continued_field, _PRODUCE_PART, _A_FIELD, listed=False),
}
_KEY_PRODUCE = {"produce": Clause(_produce, _PRODUCE_PART, "Produce", "produce")}
_NEXT = {"next_step": Clause(_next_step, _EXIT_PART, "Next_Step", "exit")}
_EXITS = {**_NEXT, "continue": Clause(_continue, _EXIT_PART, "Continue", "exit")}

KIND_CLAUSES: Mapping[str, Mapping[str, Clause]] = {
    "start": {**dict.fromkeys((FIELD, "input"), Clause(_input, _KIND_PART, _A_FIELD)), **_NEXT},
    "decide": {
        **_READS,
        "answer_questions": Clause(_questions, _KIND_PART, "Answer_Questions", "questions"),
        "history": Clause(_history, _KIND_PART, "History", "history"),
        **_KEY_PRODUCE,
        **_EXITS,
    },
    "route": {
        **_READS,
        "confidence_below": Clause(_confidence_below, _KIND_PART, "Confidence_Below", "confidence"),
        BRANCH: Clause(_branch, _KIND_PART, _A_BRANCH),
        "when": Clause(_when, _KIND_PART, "When", listed=False),
    },
    "aggregate": {
        **_READS,
        "aggregations": Clause(_aggregations, _KIND_PART, "Aggregations", "aggregations"),
        **_KEY_PRODUCE,
        **_EXITS,
    },
    "script": {
        **_READS,
        "run_script": Clause(_run_script, _KIND_PART, "Run_Script", "script"),
        "command": Clause(_command, _KIND_PART, "Command", "command"),
        **_USES,
        **_TYPED_PRODUCE,
        **_EXITS,
    },
    "agent": {
        **_READS,
        "prompt": Clause(_prompt, _KIND_PART, "Prompt", "prompt"),
        **_USES,
        **_TYPED_PRODUCE,
        **_EXITS,
    },
    "end": _READS,
}
"""What each kind of step takes, in the order a diagnostic lists it."""

CLAUSE_WORDS = frozenset(word for table in KIND_CLAUSES.values() for word in table) - UNOPENED

_SHOWN = {key: clause.shown for table in KIND_CLAUSES.values() for key, clause in table.items()}
"""The name of a clause in a kind that does not take it."""
_KIND_WORDS = {kind: word.title() for word, kind in STEP_KINDS.items()}
_STEP_ORDER = "the order of a step is Read, the lines of its kind, Produce, then where it goes"
_ORDERS = {"route": "the order of a Route is Read, then its check and its branches"}


def clause_of(kind: str, key: str, line: int) -> Clause:
    """The clause `key` writes in a step of this kind."""
    taken = KIND_CLAUSES[kind]
    if key in taken:
        return taken[key]
    names = list(dict.fromkeys(clause.shown for clause in taken.values() if clause.listed))
    raise syntax_error(
        line,
        f"'{_SHOWN[key]}' is not a clause of {_KIND_WORDS[kind]}, which takes "
        f"{series(names, 'and')}",
    )


def card_of(kind: str, name: str) -> Card:
    """The card of a step that has written nothing yet."""
    return Card(_ORDERS.get(kind, _STEP_ORDER), Once(name))
