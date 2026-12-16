"""Acceptance tests of features/type_mismatch.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/type_mismatch.feature"


@scenario(FEATURE, "A Read that gives a key another type than its producer is type_mismatch")
def test_tym_001() -> None: ...


@scenario(
    FEATURE,
    "End is no exception: a Read of End that gives a key another type is type_mismatch",
)
def test_tym_002() -> None: ...


@scenario(
    FEATURE,
    "A decision read as a string is type_mismatch: the key of a Decide is a decision",
)
def test_tym_003() -> None: ...


@scenario(
    FEATURE,
    "The answer of a question read as a boolean is type_mismatch: it is the answer, not its value",
)
def test_tym_004() -> None: ...


@scenario(
    FEATURE,
    "The value of an answer has the type of a plain value: of a choice, a string",
)
def test_tym_005() -> None: ...


@scenario(
    FEATURE,
    "A collected list read as a string is type_mismatch: an Into list is a list",
)
def test_tym_006() -> None: ...


@scenario(
    FEATURE,
    "The count of a loop read as a string is type_mismatch: iterations is an integer",
)
def test_tym_007() -> None: ...


@scenario(
    FEATURE,
    "A typed Read agrees with what it reads: aliases fold, each kind of key has its type, "
    "and the item of a list nothing collected takes any",
)
def test_tym_008() -> None: ...


@scenario(
    FEATURE,
    "Two arms of a Route that produce one key with two types are type_mismatch on the later one",
)
def test_tym_009() -> None: ...


@scenario(
    FEATURE,
    "The labels are part of the type of a choice: two lists of labels are type_mismatch, "
    "and the Route after them is not judged",
)
def test_tym_010() -> None: ...


@scenario(FEATURE, "The same levels in another order are another score")
def test_tym_011() -> None: ...


@scenario(
    FEATURE,
    "The labels of a choice are a set: the same labels in another order are the same choice",
)
def test_tym_012() -> None: ...


@scenario(
    FEATURE,
    "A key one arm produces as a string and the other as a decision is type_mismatch",
)
def test_tym_013() -> None: ...


@scenario(
    FEATURE,
    "A question two Decides ask with two types under one key is type_mismatch "
    "on the later question",
)
def test_tym_014() -> None: ...


@scenario(
    FEATURE,
    "A loop body that rewrites an input declares it again, "
    "and with another type it is type_mismatch",
)
def test_tym_015() -> None: ...


@scenario(
    FEATURE,
    "A list on one arm and a string on the other is type_mismatch on the declaration, "
    "not on the Over that reads it",
)
def test_tym_016() -> None: ...


@scenario(
    FEATURE,
    "A name has one type in a file: the passes of two For loops that write it with two types "
    "are type_mismatch",
)
def test_tym_017() -> None: ...


@scenario(FEATURE, "The passes of two For loops may write one name with one type")
def test_tym_018() -> None: ...


@scenario(FEATURE, "Aliases are one type: float and number, list and array")
def test_tym_019() -> None: ...


@scenario(
    FEATURE,
    "A second producer on one path is duplicate_producer, "
    "without the type_mismatch that would follow",
)
def test_tym_020() -> None: ...


@scenario(
    FEATURE,
    "The confidence of an answer read as an integer is type_mismatch: a confidence is a float",
)
def test_tym_021() -> None: ...


@scenario(
    FEATURE,
    "An aggregation read as a decision is type_mismatch: the key of an Aggregate is an aggregation",
)
def test_tym_022() -> None: ...
