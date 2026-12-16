"""Acceptance tests of features/templates_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/templates_run.feature"


@scenario(
    FEATURE,
    "Template names the prompt file, and the file is the prompt instead of the description",
)
def test_tpr_001() -> None: ...


@scenario(FEATURE, "The text of an asset is inserted as it is written")
def test_tpr_002() -> None: ...


@scenario(FEATURE, "An assets placeholder that names no asset of the step is left as written")
def test_tpr_003() -> None: ...


@scenario(
    FEATURE,
    "A script receives the assets it uses by the name of the file without its extension",
)
def test_tpr_004() -> None: ...


@scenario(FEATURE, "A value of the state is inserted as it is written")
def test_tpr_005() -> None: ...
