"""Parsing of procedure.aip and aipr.toml into the model; no I/O, text in, model out."""

import re
import shlex
import tomllib
from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace

from aipr.errors import ProcedureError, config_diagnostic, diagnostic, folder_diagnostic
from aipr.language.card import Card
from aipr.language.clauses import (
    BRANCH,
    CLAUSE_WORDS,
    FIELD,
    UNOPENED,
    StepDraft,
    belongs_in_header,
    card_of,
    clause_of,
)
from aipr.language.cursor import Cursor
from aipr.language.grammar import ALIASES, HEADER_WORDS, LOOP_WORDS, OPENERS, STEP_KINDS, canonical
from aipr.language.lexer import Token, TokenKind, syntax_error, tokenize
from aipr.language.loops import LoopDraft, read_loop_header
from aipr.model import (
    CONTINUE_TARGET,
    Config,
    DecisionModel,
    KindName,
    Loop,
    Procedure,
    Step,
    StepConfig,
)

KEYWORDS = frozenset({*CLAUSE_WORDS, *OPENERS, *ALIASES})
"""Every word that opens something somewhere, in lower case."""
_UNNAMED: frozenset[KindName] = frozenset({"start", "end"})
_NESTED = 2
"""How many loops are open when the innermost one is nested."""
_NAMED_STRING_INSIDE = "a named string is written at top level, not inside a step or a loop"
_NAME_WORD = re.compile(r"[A-Za-z][\w.]*")
_VERSION_WORD = re.compile(r"\d+(?:\.\d+)*")
_BLOCK_ENDERS = {**STEP_KINDS, **LOOP_WORDS}
"""The words that cannot start a clause: they open a step or a loop, so the step is unclosed."""
_CLAUSE_KEYS = {word: word for word in CLAUSE_WORDS}


def _unclosed(name: str, line: int) -> ProcedureError:
    return diagnostic(line, f"unclosed_step: {name}")


def _missing_exit(loop: LoopDraft) -> ProcedureError:
    """A loop inside another may also end by Continue, so only there is it offered."""
    exits = "the last line of its block is Next_Step <step>"
    if loop.parent:
        exits += ", or Continue to end the pass of the loop around it"
    return diagnostic(
        loop.header_line, f"missing_loop_exit: {loop.noun} {loop.name} has no exit line: {exits}"
    )


def named_strings(tokens: tuple[Token, ...]) -> dict[str, str]:
    """Every `name = "text"` of the file, known before reading so a use may precede it."""
    found: dict[str, str] = {}
    for name, sign, text in zip(tokens, tokens[1:], tokens[2:], strict=False):
        if name.kind is TokenKind.WORD and sign.text == "=" and text.kind is TokenKind.STRING:
            found[name.text] = text.value
    return found


def _read_requires(cursor: Cursor, keyword: Token) -> tuple[str, str]:
    """`Requires <interpreter> <version>`, as the words after the keyword say."""
    line = keyword.line
    interpreter = cursor.peek()
    if interpreter is None or cursor.opens() or not _is_name(cursor, interpreter):
        raise syntax_error(line, "expected an interpreter after 'Requires', such as 'python 3.10'")
    name = cursor.advance().text.lower()
    prefix = f"expected a version after 'Requires {name}'"
    version = cursor.peek()
    if version is None or cursor.opens():
        raise syntax_error(line, prefix)
    if version.kind is not TokenKind.WORD or _VERSION_WORD.fullmatch(version.text) is None:
        raise syntax_error(line, f"{prefix}, got '{version.text}'")
    cursor.advance()
    extra = cursor.peek()
    if extra is not None and not cursor.opens():
        raise syntax_error(
            line, f"unexpected '{extra.text}' after 'Requires {name} {version.text}'"
        )
    return name, version.text


def _is_name(cursor: Cursor, token: Token) -> bool:
    return cursor.at_word() and _NAME_WORD.fullmatch(token.text) is not None


class _Reader:
    """Reads the tokens of a procedure: the header, then the steps and loops."""

    def __init__(self, cursor: Cursor) -> None:
        self.cursor = cursor
        self.steps: list[Step] = []
        self.loops: list[Loop] = []
        self.open_loops: list[LoopDraft] = []
        self.requires: list[tuple[str, str]] = []
        self.string_lines: dict[str, int] = {}

    def read(self) -> Procedure:
        cursor = self.cursor
        while cursor.at_named_string():
            self._named_string()
        keyword = cursor.peek()
        if keyword is None or canonical(keyword.text) != "procedure" or not cursor.at_word():
            raise folder_diagnostic("syntax_error: no Procedure header")
        cursor.advance()
        name = cursor.expect_word("a name after 'Procedure'", keyword.line)
        cursor.description(keyword.line)
        self._header()
        while cursor.peek() is not None:
            self._item(_TOP_LEVEL, "a step, a loop or a named string")
        _check_graph(self.steps, self.loops)
        unused = tuple(
            (string, line)
            for string, line in self.string_lines.items()
            if string not in cursor.used_names
        )
        steps = _start_first(self.steps)
        return Procedure(name.text, steps, tuple(self.loops), tuple(self.requires), unused)

    def _header(self) -> None:
        """The clauses under `Procedure`; the header ends at the first step, loop or string."""
        cursor = self.cursor
        while (handler := cursor.lookup(_HEADER_CLAUSES)) is not None:
            handler(self, cursor.advance())

    def _named_string(self) -> None:
        cursor = self.cursor
        name = cursor.advance()
        cursor.advance()
        if self.open_loops:
            raise syntax_error(name.line, _NAMED_STRING_INSIDE)
        if not cursor.at_string():
            raise cursor.expected(f"a string after '{name.text} ='", name.line)
        cursor.advance()
        if name.text in self.string_lines:
            raise diagnostic(
                name.line,
                f"duplicate_name: "
                f"{name.text} is already a named string, defined on line "
                f"{self.string_lines[name.text]}",
            )
        self.string_lines[name.text] = name.line

    def _item(self, registry: Mapping[str, Callable[["_Reader", Token], None]], what: str) -> None:
        """One member of the top level or of a loop body, chosen by its keyword."""
        cursor = self.cursor
        line = cursor.here
        if cursor.at_named_string():
            self._named_string()
            return
        handler = cursor.lookup(registry)
        if handler is None:
            raise cursor.expected(what, line)
        handler(self, cursor.advance())

    def open_step(self, keyword: Token) -> None:
        kind = STEP_KINDS[canonical(keyword.text)]
        draft = self._step_header(keyword, kind)
        if self.open_loops and kind == "start":
            loop = self.open_loops[-1]
            raise diagnostic(
                keyword.line, f"start_in_loop: Start is inside {loop.noun} {loop.name}"
            )
        if self.open_loops and kind == "end":
            loop = self.open_loops[-1]
            raise diagnostic(keyword.line, f"end_in_loop: End is inside {loop.noun} {loop.name}")
        card = card_of(kind, draft.name)
        while not self.cursor.accept("}"):
            self._clause(draft, card)
        if not self.open_loops:
            _refuse_continue(draft)
        self.steps.append(draft.freeze())

    def _step_header(self, keyword: Token, kind: KindName) -> StepDraft:
        cursor = self.cursor
        if cursor.at_word(1):
            cursor.accept_word(("on", "with"))
        # Start and End have no name: a word there is their description, by named string.
        named = cursor.at_word() and (kind not in _UNNAMED or cursor.at_string(1))
        name = cursor.advance().text if named else keyword.text.lower()
        instruction = cursor.description(keyword.line)
        cursor.expect_sign("{", f"'{{' after '{cursor.previous_text}'", keyword.line)
        return StepDraft(kind, name, instruction, keyword.line)

    def _clause(self, draft: StepDraft, card: Card) -> None:
        """One clause of a step: judged by its first word, then read."""
        cursor = self.cursor
        token = cursor.peek()
        if token is None:
            raise _unclosed(draft.name, cursor.last_line)
        if cursor.at_named_string():
            raise syntax_error(token.line, _NAMED_STRING_INSIDE)
        if cursor.lookup(HEADER_WORDS) is not None:
            raise belongs_in_header(token)
        key = self._clause_key(draft, token)
        clause = clause_of(draft.kind, key, token.line)
        card.take(clause.part, clause.shown, clause.once, token.line)
        if key not in UNOPENED:
            cursor.advance()
        clause.read(cursor, draft, token)

    def _clause_key(self, draft: StepDraft, token: Token) -> str:
        """Which clause starts here: a keyword, a field, a branch, or none."""
        cursor = self.cursor
        keyword = cursor.lookup(_CLAUSE_KEYS)
        if keyword is not None:
            return keyword
        if cursor.lookup(_BLOCK_ENDERS) is not None:
            raise _unclosed(draft.name, token.line)
        if cursor.at_word() and cursor.at_sign(":", 1):
            return FIELD
        if cursor.at_word() and cursor.at_sign("->", 1):
            return BRANCH
        raise cursor.expected("a clause or '}'", token.line)

    def open_loop(self, keyword: Token) -> None:
        loop = read_loop_header(self.cursor, keyword)
        loop.first = len(self.steps)
        loop.parent = self.open_loops[-1].name if self.open_loops else ""
        self.open_loops.append(loop)
        while not self.cursor.accept("}"):
            self._body_item(loop)
        self._close_loop(loop)

    def _body_item(self, loop: LoopDraft) -> None:
        """One member of a loop body; the exit line is the last one."""
        cursor = self.cursor
        if cursor.peek() is None:
            raise _unclosed(loop.name, cursor.last_line)
        # A named string is left to be refused for what it is.
        if loop.exit and not cursor.at_named_string():
            what = f"'}}' after the exit line of {loop.noun} {loop.name}"
            raise cursor.expected(what, cursor.here)
        self._item(_LOOP_BODY, "a step, a loop or the loop's exit")

    def _close_loop(self, loop: LoopDraft) -> None:
        body = self.steps[loop.first :]
        if not body:
            raise diagnostic(loop.header_line, f"empty_loop: {loop.noun} {loop.name} has no steps")
        if not loop.exit:
            raise _missing_exit(loop)
        self.steps[loop.first :] = [
            step if step.loop else replace(step, loop=loop.name) for step in body
        ]
        self.loops.append(loop.freeze(tuple(step.name for step in body)))
        self.open_loops.pop()

    def exit_loop(self, keyword: Token) -> None:
        loop = self.open_loops[-1]
        loop.exit = self.cursor.expect_word(f"a step after '{keyword.text}'", keyword.line).text
        loop.exit_line = keyword.line

    def exit_loop_by_continue(self, keyword: Token) -> None:
        """A nested loop may end by Continue, which ends the pass of the loop around it."""
        loop = self.open_loops[-1]
        if len(self.open_loops) < _NESTED:
            raise diagnostic(
                keyword.line,
                f"continue_outside_loop: "
                f"Continue ends {loop.noun} {loop.name}, which is not inside another loop",
            )
        loop.exit = CONTINUE_TARGET
        loop.exit_line = keyword.line

    def read_requires(self, keyword: Token) -> None:
        interpreter, version = _read_requires(self.cursor, keyword)
        if interpreter != "python":
            raise diagnostic(
                keyword.line,
                f"unsupported: Requires {interpreter} "
                f"{version}: aipr runs python scripts only; write Requires python <version>",
            )
        self.requires.append((interpreter, version))

    def skip_descriptions(self, keyword: Token) -> None:
        """Use_When, Do_Not_Use_When and Avoid take the strings after them; none is kept."""
        while self.cursor.has_description():
            self.cursor.description(keyword.line)


def _start_first(steps: list[Step]) -> tuple[Step, ...]:
    """The Start ahead of the other steps, which keep the order of the file."""
    return tuple(sorted(steps, key=lambda step: step.kind != "start"))


def _refuse_header_word(_reader: _Reader, keyword: Token) -> None:
    raise belongs_in_header(keyword)


def _refuse_continue(draft: StepDraft) -> None:
    lines = [draft.continue_line] if draft.continues else []
    lines += [
        line
        for (_, target), line in zip(draft.branches, draft.branch_lines, strict=False)
        if target == CONTINUE_TARGET
    ]
    if lines:
        raise diagnostic(
            min(lines),
            f"continue_outside_loop: Continue in step {draft.name} is outside a loop body",
        )


_HEADER_CLAUSES: Mapping[str, Callable[[_Reader, Token], None]] = {
    "requires": _Reader.read_requires,
    "use_when": _Reader.skip_descriptions,
    "do_not_use_when": _Reader.skip_descriptions,
    "avoid": _Reader.skip_descriptions,
}
_TOP_LEVEL: Mapping[str, Callable[[_Reader, Token], None]] = {
    **dict.fromkeys(STEP_KINDS, _Reader.open_step),
    **dict.fromkeys(LOOP_WORDS, _Reader.open_loop),
    **dict.fromkeys(HEADER_WORDS, _refuse_header_word),
}
_LOOP_BODY: Mapping[str, Callable[[_Reader, Token], None]] = {
    **_TOP_LEVEL,
    "next_step": _Reader.exit_loop,
    "continue": _Reader.exit_loop_by_continue,
}


def _check_graph(steps: list[Step], loops: list[Loop]) -> None:
    known = {step.name for step in steps} | {loop.name for loop in loops} | {"end"}
    if not any(step.kind == "end" for step in steps):
        raise folder_diagnostic("missing_end: the procedure has no End")
    starts = {step.name for step in steps if step.kind == "start"}
    for target, line in _named_targets(steps, loops):
        _check_target(target, line, known, starts)


def _named_targets(steps: list[Step], loops: list[Loop]) -> Iterator[tuple[str, int]]:
    """Every destination that must name a step or a loop, with its line: steps', then loops'."""
    for step in steps:
        for target, line in step.jumps:
            # A branch may say Continue; a Next_Step that does names no step.
            if target != CONTINUE_TARGET or target == step.next_step:
                yield target, line
    for loop in loops:
        if loop.exit != CONTINUE_TARGET:
            yield loop.exit, loop.exit_line


def _check_target(target: str, line: int, known: set[str], starts: set[str]) -> None:
    if target in starts:
        reason = f"{target} is the Start step, and no flow goes to it"
    elif target not in known:
        reason = target
    else:
        return
    raise diagnostic(line, f"unknown_step: {reason}")


def parse_procedure(text: str) -> Procedure:
    """Parse procedure.aip; raises ProcedureError with an AIP diagnostic code."""
    tokens = tokenize(text)
    cursor = Cursor(tokens, KEYWORDS, named_strings(tokens))
    return _Reader(cursor).read()


def _invalid_config(reason: str) -> ProcedureError:
    """A value in aipr.toml with the wrong type or shape."""
    return config_diagnostic(f"invalid_config: {reason}")


def config_syntax_error(reason: str) -> ProcedureError:
    return config_diagnostic(f"syntax_error: {reason}")


def parse_config(text: str) -> Config:
    """Parse aipr.toml into per-step gate configuration."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise config_syntax_error(str(error)) from error
    steps = data.get("steps", {})
    if not isinstance(steps, dict) or not all(isinstance(table, dict) for table in steps.values()):
        raise _invalid_config("steps must be a table of step tables")
    return Config(
        tuple((name, _step_config(name, table)) for name, table in steps.items()),
        _decision_model(data.get("decision_model")),
    )


def _decision_model(model: object) -> DecisionModel | None:
    if model is None:
        return None
    if (
        isinstance(model, dict)
        and set(model) == {"url", "model"}
        and isinstance(model["url"], str)
        and isinstance(model["model"], str)
        and model["url"]
        and model["model"]
    ):
        return DecisionModel(model["url"], model["model"])
    raise _invalid_config("decision_model must be a table with url and model strings")


def _judge_command(table: dict[str, object]) -> str | None:
    judge = table.get("judge")
    if judge is None:
        return None
    if not isinstance(judge, str):
        raise _invalid_config("judge must be a command string")
    try:
        words = shlex.split(judge)
    except ValueError as error:
        raise _invalid_config(f"judge is not a valid command: {error}") from error
    if not words:
        raise _invalid_config("judge must not be empty")
    return judge


def _max_attempts(table: dict[str, object]) -> int | None:
    attempts = table.get("max_attempts")
    if attempts is None:
        return None
    if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 1:
        raise _invalid_config("max_attempts must be a whole number, at least 1")
    return attempts


def _criteria(name: str, table: dict[str, object], judge: str | None) -> str:
    criteria = table.get("criteria", "")
    if not isinstance(criteria, str):
        raise _invalid_config("criteria must be a text")
    if criteria and judge is None:  # only a judge reads them: they would never be checked
        raise _invalid_config(f"{name} has criteria and no judge")
    return criteria


def _pause(table: dict[str, object]) -> bool:
    pause = table.get("pause", False)
    if not isinstance(pause, bool):
        raise _invalid_config("pause must be true or false")
    return pause


_STEP_KEYS = frozenset({"checks", "max_attempts", "judge", "criteria", "pause"})


def _refuse_unknown_keys(name: str, table: dict[str, object]) -> None:
    for key in table:
        if key not in _STEP_KEYS:
            raise _invalid_config(f"{name} has an unknown key: {key}")


def _step_config(name: str, table: dict[str, object]) -> StepConfig:
    _refuse_unknown_keys(name, table)
    checks = table.get("checks", [])
    if not isinstance(checks, list) or not all(isinstance(item, str) for item in checks):
        raise _invalid_config("checks must be a list of paths")
    judge = _judge_command(table)
    return StepConfig(
        checks=tuple(str(item) for item in checks),
        max_attempts=_max_attempts(table),
        judge=judge,
        criteria=_criteria(name, table, judge),
        pause=_pause(table),
    )
