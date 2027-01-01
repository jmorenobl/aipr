"""Acceptance tests of features/api.feature: aipr.api called in-process with in-memory ports.

The steps live in conftest.py: other features talk to the library the same way.
"""

from pytest_bdd import scenario

FEATURE = "../../features/api.feature"


@scenario(FEATURE, "A run returns its result and keeps the run id it was given")
def test_api_001() -> None: ...


@scenario(FEATURE, "A run that fails is a result with its code and its step, not an exception")
def test_api_002() -> None: ...


@scenario(FEATURE, "A loop that fails names the loop, not a step")
def test_api_003() -> None: ...


@scenario(FEATURE, "Inputs that do not fit Start are refused before the run starts")
def test_api_004() -> None: ...


@scenario(FEATURE, "A run id that is not a plain name is refused")
def test_api_005() -> None: ...


@scenario(FEATURE, "Fewer than one attempt is refused")
def test_api_006() -> None: ...


@scenario(FEATURE, "A configured judge that the caller cannot build is refused, never skipped")
def test_api_007() -> None: ...


@scenario(FEATURE, "A Decide step without a decision port is refused")
def test_api_008() -> None: ...


@scenario(FEATURE, "A folder that is not valid raises ProcedureError with its diagnostics as data")
def test_api_009() -> None: ...


@scenario(FEATURE, "A valid folder is loaded with its name, its version and its warnings")
def test_api_010() -> None: ...


@scenario(FEATURE, "Two runs at the same time in two threads do not mix their states")
def test_api_011() -> None: ...


@scenario(FEATURE, "The agent and the judge are told which step asks and which attempt it is")
def test_api_012() -> None: ...


@scenario(FEATURE, "Inside a loop the agent is told the pass")
def test_api_013() -> None: ...


@scenario(
    FEATURE, "An agent that cannot open files gets the references by their path in the procedure"
)
def test_api_014() -> None: ...


@scenario(FEATURE, "The run file says the version of its format")
def test_api_015() -> None: ...


@scenario(FEATURE, "A run file that cannot be saved raises StoreError and stops the run")
def test_api_016() -> None: ...


@scenario(FEATURE, "An unexpected error of a port comes out as it is and the last save stands")
def test_api_017() -> None: ...


@scenario(FEATURE, "The inputs Start declares are data the caller can check before a run")
def test_api_018() -> None: ...


@scenario(FEATURE, "A judge that judge_for cannot give is refused, never skipped")
def test_api_019() -> None: ...


@scenario(FEATURE, "An error of the script port in a check is not the agent's")
def test_api_020() -> None: ...


@scenario(FEATURE, "An answer nested too deep to read is a bad answer")
def test_api_021() -> None: ...


@scenario(FEATURE, "Inputs that are not JSON are refused before the run starts")
def test_api_022() -> None: ...


@scenario(FEATURE, "A Decide step runs with the caller's decision port")
def test_api_023() -> None: ...


@scenario(FEATURE, "An answer nested too deep to keep is a bad answer")
def test_api_024() -> None: ...


@scenario(FEATURE, "The decision model given for a run is asked instead of the one in aipr.toml")
def test_api_025() -> None: ...


@scenario(FEATURE, "A run that had no decision model goes on with the one given to resume it")
def test_api_026() -> None: ...


@scenario(FEATURE, "A decision model with no address is refused before the run starts")
def test_api_027() -> None: ...
