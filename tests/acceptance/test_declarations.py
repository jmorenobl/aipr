"""Acceptance tests of features/declarations.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/declarations.feature"


@scenario(FEATURE, "A Read may give its key a type and a description")
def test_dcl_001() -> None: ...


@scenario(
    FEATURE,
    "Typed and plain keys mix in one Read, and the description of a typed key is optional",
)
def test_dcl_002() -> None: ...


@scenario(FEATURE, "A Route and End take a typed Read, and so does a Read written Input")
def test_dcl_003() -> None: ...


@scenario(
    FEATURE,
    "The description of a typed Read may be a named string, which is then used",
)
def test_dcl_004() -> None: ...


@scenario(FEATURE, "A Read never lists labels")
def test_dcl_005() -> None: ...


@scenario(FEATURE, "The type of a typed Read is one of the types of the language")
def test_dcl_006() -> None: ...


@scenario(FEATURE, "A comma after a typed Read promises another key")
def test_dcl_007() -> None: ...


@scenario(
    FEATURE,
    "A typed Read goes on after a comma only: a bare key line under it is not one more read",
)
def test_dcl_008() -> None: ...


@scenario(FEATURE, "A Produce may name several keys separated by commas")
def test_dcl_009() -> None: ...


@scenario(
    FEATURE,
    "The keys of a Produce may wrap after a comma, carry labels, and go on in a line with no comma",
)
def test_dcl_010() -> None: ...


@scenario(FEATURE, "A comma after the last key of a Produce promises another key")
def test_dcl_011() -> None: ...


@scenario(FEATURE, "Every key of a Produce needs its type, also after a comma")
def test_dcl_012() -> None: ...


@scenario(
    FEATURE,
    "A key written twice in one Produce is duplicate_producer, never type_mismatch",
)
def test_dcl_013() -> None: ...


@scenario(
    FEATURE,
    "A key written in two Produce clauses of one step is duplicate_producer on the second",
)
def test_dcl_014() -> None: ...


@scenario(FEATURE, "An input written twice in Start is duplicate_producer on the second")
def test_dcl_015() -> None: ...


@scenario(
    FEATURE,
    "The inputs of Start are lines: a comma between two of them is a syntax_error",
)
def test_dcl_016() -> None: ...
