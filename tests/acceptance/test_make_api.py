"""Acceptance tests of features/make_api.feature: aipr.api.make in-process.

The ports of the library and the steps that make through it live in conftest.py.
"""

from pytest_bdd import scenario

FEATURE = "../../features/make_api.feature"


@scenario(FEATURE, "A valid first answer gives its files back, and nothing is written or printed")
def test_mka_001() -> None: ...


@scenario(FEATURE, "The diagnostics go back to the agent and its second answer is accepted")
def test_mka_002() -> None: ...


@scenario(
    FEATURE,
    "When the attempts run out the make has failed, with no files and the problems of each attempt",
)
def test_mka_003() -> None: ...


@scenario(FEATURE, "The caller's check refuses a valid folder, and that costs an attempt")
def test_mka_004() -> None: ...


@scenario(FEATURE, "The caller's check is not asked about a folder that is not valid")
def test_mka_005() -> None: ...


@scenario(
    FEATURE,
    "The given files are in the folder that is checked, in the result and named in the prompt",
)
def test_mka_006() -> None: ...


@scenario(FEATURE, "An answer that writes a given file is rejected")
def test_mka_007() -> None: ...


@scenario(FEATURE, "An answer that writes a given file under another spelling is rejected")
def test_mka_014() -> None: ...


@scenario(FEATURE, "An answer that writes where it may not is rejected")
def test_mka_015() -> None: ...


@scenario(
    FEATURE,
    "Each attempt says what it used, the rejected one too, and nothing when it was not measured",
)
def test_mka_008() -> None: ...


@scenario(FEATURE, "A make cancelled after its first attempt asks the agent no more")
def test_mka_009() -> None: ...


@scenario(FEATURE, "An agent that cannot answer fails the make at once, with its cause")
def test_mka_010() -> None: ...


@scenario(FEATURE, "Fewer than one attempt is refused before the agent is asked")
def test_mka_011() -> None: ...


@scenario(FEATURE, "A given file outside the folder is refused before the agent is asked")
def test_mka_016() -> None: ...


@scenario(FEATURE, "A given file that no procedure folder has is refused before the agent is asked")
def test_mka_017() -> None: ...


@scenario(FEATURE, "A given procedure.aip is refused before the agent is asked")
def test_mka_018() -> None: ...


@scenario(
    FEATURE,
    "A writable directory that no procedure folder has is refused before the agent is asked",
)
def test_mka_019() -> None: ...


@scenario(FEATURE, "A make id that is not a plain name is refused before the agent is asked")
def test_mka_020() -> None: ...


@scenario(FEATURE, "The observer is told each attempt, in order, as the result has them")
def test_mka_012() -> None: ...


@scenario(
    FEATURE, "With nothing given and nothing narrowed, the library asks what the command line asks"
)
def test_mka_013() -> None: ...


@scenario(FEATURE, "An error of the caller's check comes out as it is")
def test_mka_021() -> None: ...


@scenario(
    FEATURE, "Given files that cannot be written together are refused before the agent is asked"
)
def test_mka_022() -> None: ...


@scenario(FEATURE, "An answer that writes one file under two paths is rejected")
def test_mka_023() -> None: ...


@scenario(FEATURE, "The caller's check and the result see each file under its plain path")
def test_mka_024() -> None: ...


@scenario(FEATURE, "An answer with a backslash in a path is rejected")
def test_mka_025() -> None: ...


@scenario(FEATURE, "The observer is told what an attempt used when the caller's check breaks")
def test_mka_026() -> None: ...


@scenario(FEATURE, "A given aipr.toml that cannot be read is refused before the agent is asked")
def test_mka_027() -> None: ...


@scenario(FEATURE, "A call the caller stops cancels the make, and is no attempt")
def test_mka_028() -> None: ...
