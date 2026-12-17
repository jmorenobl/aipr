"""Acceptance tests of features/until_fields.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/until_fields.feature"


@scenario(
    FEATURE,
    "An Until on a field of a list is condition_on_plain_value: "
    "through a list an Until is on no one answer",
)
def test_unf_001() -> None: ...


@scenario(FEATURE, "An Until on a field of a string is unknown_field: a string has no fields")
def test_unf_002() -> None: ...


@scenario(
    FEATURE,
    "An Until on a field an answer does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_unf_003() -> None: ...


@scenario(
    FEATURE,
    "An Until on the value of an answer is condition_on_plain_value: the answer is the key itself",
)
def test_unf_004() -> None: ...
