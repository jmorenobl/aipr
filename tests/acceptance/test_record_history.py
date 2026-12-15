"""Acceptance tests of features/record_history.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/record_history.feature"


@scenario(FEATURE, "Each entry says when it was written")
def test_rec_017() -> None: ...


@scenario(
    FEATURE,
    "Each entry keeps what the step read and what it produced, answers as answer objects",
)
def test_rec_018() -> None: ...


@scenario(
    FEATURE,
    "The recorded state and aipr's own run file both keep answers as answer objects",
)
def test_rec_019() -> None: ...


@scenario(FEATURE, "A route's entry says what it read, the branch word it took and where it went")
def test_rec_020() -> None: ...


@scenario(
    FEATURE,
    "An agent task's entry keeps the step's prompt as rendered, "
    "without aipr's own lines, and its named references",
)
def test_rec_021() -> None: ...


@scenario(
    FEATURE,
    "An agent task's entry lists the references it was handed, "
    "with their descriptions, and no assets",
)
def test_rec_022() -> None: ...


@scenario(
    FEATURE, "An agent task's entry names the agent program that answered, not its whole command"
)
def test_rec_023() -> None: ...


@scenario(
    FEATURE,
    "An agent task's entry adds up the wait for every answer, and its own time leaves the wait out",
)
def test_rec_024() -> None: ...


@scenario(FEATURE, "A script's entry keeps the script and what aipr gave it on stdin")
def test_rec_025() -> None: ...


@scenario(
    FEATURE, "A decision's entry names the model and endpoint, and keeps the answer objects whole"
)
def test_rec_026() -> None: ...


@scenario(
    FEATURE,
    "A route on a decision reads its dotted key, and a confidence check that fires "
    "takes no branch word",
)
def test_rec_027() -> None: ...


@scenario(
    FEATURE,
    "An aggregation's entry keeps every resolution, and its result and the state hold "
    "answer objects",
)
def test_rec_028() -> None: ...


@scenario(
    FEATURE,
    "A decision's entry says the history was sent when the Decide has History true, "
    "with no new field",
)
def test_rec_030() -> None: ...
