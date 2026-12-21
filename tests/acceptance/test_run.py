"""Acceptance tests of features/run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/run.feature"


@scenario(FEATURE, "An angry message goes to the script and the run ends with the ticket")
def test_run_001() -> None: ...


@scenario(FEATURE, "A calm message goes to the agent for a reply")
def test_run_002() -> None: ...


@scenario(FEATURE, "The prompt names the step, fills the interpolations and lists what to produce")
def test_run_003() -> None: ...


@scenario(FEATURE, "The script receives the state it reads on stdin")
def test_run_004() -> None: ...


@scenario(
    FEATURE,
    "An answer outside the labels is rejected and the agent is asked again with the reason",
)
def test_run_005() -> None: ...


@scenario(FEATURE, "A missing key is rejected like a wrong label")
def test_run_006() -> None: ...


@scenario(FEATURE, "After the last attempt the run fails and says why")
def test_run_007() -> None: ...


@scenario(FEATURE, "An agent that prints no JSON counts as a rejected attempt")
def test_run_008() -> None: ...


@scenario(FEATURE, 'The JSON envelope of "claude -p --output-format json" is understood')
def test_run_009() -> None: ...


@scenario(FEATURE, "A missing input is refused before any step runs")
def test_run_010() -> None: ...


@scenario(FEATURE, "A script that fails stops the run")
def test_run_011() -> None: ...


@scenario(FEATURE, "The billing-support-agent example from the AIP repository runs end to end")
def test_run_012() -> None: ...


@scenario(FEATURE, "An empty agent command is a usage error")
def test_run_013() -> None: ...


@scenario(FEATURE, "Zero attempts is a usage error")
def test_run_014() -> None: ...


@scenario(FEATURE, "An agent command that cannot start fails the step it was called for")
def test_run_015() -> None: ...


@scenario(FEATURE, "A failed step keeps every attempt and its reason in the run file")
def test_run_016() -> None: ...


@scenario(FEATURE, "An agent command with an unclosed quote is a usage error")
def test_run_017() -> None: ...


@scenario(FEATURE, "A runs folder that cannot be created is a usage error")
def test_run_018() -> None: ...


@scenario(FEATURE, "A JSON answer inside a markdown code block is understood")
def test_run_019() -> None: ...


@scenario(FEATURE, "The trace keeps the literal text of an answer that is not JSON")
def test_run_020() -> None: ...


@scenario(FEATURE, "An agent answer written as an answer object counts by its value")
def test_run_021() -> None: ...


@scenario(FEATURE, "An agent answer object with a measured field is rejected")
def test_run_022() -> None: ...


@scenario(FEATURE, "An agent command that cannot start counts as one attempt of the step")
def test_run_023() -> None: ...


@scenario(FEATURE, "An agent command that runs past its time fails the step with the code server")
def test_run_024() -> None: ...
