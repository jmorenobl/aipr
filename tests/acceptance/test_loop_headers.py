"""Acceptance tests of features/loop_headers.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_headers.feature"


@scenario(
    FEATURE,
    "A Loop header that is none of the three forms is a syntax_error on the loop's line, "
    "not unsupported",
)
def test_lhd_001() -> None: ...


@scenario(FEATURE, "A Loop with nothing between its name and the brace is a syntax_error")
def test_lhd_002() -> None: ...


@scenario(FEATURE, "Times before the count is a syntax_error: the count comes first")
def test_lhd_003() -> None: ...


@scenario(FEATURE, "A For that counts its passes is a syntax_error: a For goes Over a list")
def test_lhd_004() -> None: ...


@scenario(FEATURE, "A For with an Until is a syntax_error, and the message writes For_Each as For")
def test_lhd_005() -> None: ...


@scenario(
    FEATURE,
    "A word that is no option of a For is a syntax_error that names the options of a For",
)
def test_lhd_006() -> None: ...


@scenario(
    FEATURE,
    "A word that is no option of a Loop Until is a syntax_error "
    "that names the options of a Loop Until",
)
def test_lhd_007() -> None: ...


@scenario(FEATURE, "Collect on a Loop Over is a syntax_error: only a For collects")
def test_lhd_008() -> None: ...


@scenario(FEATURE, "An Until after a count is a syntax_error: a counted loop has no Until")
def test_lhd_009() -> None: ...


@scenario(
    FEATURE,
    "Two header clauses with no comma between them are a syntax_error, not a missing cap",
)
def test_lhd_010() -> None: ...


@scenario(FEATURE, "A comma with no clause after it is a syntax_error")
def test_lhd_011() -> None: ...


@scenario(
    FEATURE,
    "A header that wraps and is written in lower case is reported on the line of its loop word, "
    "which the message writes as Loop",
)
def test_lhd_012() -> None: ...


@scenario(FEATURE, "At_Most 0 on a For is missing_cap, and the message says the cap is at least 1")
def test_lhd_013() -> None: ...


@scenario(
    FEATURE,
    "At_Most 0 on a Loop Until is missing_cap, and the message says the cap is at least 1",
)
def test_lhd_014() -> None: ...


@scenario(FEATURE, "A Loop of 0 Times keeps its own missing_cap message")
def test_lhd_015() -> None: ...
