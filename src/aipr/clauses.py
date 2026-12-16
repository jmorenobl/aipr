"""The clauses of a step block: one handler per keyword, chosen from a registry."""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field

from aipr.conditions import NUMBER, read_condition
from aipr.cursor import Cursor, describe
from aipr.errors import ProcedureError
from aipr.grammar import HEADER_WORDS, canonical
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

    def freeze(self) -> Step:
        return Step(
            name=self.name,
            kind=self.kind,
            instruction=self.instruction,
            reads=tuple(self.reads),
            produces=tuple(self.produces),
            next_step=self.next_step,
            script=self.script,
            branches=tuple(self.branches),
            reads_line=self.reads_line,
            uses=tuple(self.uses),
            prompt_file=self.prompt_file,
            next_line=self.next_line,
            branch_lines=tuple(self.branch_lines),
            continues=self.continues,
            aggregations=tuple(self.aggregations),
            line=self.line,
            confidence_below=self.confidence_below,
            confidence_target=self.confidence_target,
            confidence_line=self.confidence_line,
            questions=tuple(self.questions),
            references=tuple(self.references),
            history=self.history,
            script_line=self.script_line,
            prompt_line=self.prompt_line,
            uses_lines=tuple(self.uses_lines),
        )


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
    return Field(name.text, kind, cursor.description(line), labels, line)


def _read(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    keys = cursor.comma_separated(
        "a key", keyword.text, lambda what: cursor.list_word(what, keyword.line).text
    )
    draft.reads.extend(keys)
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


def _produce(cursor: Cursor, draft: StepDraft, keyword: Token) -> None:
    if draft.kind not in UNTYPED_PRODUCERS:
        _require_type(cursor, draft.name, keyword.line)
        draft.produces.append(read_field(cursor, keyword.line, keyword.text))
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


def _header_word(_cursor: Cursor, _draft: StepDraft, keyword: Token) -> None:
    raise belongs_in_header(keyword)


BLOCK_CLAUSES: Mapping[str, Handler] = {
    "read": _read,
    "input": _read,
    "produce": _produce,
    "next_step": _next_step,
    "use": _use,
    "prompt": _prompt,
    "run_script": _run_script,
    "continue": _continue,
    "when": _when,
    "confidence_below": _confidence_below,
    **dict.fromkeys(HEADER_WORDS, _header_word),
}
"""The clauses every step block takes, by canonical keyword."""

KIND_CLAUSES: Mapping[str, Mapping[str, Handler]] = {
    "start": {"input": _input},
    "aggregate": {"aggregations": _aggregations},
    "decide": {"answer_questions": _questions, "history": _history},
}
"""The clauses only some kinds of step take, or take differently."""

CLAUSE_WORDS = frozenset(
    {*BLOCK_CLAUSES, *(word for extra in KIND_CLAUSES.values() for word in extra)}
)


def clauses_of(kind: str) -> Mapping[str, Handler]:
    return {**BLOCK_CLAUSES, **KIND_CLAUSES.get(kind, {})}
