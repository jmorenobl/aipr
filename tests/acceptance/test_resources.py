"""Acceptance tests of features/resources.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/resources.feature"


@scenario(FEATURE, "A script that does not exist is missing_file at the line of its Run_Script")
def test_res_001() -> None: ...


@scenario(
    FEATURE,
    "A prompt file that does not exist is missing_file at the line of its Prompt, "
    "with the path as written",
)
def test_res_002() -> None: ...


@scenario(
    FEATURE,
    "A missing asset on the second line of a wrapped Use is missing_file at the line of the Use",
)
def test_res_003() -> None: ...


@scenario(FEATURE, "A reference that does not exist is missing_file")
def test_res_004() -> None: ...


@scenario(FEATURE, "A missing asset of an Execute is missing_file at the line of its Use")
def test_res_005() -> None: ...


@scenario(FEATURE, "A script that exists outside the three directories is missing_file")
def test_res_006() -> None: ...


@scenario(FEATURE, "A prompt file at the root of the folder is missing_file")
def test_res_007() -> None: ...


@scenario(FEATURE, "A Use of a file in another directory of the folder is missing_file")
def test_res_008() -> None: ...


@scenario(
    FEATURE, "A path that climbs out of a resource directory is outside the three directories"
)
def test_res_009() -> None: ...


@scenario(FEATURE, "An absolute prompt path is outside the three directories")
def test_res_010() -> None: ...


@scenario(FEATURE, "With two files missing, only the first in the file is reported")
def test_res_011() -> None: ...


@scenario(
    FEATURE,
    "A file under any of the three directories is accepted, whatever clause names it",
)
def test_res_012() -> None: ...


@scenario(FEATURE, "With a Use above the Prompt, the Use is the first")
def test_res_013() -> None: ...
