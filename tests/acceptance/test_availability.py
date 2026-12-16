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
