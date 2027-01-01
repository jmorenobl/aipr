"""Acceptance tests of features/pause_answers.feature: the answers to a pause, through the CLI."""

from pytest_bdd import scenario

FEATURE = "../../features/pause_answers.feature"


@scenario(FEATURE, "Every fault is named, nothing is applied and the pause can be answered again")
def test_pan_001() -> None: ...


@scenario(FEATURE, "An answer object has only its value")
def test_pan_002() -> None: ...


@scenario(
    FEATURE,
    "The one task may be answered by its index, and a task that does not exist is refused",
)
def test_pan_003() -> None: ...


@scenario(FEATURE, "A check of the step refuses an answer from outside")
def test_pan_004() -> None: ...


@scenario(FEATURE, "The judge of the step judges an answer from outside, once the rest has passed")
def test_pan_005() -> None: ...


@scenario(FEATURE, "A judge that does not run rejects nothing, and the pause stands")
def test_pan_006() -> None: ...


@scenario(FEATURE, "A late answer to a pause that is over does not count for the next one")
def test_pan_007() -> None: ...


@scenario(
    FEATURE,
    "The agent never answers a pause: resuming a paused run without answers is refused",
)
def test_pan_008() -> None: ...


@scenario(FEATURE, "A run that is not paused takes no answers")
def test_pan_009() -> None: ...


@scenario(FEATURE, "Answers that do not name their pause are refused")
def test_pan_010() -> None: ...


@scenario(FEATURE, "A procedure that changed while the run waited is refused and the pause stands")
def test_pan_011() -> None: ...


@scenario(FEATURE, "The answers go through the gates of the aipr.toml of now")
def test_pan_012() -> None: ...


@scenario(FEATURE, "A cancelled pause takes no answers, and resuming the run asks again")
def test_pan_013() -> None: ...


@scenario(FEATURE, "Only a paused run can be cancelled from outside")
def test_pan_014() -> None: ...
