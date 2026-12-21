"""Acceptance tests of features/loop_lists.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_lists.feature"


@scenario(FEATURE, "A For Over the Into list of an earlier For validates")
def test_lls_001() -> None: ...


@scenario(FEATURE, "A Loop Over the Into list of an earlier For validates")
def test_lls_002() -> None: ...


@scenario(FEATURE, "A For Over the item of the For around it validates")
def test_lls_003() -> None: ...


@scenario(FEATURE, "A Loop Over the item of a loop two bodies up validates")
def test_lls_004() -> None: ...


@scenario(FEATURE, "A For Over a key declared array, the alias of list, validates")
def test_lls_005() -> None: ...


@scenario(FEATURE, "A For Over its own item is unknown_key: the item exists inside the body only")
def test_lls_006() -> None: ...


@scenario(FEATURE, "A For Over the item of a loop that is not around it is unknown_key")
def test_lls_007() -> None: ...


@scenario(
    FEATURE,
    "An Until on the Into list of a For is condition_on_plain_value: a list is not an answer",
)
def test_lls_008() -> None: ...


@scenario(
    FEATURE,
    "An Until on the item of the loop around it is condition_on_plain_value: "
    "an item has no declared type",
)
def test_lls_009() -> None: ...


@scenario(
    FEATURE,
    "An Until on a question through a list of collected decisions is condition_on_plain_value: "
    "an Until is on one answer",
)
def test_lls_010() -> None: ...


@scenario(
    FEATURE,
    "A For collects the Into list of a For nested in its body: "
    "the nested For produces it in every pass",
)
def test_lls_011() -> None: ...


@scenario(
    FEATURE,
    "A Collect of a key only a pass of a For nested in the body produces is unavailable_key: "
    "that pass kept nothing",
)
def test_lls_012() -> None: ...


@scenario(
    FEATURE,
    "A Collect of the Into list of a nested For that only one arm of a Route runs "
    "is unavailable_key",
)
def test_lls_013() -> None: ...


@scenario(
    FEATURE,
    "A Collect of a key a step of a Loop nested in the body produces validates: "
    "a Loop keeps what its last pass wrote",
)
def test_lls_014() -> None: ...


@scenario(
    FEATURE,
    "A Read of a question through a list of collected decisions is unknown_field: "
    "a list has no fields",
)
def test_lls_015() -> None: ...


@scenario(
    FEATURE,
    "A prompt that names a question through a list of collected decisions is unknown_field: "
    "a list has no fields",
)
def test_lls_016() -> None: ...


@scenario(
    FEATURE,
    "A Read of the value through a list of collected answers is unknown_field: "
    "a list has no fields",
)
def test_lls_017() -> None: ...
