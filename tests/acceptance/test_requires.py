"""Acceptance tests of features/requires.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/requires.feature"


@scenario(
    FEATURE,
    "Requires with an interpreter and a version is valid, keywords in any case and more than once",
)
def test_req_001() -> None: ...


@scenario(
    FEATURE,
    "An Execute with no Requires in the header is missing_requires, once, at the first Execute",
)
def test_req_002() -> None: ...


@scenario(FEATURE, "Requires with nothing after it is a syntax_error")
def test_req_003() -> None: ...


@scenario(FEATURE, "Requires with no version is a syntax_error")
def test_req_004() -> None: ...


@scenario(FEATURE, "Requires with a version that is not a number is a syntax_error")
def test_req_005() -> None: ...


@scenario(FEATURE, "Requires with a word after the version is a syntax_error")
def test_req_006() -> None: ...


@scenario(FEATURE, "Requires with a comparison is a syntax_error")
def test_req_007() -> None: ...


@scenario(FEATURE, "Requires of an interpreter other than python is unsupported")
def test_req_008() -> None: ...


@scenario(FEATURE, "Requires python3 is unsupported, and says to write python")
def test_req_009() -> None: ...


@scenario(
    FEATURE,
    "A Requires after the first step is a syntax_error that says it belongs in the header",
)
def test_req_010() -> None: ...


@scenario(
    FEATURE,
    "A Use_When inside a step is a syntax_error that says it belongs in the header",
)
def test_req_011() -> None: ...


@scenario(
    FEATURE,
    "An Avoid after the first step is a syntax_error that says it belongs in the header",
)
def test_req_012() -> None: ...


@scenario(
    FEATURE,
    "A run that reaches an Execute fails there with requires_unmet before the script runs",
)
def test_req_013() -> None: ...


@scenario(FEATURE, "A run that reaches no Execute checks nothing and ends")
def test_req_014() -> None: ...


@scenario(
    FEATURE,
    "Every Requires python must be met, and the failure names the one that is not",
)
def test_req_015() -> None: ...


@scenario(
    FEATURE,
    "A version is a minimum compared number by number, so 3.9 and 3 are met by a newer Python",
)
def test_req_016() -> None: ...


@scenario(
    FEATURE,
    "The reference-format record of a run that failed its Requires says requires_unmet",
)
def test_req_017() -> None: ...


@scenario(FEATURE, "A key or a label named like a header word is still a name")
def test_req_018() -> None: ...
