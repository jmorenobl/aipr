"""Acceptance tests of features/resume_refusals.feature: the runs aipr resume refuses."""

from pytest_bdd import scenario

FEATURE = "../../features/resume_refusals.feature"


@scenario(FEATURE, "A run of another version of the procedure is refused")
def test_rsm_040() -> None: ...


@scenario(FEATURE, "A run that is done is refused")
def test_rsm_041() -> None: ...


@scenario(FEATURE, "A run that failed at the cap of a loop is refused")
def test_rsm_042() -> None: ...


@scenario(
    FEATURE, "A run that failed because a loop goes over something that is not a list is refused"
)
def test_rsm_043() -> None: ...


@scenario(FEATURE, "A run that does not exist is refused")
def test_rsm_044() -> None: ...


@scenario(FEATURE, "A run id that is not a plain name is refused")
def test_rsm_045() -> None: ...


@scenario(FEATURE, "A run that may still be running is refused")
def test_rsm_046() -> None: ...


@scenario(FEATURE, "A run file written before runs could be resumed is refused")
def test_rsm_047() -> None: ...


@scenario(
    FEATURE,
    "A run file whose position is not one of the procedure is refused like one that has none",
)
def test_rsm_048() -> None: ...


@scenario(FEATURE, "A folder that is not valid any more is refused as an invalid procedure")
def test_rsm_049() -> None: ...


@scenario(FEATURE, "resume needs an agent command")
def test_rsm_050() -> None: ...


@scenario(FEATURE, "resume takes no inputs, which the run already has")
def test_rsm_051() -> None: ...


@scenario(FEATURE, "resume does not write the record of the AIP console")
def test_rsm_052() -> None: ...
