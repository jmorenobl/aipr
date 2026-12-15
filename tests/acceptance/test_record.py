"""Acceptance tests of features/record.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/record.feature"


@scenario(FEATURE, "Without --aip-home no record is written")
def test_rec_001() -> None: ...


@scenario(FEATURE, "A finished run is recorded under its own run id")
def test_rec_002() -> None: ...


@scenario(FEATURE, "The record names the folder and the working folder by their real paths")
def test_rec_003() -> None: ...


@scenario(FEATURE, "The bundle id is the one the reference compiler gives the same folder")
def test_rec_004() -> None: ...


@scenario(
    FEATURE,
    "aipr.toml, files outside the resource folders, __pycache__ and .DS_Store "
    "do not change the bundle id",
)
def test_rec_005() -> None: ...


@scenario(FEATURE, "A hidden file in a resource folder changes the bundle id")
def test_rec_006() -> None: ...


@scenario(FEATURE, "A file in a folder inside a resource folder enters the bundle id by its path")
def test_rec_007() -> None: ...


@scenario(FEATURE, "A finished run is recorded as done, with its result and who ran it")
def test_rec_008() -> None: ...


@scenario(FEATURE, "A finished run has no loop bookkeeping left and ran its passes one at a time")
def test_rec_009() -> None: ...


@scenario(FEATURE, "Times are UTC with milliseconds, as the reference writes them")
def test_rec_010() -> None: ...


@scenario(
    FEATURE, "The history lists each step that ran, in order, under the reference's kind names"
)
def test_rec_011() -> None: ...


@scenario(FEATURE, "A script runs under the reference's kind name Execute")
def test_rec_012() -> None: ...


@scenario(FEATURE, "A failed run is recorded too, stopped at the step that failed")
def test_rec_013() -> None: ...


@scenario(FEATURE, "aipr's own run file and its trace do not change with --aip-home")
def test_rec_014() -> None: ...


@scenario(FEATURE, "Inputs that do not fit Start leave no record, as in the reference")
def test_rec_015() -> None: ...


@scenario(FEATURE, "An AIP home that cannot hold a runs folder fails before any step runs")
def test_rec_016() -> None: ...


@scenario(FEATURE, "A run that reached a script records that Requires was checked")
def test_rec_029() -> None: ...
