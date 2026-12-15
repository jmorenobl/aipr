"""Acceptance tests of features/names.feature; the steps live in conftest.py."""

from pytest_bdd import scenario

FEATURE = "../../features/names.feature"


@scenario(FEATURE, "A named string defined twice is duplicate_name at the second definition")
def test_nam_001() -> None: ...


@scenario(
    FEATURE,
    "A second definition far from the first, below the steps, is duplicate_name at its own line",
)
def test_nam_002() -> None: ...


@scenario(
    FEATURE,
    "A step whose description names a string nobody defined is unknown_name "
    "at the line of the step",
)
def test_nam_003() -> None: ...


@scenario(
    FEATURE,
    "A produced key whose description names a string nobody defined is unknown_name "
    "at the line of its Produce",
)
def test_nam_004() -> None: ...


@scenario(
    FEATURE,
    "A question whose instruction names a string nobody defined is unknown_name "
    "at the line of the question",
)
def test_nam_005() -> None: ...


@scenario(
    FEATURE,
    "A header line that names a string nobody defined is unknown_name at the line of its keyword",
)
def test_nam_006() -> None: ...


@scenario(
    FEATURE,
    "A named string nothing uses is an info, printed before the ok line, "
    "and the procedure validates",
)
def test_nam_007() -> None: ...


@scenario(
    FEATURE, "Infos and warnings are printed in the order of their lines, each with its severity"
)
def test_nam_008() -> None: ...


@scenario(
    FEATURE, "The info of an unused named string is in the JSON diagnostics of a valid procedure"
)
def test_nam_009() -> None: ...


@scenario(
    FEATURE,
    "A name counts as used wherever a string may be written, "
    "so only the one nothing uses is reported",
)
def test_nam_010() -> None: ...


@scenario(FEATURE, "A named string may be the text of a criterion")
def test_nam_011() -> None: ...


@scenario(
    FEATURE,
    "An error is reported alone: the unused names of a procedure that does not validate "
    "are not printed",
)
def test_nam_012() -> None: ...


@scenario(
    FEATURE,
    "A criterion whose text names a string nobody defined is unknown_name "
    "at the line of the criterion",
)
def test_nam_013() -> None: ...


@scenario(
    FEATURE,
    "The first error in the file wins: an unknown name above a second definition "
    "is the one reported",
)
def test_nam_014() -> None: ...
