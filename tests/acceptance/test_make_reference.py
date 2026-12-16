"""Acceptance tests of features/make_reference.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/make_reference.feature"


@scenario(FEATURE, "The reference gives the order of a step's clauses in the validator's words")
def test_mkr_001() -> None: ...


@scenario(FEATURE, "The reference says which clauses each kind of step takes")
def test_mkr_002() -> None: ...


@scenario(
    FEATURE, "The reference says which clauses a step takes once and which may be written again"
)
def test_mkr_003() -> None: ...


@scenario(
    FEATURE,
    "The reference says a Read may give a key its type, with commas between keys and no labels",
)
def test_mkr_004() -> None: ...


@scenario(
    FEATURE, "The reference says a Produce types every key and separates several keys with commas"
)
def test_mkr_005() -> None: ...


@scenario(FEATURE, "The reference says a choice lists its labels and a Route has a branch for each")
def test_mkr_006() -> None: ...


@scenario(
    FEATURE, "The reference says a key is written on every path to its reader, once, with one type"
)
def test_mkr_007() -> None: ...


@scenario(
    FEATURE, "The first example of the reference, a typed Read and a Produce of two keys, validates"
)
def test_mkr_008() -> None: ...


@scenario(
    FEATURE, "The second example of the reference, a Route on a choice with an Execute, validates"
)
def test_mkr_009() -> None: ...


@scenario(
    FEATURE,
    "The reference says what a script reads and prints, and shows the script of its example",
)
def test_mkr_010() -> None: ...


@scenario(
    FEATURE,
    "The second example runs: its script reads the state and writes the keys as the reference says",
)
def test_mkr_011() -> None: ...


@scenario(FEATURE, "The prompt of a second attempt carries the reference too")
def test_mkr_012() -> None: ...


@scenario(
    FEATURE,
    "The examples close the reference: two procedures and one script, and nothing after it",
)
def test_mkr_013() -> None: ...
