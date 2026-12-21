"""Acceptance tests of features/output_failures.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/output_failures.feature"


@scenario(
    FEATURE,
    "An answer of the declared plain types is accepted, a whole number as a float too, "
    "and a key the step does not produce is left out",
)
def test_ouf_001() -> None: ...


@scenario(FEATURE, "An answer whose float is a text goes back to the agent with the reason")
def test_ouf_002() -> None: ...


@scenario(FEATURE, "An answer whose float is true is rejected")
def test_ouf_003() -> None: ...


@scenario(FEATURE, "An answer whose boolean is a number is rejected")
def test_ouf_004() -> None: ...


@scenario(FEATURE, "An answer whose list is a text is rejected")
def test_ouf_005() -> None: ...


@scenario(FEATURE, "An answer whose array is a text is rejected")
def test_ouf_006() -> None: ...


@scenario(FEATURE, "An answer whose object is a list is rejected")
def test_ouf_007() -> None: ...


@scenario(
    FEATURE,
    "An answer that keeps missing a key fails the step after the last attempt, "
    "and nothing of it is in the state",
)
def test_ouf_008() -> None: ...


@scenario(
    FEATURE,
    "The type check is the first gate: an answer of another type goes back to the agent "
    "without reaching the judge",
)
def test_ouf_009() -> None: ...


@scenario(
    FEATURE,
    "A script whose float is a text fails the step at once, and the trace says it ran once",
)
def test_ouf_010() -> None: ...


@scenario(FEATURE, "A script whose boolean is a text fails the step")
def test_ouf_011() -> None: ...


@scenario(
    FEATURE,
    "A script that leaves out a Produce key fails the step, "
    "and the keys it did print are not in the state",
)
def test_ouf_012() -> None: ...


@scenario(FEATURE, "A key a script prints beyond its Produce is left out of the state")
def test_ouf_013() -> None: ...


@scenario(
    FEATURE,
    "A script that exits with a non-zero code fails the step even when it printed its keys, "
    "and the reason ends with its last line of stderr",
)
def test_ouf_014() -> None: ...


@scenario(
    FEATURE,
    "A script that exits with a non-zero code and writes nothing to stderr "
    "fails with its exit code alone",
)
def test_ouf_015() -> None: ...


@scenario(
    FEATURE,
    "Of several lines on stderr the reason takes the last one, and the failure keeps them all",
)
def test_ouf_016() -> None: ...


@scenario(
    FEATURE,
    "A script that exits with 0 and prints no JSON object fails with script_failed and exit code 0",
)
def test_ouf_017() -> None: ...


@scenario(FEATURE, "What a script writes to stderr does not fail a step that exits with 0")
def test_ouf_018() -> None: ...


@scenario(FEATURE, "A script that prints NaN has printed no JSON object")
def test_ouf_019() -> None: ...


@scenario(FEATURE, "An answer with Infinity is not a JSON object and goes back to the agent")
def test_ouf_020() -> None: ...
