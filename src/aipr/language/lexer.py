"""Turns the text of procedure.aip into tokens: pure, the whole file at once, no I/O."""

from dataclasses import dataclass
from enum import Enum

from aipr.errors import ProcedureError, diagnostic

WORD_PUNCTUATION = "_./-"
"""The characters a word has besides letters and digits."""
LONG_SIGNS = ("->", "==", "!=")
SHORT_SIGNS = "{}[],:="
ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}
TRIPLE = '"' * 3
UNTERMINATED = (
    "unterminated string: this quote is never closed; an earlier string may lack its closing quote"
)


class TokenKind(Enum):
    WORD = "word"
    STRING = "string"
    SIGN = "sign"


@dataclass(frozen=True)
class Token:
    """One piece of the file: its class, its text as written, its value and its line."""

    kind: TokenKind
    text: str
    value: str
    line: int
    """From 1; the line of a string is the one of its opening quote."""


def syntax_error(line: int, message: str) -> ProcedureError:
    return diagnostic(line, f"syntax_error: {message}")


class _Scanner:
    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.line = 1

    def scan(self) -> tuple[Token, ...]:
        tokens: list[Token] = []
        while True:
            self._skip_blanks()
            if self.pos >= len(self.text):
                return tuple(tokens)
            tokens.append(self._token())

    def _skip_blanks(self) -> None:
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char == "#":
                self._skip_comment()
                continue
            if not char.isspace():
                return
            self.line += char == "\n"
            self.pos += 1

    def _skip_comment(self) -> None:
        end = self.text.find("\n", self.pos)
        self.pos = len(self.text) if end < 0 else end

    def _token(self) -> Token:
        char = self.text[self.pos]
        if char == '"':
            return self._string()
        long_sign = next((sign for sign in LONG_SIGNS if self.text.startswith(sign, self.pos)), "")
        if long_sign:
            return self._take(TokenKind.SIGN, len(long_sign))
        if self._in_word(self.pos):
            return self._word()
        if char in SHORT_SIGNS:
            return self._take(TokenKind.SIGN, 1)
        raise syntax_error(self.line, f"unexpected character '{char}'")

    def _take(self, kind: TokenKind, length: int) -> Token:
        text = self.text[self.pos : self.pos + length]
        self.pos += length
        return Token(kind, text, text, self.line)

    def _in_word(self, index: int) -> bool:
        char = self.text[index]
        return char.isalnum() or char in WORD_PUNCTUATION

    def _word(self) -> Token:
        end = self.pos
        while end < len(self.text) and self._in_word(end) and not self._arrow_at(end):
            end += 1
        return self._take(TokenKind.WORD, end - self.pos)

    def _arrow_at(self, index: int) -> bool:
        return self.text.startswith("->", index)

    def _string(self) -> Token:
        line = self.line
        if self.text.startswith(TRIPLE, self.pos):
            end, value = self._triple_end()
        else:
            end, value = self._double_end()
        if end < 0:
            raise syntax_error(line, UNTERMINATED)
        raw = self.text[self.pos : end]
        self.pos = end
        self.line += raw.count("\n")
        return Token(TokenKind.STRING, raw, value, line)

    def _triple_end(self) -> tuple[int, str]:
        start = self.pos + len(TRIPLE)
        close = self.text.find(TRIPLE, start)
        if close < 0:
            return -1, ""
        return close + len(TRIPLE), self.text[start:close]

    def _double_end(self) -> tuple[int, str]:
        """Read from left to right: an escape is decoded once and never decoded again."""
        chars: list[str] = []
        index = self.pos + 1
        while index < len(self.text):
            char = self.text[index]
            if char == '"':
                return index + 1, "".join(chars)
            escaped = ESCAPES.get(self.text[index + 1 : index + 2]) if char == "\\" else None
            chars.append(char if escaped is None else escaped)
            index += 1 if escaped is None else 2
        return -1, ""


def plain_newlines(text: str) -> str:
    """The text with universal newlines, as `Path.read_text` gives it."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def tokenize(text: str) -> tuple[Token, ...]:
    """The tokens of the whole file; a lexical error is a syntax_error at its own line."""
    return _Scanner(text).scan()
