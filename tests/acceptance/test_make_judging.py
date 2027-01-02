"""Acceptance tests of features/make_judging.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/make_judging.feature"


@scenario(FEATURE, "The reference says when a judgement is a Decide, a Task_Agent or an Execute")
def test_mkj_001() -> None: ...


@scenario(FEATURE, "The reference says how a Decide is written and how its answers are read")
def test_mkj_002() -> None: ...


@scenario(FEATURE, "The reference says what Confidence_Below reads and where it is an error")
def test_mkj_003() -> None: ...


@scenario(FEATURE, "The reference says how an Aggregate combines answers, and what a bar does")
def test_mkj_004() -> None: ...


@scenario(
    FEATURE,
    "The reference says what a For keeps of each pass, and how a loop builds one thing up "
    "over a list",
)
def test_mkj_005() -> None: ...


@scenario(FEATURE, "The reference asks for no step that waits for a person, and for no aipr.toml")
def test_mkj_006() -> None: ...


@scenario(FEATURE, "The fourth example of the reference is in the prompt whole, and validates")
def test_mkj_007() -> None: ...


@scenario(FEATURE, "The fifth example of the reference is in the prompt whole, and validates")
def test_mkj_008() -> None: ...


@scenario(
    FEATURE,
    "The fourth example runs: a sure answer takes its own branch, and its prompt says the mood",
)
def test_mkj_009() -> None: ...


@scenario(
    FEATURE,
    "The fourth example runs: an answer that is not sure goes to the note for a person",
)
def test_mkj_010() -> None: ...


@scenario(
    FEATURE,
    "The fifth example runs: each item is judged, the answers are combined and the loop ends "
    "at the check that holds",
)
def test_mkj_011() -> None: ...


@scenario(
    FEATURE,
    "The fifth example at its cap leaves by the exit line, and the result says that its "
    "checks did not hold",
)
def test_mkj_012() -> None: ...


@scenario(FEATURE, "Judging follows the loop example, and nothing follows the fifth example")
def test_mkj_013() -> None: ...


@scenario(FEATURE, "make says that what it wrote needs a decision model")
def test_mkj_014() -> None: ...


@scenario(FEATURE, "make says nothing of a decision model when no step is a Decide")
def test_mkj_015() -> None: ...


@scenario(FEATURE, "Told that there is no decision model, the prompt asks for no Decide")
def test_mkj_016() -> None: ...


@scenario(FEATURE, "Told that there is no decision model, a procedure with a Decide is rejected")
def test_mkj_017() -> None: ...


@scenario(FEATURE, "From the library, MakeOptions says that there is no decision model")
def test_mkj_018() -> None: ...


@scenario(
    FEATURE,
    "The reference says that a Loop Until inside another Loop may run no pass, and what to do",
)
def test_mkj_019() -> None: ...
