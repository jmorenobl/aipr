"""A cursor over the tokens of procedure.aip: look, advance, require."""

import re
from collections.abc import Callable, Collection, Mapping

from aipr.errors import ProcedureError, diagnostic
from aipr.language.grammar import OPENERS, canonical
from aipr.language.lexer import Token, TokenKind, syntax_error

QUALIFIERS = (":", "=", "->")
"""A word followed by one of these is a name, not a keyword."""


def describe(token: Token | None) -> str:
    """How a diagnostic names the token it found."""
    if token is None:
        return "the end of the file"
    if token.kind is TokenKind.STRING:
        return "a string"
    return f"'{token.text}'"


class Cursor:
    """The tokens of a file, the keywords of the language and the named strings."""

    def __init__(
        self,
        tokens: tuple[Token, ...],
        keywords: Collection[str],
        variables: Mapping[str, str],
    ) -> None:
        self.tokens = tokens
        self.keywords = keywords
        self.variables = variables
        self.used_names: set[str] = set()
        self.pos = 0

    @property
    def last_line(self) -> int:
        return self.tokens[-1].line if self.tokens else 1

    @property
    def here(self) -> int:
        """The line of the next token, or the last line once the tokens are all read."""
        token = self.peek()
        return self.last_line if token is None else token.line

    @property
    def previous_text(self) -> str:
        """The last token consumed, as written."""
        return self.tokens[self.pos - 1].text

    def peek(self, offset: int = 0) -> Token | None:
        index = self.pos + offset
        return self.tokens[index] if index < len(self.tokens) else None

    def advance(self) -> Token:
        token = self.peek()
        if token is None:
            raise syntax_error(self.last_line, "unexpected end of the file")
        self.pos += 1
        return token

    def at_sign(self, text: str, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token.kind is TokenKind.SIGN and token.text == text

    def accept(self, sign: str) -> bool:
        """Consume the sign if it is next."""
        found = self.at_sign(sign)
        self.pos += found
        return found

    def at_word(self, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token.kind is TokenKind.WORD

    def at_string(self, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token.kind is TokenKind.STRING

    def _qualified(self, offset: int) -> bool:
        return any(self.at_sign(sign, offset + 1) for sign in QUALIFIERS)

    def lookup[T](self, registry: Mapping[str, T], offset: int = 0) -> T | None:
        """What the word at the cursor stands for, if it is a keyword of the registry."""
        token = self.peek(offset)
        if token is None or token.kind is not TokenKind.WORD or self._qualified(offset):
            return None
        return registry.get(canonical(token.text))

    def at_named_string(self) -> bool:
        return self.at_word() and self.at_sign("=", 1)

    def opens(self) -> bool:
        """Whether the next token begins a header clause, a step, a loop or a named string."""
        defines_string = self.at_named_string() and self.at_string(2)
        return defines_string or self.lookup(OPENERS) is not None

    def expected(self, what: str, line: int) -> ProcedureError:
        return syntax_error(line, f"expected {what}, got {describe(self.peek())}")

    def expect_sign(self, sign: str, what: str, line: int) -> Token:
        if not self.at_sign(sign):
            raise self.expected(what, line)
        return self.advance()

    def expect_word(self, what: str, line: int, pattern: re.Pattern[str] | None = None) -> Token:
        token = self.peek()
        if token is None or token.kind is not TokenKind.WORD:
            raise self.expected(what, line)
        if pattern is not None and pattern.fullmatch(token.text) is None:
            raise self.expected(what, line)
        return self.advance()

    def expect_path(self, what: str, line: int) -> Token:
        """Any word but a keyword, in whatever case: no file under its folder is spelled so."""
        token = self.peek()
        if token is not None and token.text.lower() in self.keywords:
            raise self.expected(what, line)
        return self.expect_word(what, line)

    def expect_one_of(self, options: Collection[str], what: str, line: int) -> Token:
        """A word that writes one of the options, whatever its case."""
        token = self.accept_word(options)
        if token is None:
            raise self.expected(what, line)
        return token

    def accept_word(self, options: Collection[str]) -> Token | None:
        """Consume the next word if it writes one of the options."""
        token = self.peek()
        if token is None or not self.at_word() or token.text.lower() not in options:
            return None
        if self._qualified(0):
            return None
        return self.advance()

    def _is_capitalized_keyword(self, token: Token) -> bool:
        lowered = token.text.lower()
        return token.text != lowered and lowered in self.keywords

    def require_list_word(self, what: str, line: int) -> None:
        """An element of a list of keys or paths: a keyword written with capitals is not one."""
        token = self.peek()
        if token is None or not self.at_word() or self._is_capitalized_keyword(token):
            raise self.expected(what, line)

    def list_word(self, what: str, line: int) -> Token:
        """Consume the next element of a list of keys or paths."""
        self.require_list_word(what, line)
        return self.advance()

    def comma_separated[T](self, noun: str, opener: str, read_item: Callable[[str], T]) -> list[T]:
        """`<item> {, <item>}`: the list goes on as long as a comma follows an item."""
        items = [read_item(f"{noun} after '{opener}'")]
        while self.accept(","):
            items.append(read_item(f"{noun} after ','"))
        return items

    def has_description(self, offset: int = 0) -> bool:
        """A string, or a word that is no keyword and is not a name, a label or a named string."""
        token = self.peek(offset)
        if token is None:
            return False
        if token.kind is TokenKind.STRING:
            return True
        return (
            token.kind is TokenKind.WORD
            and token.text.lower() not in self.keywords
            and not self._qualified(offset)
        )

    def description(self, line: int) -> str:
        """The optional description: a string, or the name of a named string.

        `line` is that of the clause that uses it, which may be above the name itself.
        """
        if not self.has_description():
            return ""
        token = self.advance()
        if token.kind is TokenKind.STRING:
            return token.value
        if token.text not in self.variables:
            raise diagnostic(
                line,
                f"unknown_name: {token.text} is used where a "
                "string goes, but no named string has that name",
            )
        self.used_names.add(token.text)
        return self.variables[token.text]
