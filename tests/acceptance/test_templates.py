"""Acceptance tests of features/templates.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/templates.feature"


@scenario(
    FEATURE,
    "A description that interpolates a key nothing produces is unknown_key at the line of the step",
)
def test_tpl_001() -> None: ...


@scenario(
    FEATURE,
    "A description given by a named string is checked at the line of the step that uses it",
)
def test_tpl_002() -> None: ...


@scenario(
    FEATURE,
    "A prompt file that interpolates a key nothing produces is unknown_key "
    "at the line of the Prompt",
)
def test_tpl_003() -> None: ...


@scenario(FEATURE, "A prompt that interpolates a key only some paths produce is unavailable_key")
def test_tpl_004() -> None: ...


@scenario(FEATURE, "A prompt that interpolates a field of a plain key is unknown_field")
def test_tpl_005() -> None: ...


@scenario(FEATURE, "A prompt that interpolates a field an answer does not have is unknown_field")
def test_tpl_006() -> None: ...


@scenario(
    FEATURE,
    "A prompt that interpolates a question a decision does not ask is unknown_field",
)
def test_tpl_007() -> None: ...


@scenario(
    FEATURE,
    "A prompt in a loop body that interpolates the loop's iterations is unknown_field",
)
def test_tpl_008() -> None: ...


@scenario(FEATURE, "A question may interpolate the value of an answer")
def test_tpl_009() -> None: ...


@scenario(
    FEATURE,
    "A question that interpolates a field of a plain key is unknown_field "
    "at the line of the question",
)
def test_tpl_010() -> None: ...


@scenario(
    FEATURE,
    "A prompt may interpolate a key the step does not Read, and any other brace is a brace",
)
def test_tpl_011() -> None: ...


@scenario(FEATURE, "With a Prompt, the file is the template and the description is not")
def test_tpl_012() -> None: ...


@scenario(
    FEATURE,
    "Only a prompt and a question are templates: a brace in any other description is a brace",
)
def test_tpl_013() -> None: ...
