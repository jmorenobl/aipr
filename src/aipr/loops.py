"""The header of a Loop or a For: its form, its options, its brace."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from aipr.card import Once, series
from aipr.conditions import Condition, read_condition
from aipr.cursor import Cursor
from aipr.errors import ProcedureError
from aipr.grammar import canonical
from aipr.lexer import Token, syntax_error
from aipr.model import Loop

DIGITS = re.compile(r"\d+")
COUNT = "<count>"
"""Stands in the table of forms for the number that opens `Loop name 3 Times`."""
ELSE_OPTIONS = ("else_fail", "else_exit")


@dataclass
class LoopDraft:
    """A Loop block being read: it is not a step, only a name for its first step."""

    name: str
    header_line: int
    form: str = "until"
    until: str = ""
    at_most: int | None = None
    else_exit: bool = False
    first: int = 0
    exit: str = ""
    exit_line: int = 0
    items: str = ""
    item: str = ""
    collect: str = ""
    into: str = ""
    condition: Condition = field(default_factory=Condition)
    parent: str = ""

    @property
    def noun(self) -> str:
        """The word that opened the block, as diagnostics write it."""
        return "For" if self.form == "for" else "Loop"

    def freeze(self, steps: tuple[str, ...]) -> Loop:
        return Loop(
            name=self.name,
            until=self.until,
            at_most=self.at_most or 0,
            else_exit=self.else_exit,
            steps=steps,
            exit=self.exit,
            exit_line=self.exit_line,
            line=self.header_line,
            form=self.form,
            items=self.items,
            item=self.item,
            collect=self.collect,
            into=self.into,
            until_operator=self.condition.operator,
            until_value=self.condition.value,
            until_bar=self.condition.bar,
            parent=self.parent,
        )


def _read_until(cursor: Cursor, draft: LoopDraft) -> None:
    cursor.advance()
    draft.until = cursor.expect_word("a key after 'Until'", draft.header_line).text
    draft.condition = read_condition(cursor, draft.header_line)


def _read_linked_pair(
    cursor: Cursor, line: int, opener: str, first_what: str, link: str, second_what: str
) -> tuple[str, str]:
    """Read `<opener> <first> <link> <second>`, as in `Over items As item`."""
    cursor.advance()
    first = cursor.expect_word(f"{first_what} after '{opener}'", line).text
    cursor.expect_one_of((link.lower(),), f"'{link}' after '{first}'", line)
    second = cursor.expect_word(f"{second_what} after '{link}'", line).text
    return first, second


def _read_over(cursor: Cursor, draft: LoopDraft) -> None:
    draft.items, draft.item = _read_linked_pair(
        cursor, draft.header_line, "Over", "a list", "As", "a name"
    )


def _read_times(cursor: Cursor, draft: LoopDraft) -> None:
    count = cursor.advance().text
    cursor.expect_one_of(("times",), f"'Times' after '{count}'", draft.header_line)
    draft.at_most = int(count)


def _option_at_most(cursor: Cursor, draft: LoopDraft) -> None:
    cursor.advance()
    number = cursor.expect_word("a number after 'At_Most'", draft.header_line, DIGITS)
    if draft.form != "times":  # the count of a Times loop is its cap
        draft.at_most = int(number.text)


def _option_collect(cursor: Cursor, draft: LoopDraft) -> None:
    draft.collect, draft.into = _read_linked_pair(
        cursor, draft.header_line, "Collect", "a key", "Into", "a name"
    )


def _option_else(cursor: Cursor, draft: LoopDraft) -> None:
    draft.else_exit = cursor.advance().text.lower() == "else_exit"


OPTIONS: dict[str, Callable[[Cursor, LoopDraft], None]] = {
    "at_most": _option_at_most,
    "collect": _option_collect,
    "else_fail": _option_else,
    "else_exit": _option_else,
}


@dataclass(frozen=True)
class _Form:
    name: str
    noun: str
    read: Callable[[Cursor, LoopDraft], None]
    options: tuple[str, ...]
    """The options this form takes, in lower case."""


FORMS = {
    ("loop", "until"): _Form("until", "Loop", _read_until, ("at_most", *ELSE_OPTIONS)),
    ("loop", "over"): _Form("over", "Loop", _read_over, ("at_most",)),
    ("loop", COUNT): _Form("times", "Loop", _read_times, ("at_most",)),
    ("for", "over"): _Form("for", "For", _read_over, ("at_most", "collect")),
}
"""The forms of a loop header, by the loop word and the word after its name."""


OPENINGS = {"loop": "'Until', 'Over' or '<n> Times'", "for": "'Over'"}
"""What may follow the name, by the loop word."""


def _either(options: tuple[str, ...]) -> str:
    """The options of a form as a diagnostic lists them: `'A', 'B' or 'C'`."""
    return series([f"'{option.title()}'" for option in options], "or")


def _form_key(cursor: Cursor, word: str) -> tuple[str, str]:
    token = cursor.peek()
    second = token.text.lower() if token is not None and cursor.at_word() else ""
    return word, COUNT if second.isdigit() else second


def _read_options(cursor: Cursor, draft: LoopDraft, form: _Form) -> None:
    once = Once(f"the header of {draft.noun} {draft.name}")
    while cursor.accept(","):
        token = cursor.peek()
        word = canonical(token.text) if token is not None and cursor.at_word() else ""
        if word in ELSE_OPTIONS and form.name != "until":
            raise syntax_error(
                draft.header_line, "Else_Fail and Else_Exit only belong to Loop Until"
            )
        if word not in form.options:
            raise cursor.expected(f"{_either(form.options)} after ','", draft.header_line)
        once.take(word.title(), "else" if word in ELSE_OPTIONS else word, draft.header_line)
        OPTIONS[word](cursor, draft)


def _require_cap(draft: LoopDraft, form: _Form) -> None:
    if draft.at_most:
        return
    if form.name == "times":
        message = "a Loop needs at least one pass"
    elif draft.at_most is None:
        message = f"a {form.noun} needs At_Most to bound it"
    else:
        message = f"{form.noun} {draft.name} has At_Most 0, and a cap is at least 1"
    raise ProcedureError(f"procedure.aip:{draft.header_line}: error missing_cap: {message}")


def read_loop_header(cursor: Cursor, keyword: Token) -> LoopDraft:
    """Read `Loop name … {` or `For name … {`, the keyword already consumed."""
    name = cursor.expect_word(f"a name after '{keyword.text}'", keyword.line)
    word = canonical(keyword.text)
    form = FORMS.get(_form_key(cursor, word))
    if form is None:
        what = f"{OPENINGS[word]} after '{word.title()} {name.text}'"
        raise cursor.expected(what, keyword.line)
    draft = LoopDraft(name.text, keyword.line, form=form.name)
    form.read(cursor, draft)
    _read_options(cursor, draft, form)
    # The header must be whole before its cap is judged: a missing comma is no missing cap.
    before_brace = cursor.previous_text
    cursor.expect_sign("{", f"',' or '{{' after '{before_brace}'", keyword.line)
    _require_cap(draft, form)
    return draft
