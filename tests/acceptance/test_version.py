"""Acceptance tests of features/version.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/version.feature"


@scenario(
    FEATURE,
    "The run file names the bundle it ran, with the id the reference compiler gives the folder",
)
def test_ver_001() -> None: ...


@scenario(FEATURE, "A changed file in a resource folder changes the bundle id of the run")
def test_ver_002() -> None: ...


@scenario(
    FEATURE,
    "aipr.toml, files outside the resource folders, __pycache__ and .DS_Store "
    "do not change the bundle id of the run",
)
def test_ver_003() -> None: ...


@scenario(FEATURE, "A run that fails at its first agent step names the bundle it ran")
def test_ver_004() -> None: ...


@scenario(FEATURE, "With --aip-home the run file and the record name the same bundle")
def test_ver_005() -> None: ...


@scenario(FEATURE, "The run file of a bench run names the bundle too")
def test_ver_006() -> None: ...


@scenario(FEATURE, "The run file names the aipr.toml it ran with, apart from the bundle")
def test_ver_007() -> None: ...


@scenario(FEATURE, "Without aipr.toml the config id is null")
def test_ver_008() -> None: ...


@scenario(FEATURE, "The trace starts with the bundle the run ran")
def test_ver_009() -> None: ...


@scenario(FEATURE, "With an aipr.toml the trace names it on its second line")
def test_ver_010() -> None: ...


@scenario(FEATURE, "The trace of one step starts with the bundle too")
def test_ver_011() -> None: ...


@scenario(
    FEATURE,
    "A run file written before runs named their bundle is still traced, with no bundle line",
)
def test_ver_012() -> None: ...


@scenario(
    FEATURE,
    "The JSON trace of a run file written before runs named their bundle has no ids",
)
def test_ver_013() -> None: ...


@scenario(FEATURE, "An aipr.toml that is a directory is refused by validate")
def test_ver_014() -> None: ...


@scenario(FEATURE, "An aipr.toml that is a directory stops the run before any step")
def test_ver_015() -> None: ...


@scenario(FEATURE, "An aipr.toml that is a link to nothing is refused too")
def test_ver_016() -> None: ...


@scenario(FEATURE, "Files in resource folders that are links enter the bundle id of the run")
def test_ver_017() -> None: ...


@scenario(
    FEATURE,
    "A folder linked inside a resource folder does not change the bundle id of the run",
)
def test_ver_018() -> None: ...
