"""Acceptance tests of features/usage.feature: what each agent call used, in the run file.

The steps live in conftest.py: they share the library ports with features/api.feature.
"""

from pytest_bdd import scenario

FEATURE = "../../features/usage.feature"


@scenario(FEATURE, "Each attempt keeps its own usage, the rejected one included")
def test_usg_001() -> None: ...


@scenario(FEATURE, "A call that was not measured has no usage, beside one that was")
def test_usg_002() -> None: ...


@scenario(FEATURE, "The judge's usage is kept apart from the agent's")
def test_usg_003() -> None: ...


@scenario(
    FEATURE,
    "aipr run keeps what the envelope of claude -p reports, and the trace does not change",
)
def test_usg_004() -> None: ...


@scenario(FEATURE, "A token count that the envelope does not give is null, never zero")
def test_usg_005() -> None: ...
