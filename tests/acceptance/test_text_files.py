"""Acceptance tests of features/text_files.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/text_files.feature"


@scenario(FEATURE, "A prompt file that is not UTF-8 is unsupported at the line of its Prompt")
def test_txt_001() -> None: ...


@scenario(
    FEATURE, "A run refuses an asset that is not UTF-8 before any step: the script is not launched"
)
def test_txt_002() -> None: ...


@scenario(
    FEATURE,
    "A procedure.aip that is not UTF-8 is a syntax_error at the line of the first byte that is not",
)
def test_txt_003() -> None: ...


@scenario(FEATURE, "An aipr.toml that is not UTF-8 is a syntax_error of aipr.toml")
def test_txt_004() -> None: ...


@scenario(
    FEATURE, "A reference that is not UTF-8 is still named to the agent: aipr does not read it"
)
def test_txt_005() -> None: ...
