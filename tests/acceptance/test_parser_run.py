"""Acceptance tests of features/parser_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/parser_run.feature"


@scenario(
    FEATURE,
    "A double-quoted string that spans two lines keeps the line break and the indentation as "
    "written",
)
def test_par_015() -> None: ...


@scenario(
    FEATURE,
    "Lines inside a string that look like clauses, braces or comments are text",
)
def test_par_016() -> None: ...


@scenario(FEATURE, "The escapes of a double-quoted string are read from left to right")
def test_par_017() -> None: ...


@scenario(
    FEATURE,
    "A backslash that starts no escape stays as written, and an escaped backslash is one backslash",
)
def test_par_018() -> None: ...


@scenario(
    FEATURE,
    "A triple-quoted description is taken as written, quotes, backslashes, line breaks and "
    "indentation included",
)
def test_par_019() -> None: ...


@scenario(FEATURE, "An empty double-quoted string and an empty triple-quoted string are strings")
def test_par_020() -> None: ...


@scenario(
    FEATURE,
    "The description of a produced key and of a reference keep their escaped quotes and their "
    "commas",
)
def test_par_021() -> None: ...


@scenario(
    FEATURE,
    "A question and a criterion that span lines and use escapes reach the decision model decoded",
)
def test_par_022() -> None: ...


@scenario(
    FEATURE,
    "A named string written over three lines below the step that uses it is that step's "
    "description, decoded",
)
def test_par_023() -> None: ...


@scenario(
    FEATURE,
    "A triple-quoted named string is taken as written, and a comment may follow it",
)
def test_par_024() -> None: ...


@scenario(
    FEATURE,
    "A named string above the header is used and decoded, and the header clauses after "
    "Procedure still count",
)
def test_par_025() -> None: ...


@scenario(
    FEATURE,
    "A named string defined below may be the description of an input and of a produced key",
)
def test_par_026() -> None: ...
