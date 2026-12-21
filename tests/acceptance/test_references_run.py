"""Acceptance tests of features/references_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/references_run.feature"


@scenario(
    FEATURE,
    "The prompt names a reference by its path from the launch directory, with its description, "
    "and does not load it",
)
def test_rfr_001() -> None: ...


@scenario(
    FEATURE,
    "References are listed in the order written, one without a description by its path alone, "
    "and an asset is not among them",
)
def test_rfr_002() -> None: ...


@scenario(
    FEATURE, "The path is the procedure folder as aipr was given it, then the path as written"
)
def test_rfr_003() -> None: ...


@scenario(FEATURE, "The description of a reference is not a template")
def test_rfr_004() -> None: ...


@scenario(FEATURE, "A prompt sent again after a rejected answer names the references again")
def test_rfr_005() -> None: ...


@scenario(FEATURE, "A step with no reference gets no References line, and a script is handed none")
def test_rfr_006() -> None: ...


@scenario(
    FEATURE,
    "Of two assets of one step with the same name without extension, "
    "the last one written is the one handed",
)
def test_rfr_007() -> None: ...
