"""Acceptance tests of features/for.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/for.feature"


@scenario(FEATURE, "A For loop that collects one key from every pass is valid")
def test_for_001() -> None: ...


@scenario(FEATURE, "A For loop without Collect is valid")
def test_for_002() -> None: ...


@scenario(FEATURE, "For_Each is an alias of For, and Collect may come before At_Most")
def test_for_003() -> None: ...


@scenario(FEATURE, "A For loop without At_Most has no cap")
def test_for_004() -> None: ...


@scenario(FEATURE, "A For loop with At_Most 0 has no cap")
def test_for_005() -> None: ...


@scenario(FEATURE, "A For loop takes no Else_Exit")
def test_for_006() -> None: ...


@scenario(FEATURE, "A key a For pass writes is not available after the loop")
def test_for_007() -> None: ...


@scenario(FEATURE, "End cannot read a key a For pass writes either")
def test_for_008() -> None: ...


@scenario(FEATURE, "Collect names a key that no step of the body produces")
def test_for_009() -> None: ...


@scenario(FEATURE, "Every pass must produce the key Collect gathers")
def test_for_010() -> None: ...


@scenario(FEATURE, "Collect cannot gather into a key that already has a producer")
def test_for_011() -> None: ...


@scenario(FEATURE, "Collect cannot gather into the name of the item")
def test_for_012() -> None: ...


@scenario(
    FEATURE,
    "The collected list has one producer, so no step after the loop may write it",
)
def test_for_013() -> None: ...


@scenario(FEATURE, "A pass cannot read the list its loop is collecting")
def test_for_014() -> None: ...


@scenario(FEATURE, "The item of a For loop is not a key after the loop")
def test_for_015() -> None: ...


@scenario(FEATURE, "A loop inside a For loop is reported as unsupported")
def test_for_016() -> None: ...


@scenario(FEATURE, "A For loop inside another loop is reported as unsupported")
def test_for_017() -> None: ...


@scenario(
    FEATURE,
    "A key that existed before a For loop is still available after it, "
    "even if the passes rewrite it",
)
def test_for_018() -> None: ...
