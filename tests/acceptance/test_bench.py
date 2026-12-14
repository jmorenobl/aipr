"""Acceptance tests of features/bench.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/bench.feature"


@scenario(FEATURE, "Each arm runs the procedure the number of times given")
def test_ben_001() -> None: ...


@scenario(FEATURE, "Without --repeat each arm runs five times")
def test_ben_002() -> None: ...


@scenario(FEATURE, "The arms take turns, an aipr run first")
def test_ben_003() -> None: ...


@scenario(FEATURE, "The time of an aipr run covers every attempt")
def test_ben_004() -> None: ...


@scenario(FEATURE, "Each aipr run leaves its run file, and the skill arm leaves none")
def test_ben_005() -> None: ...


@scenario(
    FEATURE,
    "The skill prompt carries the procedure, its files, the inputs and the keys to print",
)
def test_ben_006() -> None: ...


@scenario(FEATURE, "A skill answer without a key every path produces does not complete")
def test_ben_007() -> None: ...


@scenario(
    FEATURE,
    "A skill answer may leave out keys only some paths produce, "
    "and keys End does not read are dropped",
)
def test_ben_008() -> None: ...


@scenario(FEATURE, "A skill answer with a key of the wrong type does not complete")
def test_ben_009() -> None: ...


@scenario(
    FEATURE,
    "A skill answer that is not a JSON object does not complete and is kept as text",
)
def test_ben_010() -> None: ...


@scenario(FEATURE, "A skill answer inside the claude -p envelope and a code block is understood")
def test_ben_011() -> None: ...


@scenario(FEATURE, "An aipr run that fails gives its reason, and the bench still exits with 0")
def test_ben_012() -> None: ...


@scenario(FEATURE, "The skill arm uses --skill-cmd when it is given")
def test_ben_013() -> None: ...


@scenario(FEATURE, "A check that passes on both arms")
def test_ben_014() -> None: ...


@scenario(FEATURE, "A completed run fails when the check fails, with what the check printed")
def test_ben_015() -> None: ...


@scenario(FEATURE, "The check does not run on a run that did not complete")
def test_ben_016() -> None: ...


@scenario(FEATURE, "A check that is not a file is refused before any agent runs")
def test_ben_017() -> None: ...


@scenario(FEATURE, "An invalid procedure is refused before any agent runs")
def test_ben_018() -> None: ...


@scenario(FEATURE, "A missing input is refused before any agent runs")
def test_ben_019() -> None: ...


@scenario(FEATURE, "--repeat must be at least 1")
def test_ben_020() -> None: ...


@scenario(FEATURE, "Inputs that are not a JSON object are refused")
def test_ben_021() -> None: ...


@scenario(FEATURE, "The tokens, cost and turns of an aipr run add up every attempt")
def test_ben_022() -> None: ...


@scenario(FEATURE, "The judge's calls count in the aipr run")
def test_ben_023() -> None: ...


@scenario(FEATURE, "The skill run takes its tokens, cost and turns from its envelope")
def test_ben_024() -> None: ...


@scenario(FEATURE, "A call without the envelope leaves its run unmeasured, not at zero")
def test_ben_025() -> None: ...


@scenario(
    FEATURE,
    "Token and cost means cover only the measured runs, and tokens in count the cache",
)
def test_ben_026() -> None: ...


@scenario(FEATURE, "The report has a header, one line per arm and one line per failed run")
def test_ben_027() -> None: ...


@scenario(FEATURE, "The report says how many runs were measured, and the median and mean differ")
def test_ben_028() -> None: ...


@scenario(FEATURE, "With a Decide, the aipr arm counts its decisions")
def test_ben_029() -> None: ...


@scenario(
    FEATURE,
    "A run with no agent call spends no tokens, and the report counts its decisions",
)
def test_ben_030() -> None: ...


@scenario(
    FEATURE,
    "A key every path produces is required even if Start does not give it, "
    "and a decision must be an object",
)
def test_ben_031() -> None: ...


@scenario(
    FEATURE,
    "The skill agent works in a fresh copy of the folder, without aipr.toml, deleted afterwards",
)
def test_ben_032() -> None: ...
