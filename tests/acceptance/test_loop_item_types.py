"""Acceptance tests of features/loop_item_types.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_item_types.feature"


@scenario(
    FEATURE,
    "An Over on the item of a list of collected strings is type_mismatch: the item is a string",
)
def test_ity_001() -> None: ...


@scenario(FEATURE, "An Over on the item of a list of collected lists is valid")
def test_ity_002() -> None: ...


@scenario(FEATURE, "A Route may branch on the item of a list of collected answers")
def test_ity_003() -> None: ...


@scenario(
    FEATURE,
    "A Route on the item of a list of collected choices names every label of the choice, "
    "in a Loop Over as in a For",
)
def test_ity_004() -> None: ...


@scenario(
    FEATURE,
    "The item of a list of collected decisions has their questions: "
    "a Route, a Read and a prompt may name one",
)
def test_ity_005() -> None: ...


@scenario(
    FEATURE,
    "An Until may watch a question of the item of a list of collected decisions",
)
def test_ity_006() -> None: ...


@scenario(
    FEATURE,
    "A question the collected decision does not have is unknown_field, named as it is written",
)
def test_ity_007() -> None: ...


@scenario(
    FEATURE,
    "The item of a list nothing collected is no answer, "
    "even when a later step produces an answer of its name",
)
def test_ity_008() -> None: ...


@scenario(
    FEATURE,
    "The item of a list two For loops collect from different keys has no type: "
    "a Route on it is condition_on_plain_value",
)
def test_ity_009() -> None: ...


@scenario(
    FEATURE,
    "An Until on the item names the item as it is written, never the collected key",
)
def test_ity_010() -> None: ...


@scenario(
    FEATURE,
    "The value of an answer of the item is a plain value: "
    "an Until on it stays condition_on_plain_value",
)
def test_ity_011() -> None: ...


@scenario(FEATURE, "A typed Read of the item says the type of the collected key")
def test_ity_012() -> None: ...


@scenario(
    FEATURE,
    "A field of an item with no type is the item's, "
    "even when a later step produces a key of its name",
)
def test_ity_013() -> None: ...


@scenario(
    FEATURE,
    "After the loop the name is the later key: a field of it is unknown_field",
)
def test_ity_014() -> None: ...


@scenario(
    FEATURE,
    "The item of a loop over another item has no type, "
    "even when a list collected elsewhere has that name",
)
def test_ity_015() -> None: ...
