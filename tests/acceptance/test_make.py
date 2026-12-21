"""Acceptance tests of features/make.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/make.feature"


@scenario(FEATURE, "A valid answer on the first attempt is written and validates")
def test_mak_001() -> None: ...


@scenario(FEATURE, "Scripts the agent writes are written with the procedure")
def test_mak_002() -> None: ...


@scenario(FEATURE, "Diagnostics go back to the agent with their code and line")
def test_mak_003() -> None: ...


@scenario(FEATURE, "The prompt carries the description and the language reference")
def test_mak_004() -> None: ...


@scenario(FEATURE, "Context files are added to the prompt")
def test_mak_005() -> None: ...


@scenario(
    FEATURE, "When the attempts run out nothing is written and the last diagnostics are shown"
)
def test_mak_006() -> None: ...


@scenario(FEATURE, "A file outside the allowed paths rejects the attempt and is never written")
def test_mak_007() -> None: ...


@scenario(FEATURE, "An existing folder that is not empty is refused before calling the agent")
def test_mak_008() -> None: ...


@scenario(FEATURE, "An output path that is a file is refused before calling the agent")
def test_mak_009() -> None: ...


@scenario(FEATURE, "An agent command with an unclosed quote is a usage error")
def test_mak_010() -> None: ...


@scenario(
    FEATURE,
    "The language reference tells the agent that a procedure with a script declares Requires",
)
def test_mak_011() -> None: ...


@scenario(
    FEATURE,
    "A context file that is not UTF-8 is a usage error before calling the agent",
)
def test_mak_012() -> None: ...


@scenario(FEATURE, "An output path under a file is refused before calling the agent")
def test_mak_013() -> None: ...


@scenario(FEATURE, "Every path that is not allowed counts as one error of the attempt")
def test_mak_014() -> None: ...


@scenario(FEATURE, "An agent command that cannot start is the error of its attempt")
def test_mak_015() -> None: ...
