"""Acceptance tests of features/availability.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/availability.feature"


@scenario(FEATURE, "A Read of a key only a later step produces is unavailable_key")
def test_avl_001() -> None: ...


@scenario(FEATURE, "A prompt that interpolates a key only a later step produces is unavailable_key")
def test_avl_002() -> None: ...


@scenario(
    FEATURE, "A question that interpolates a key only a later step produces is unavailable_key"
)
def test_avl_003() -> None: ...


@scenario(FEATURE, "A key produced only on the other arm of a Route is unavailable_key")
def test_avl_004() -> None: ...


@scenario(FEATURE, "A Route on an answer only a later step produces is unavailable_key")
def test_avl_005() -> None: ...


@scenario(FEATURE, "A key nothing in the file produces is still unknown_key")
def test_avl_006() -> None: ...


@scenario(
    FEATURE,
    "An Until on an answer only a step after the loop produces is unavailable_key, "
    "on the loop's line",
)
def test_avl_007() -> None: ...


@scenario(
    FEATURE,
    "An Until on an answer that only one arm of a Route produces before the loop, "
    "and no step of the body, is unavailable_key",
)
def test_avl_008() -> None: ...


@scenario(
    FEATURE,
    "An Until on a question of a decision taken only after the loop is unavailable_key, "
    "and names the answer as written",
)
def test_avl_009() -> None: ...


@scenario(
    FEATURE,
    "An Until on an answer only a pass of a For inside the body produces is unavailable_key: "
    "a For pass leaves nothing behind",
)
def test_avl_010() -> None: ...


@scenario(
    FEATURE,
    "An Until of a nested loop on an answer the enclosing body produces only after it is "
    "unavailable_key, on the nested loop's line",
)
def test_avl_011() -> None: ...


@scenario(
    FEATURE,
    "An Until on an answer a step of the body produces validates, "
    "even if only some paths produce it before the loop",
)
def test_avl_012() -> None: ...


@scenario(FEATURE, "An Until on an answer a step of a Loop nested in the body produces validates")
def test_avl_013() -> None: ...


@scenario(
    FEATURE,
    "A For Over a list only a step after the loop produces is unavailable_key, on the loop's line",
)
def test_avl_014() -> None: ...


@scenario(
    FEATURE,
    "A Loop Over a list that only one arm of a Route produces before the loop is unavailable_key",
)
def test_avl_015() -> None: ...


@scenario(
    FEATURE,
    "A Loop Over a list only a step of its own body produces is unavailable_key: "
    "the list is read before the first pass",
)
def test_avl_016() -> None: ...


@scenario(
    FEATURE,
    "A For Over a list only a pass of an earlier For produces is unavailable_key: "
    "the pass's keys are gone when that loop exits",
)
def test_avl_017() -> None: ...


@scenario(
    FEATURE,
    "A For Over the Into list of a For that runs later is unavailable_key, not unknown_key",
)
def test_avl_018() -> None: ...


@scenario(
    FEATURE,
    "A For Over its own Into list is unavailable_key: the list exists once the loop has exited",
)
def test_avl_019() -> None: ...


@scenario(
    FEATURE,
    "A For Over the Into list of a For that only one arm of a Route runs is unavailable_key",
)
def test_avl_020() -> None: ...


@scenario(
    FEATURE,
    "A For Over the Into list of a For nested in another For is unavailable_key "
    "after the outer For: its pass kept nothing",
)
def test_avl_021() -> None: ...


@scenario(
    FEATURE,
    "A list a Loop before the loop wrote, or the enclosing body before the nested loop, "
    "is available to an Over",
)
def test_avl_022() -> None: ...


@scenario(
    FEATURE, "A list a For collected is available to the steps of the loops that run after it"
)
def test_avl_023() -> None: ...
