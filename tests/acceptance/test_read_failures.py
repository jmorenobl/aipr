"""Acceptance tests of features/read_failures.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/read_failures.feature"


@scenario(
    FEATURE,
    "Inputs of the declared types start the run: a whole number is a float, "
    "and an answer given bare or as its object is kept as an answer object",
)
def test_rdf_001() -> None: ...


@scenario(FEATURE, "A number where Start declares a string is refused before any step runs")
def test_rdf_002() -> None: ...


@scenario(FEATURE, "true given as an integer input is refused")
def test_rdf_003() -> None: ...


@scenario(FEATURE, "A text given as a float input is refused")
def test_rdf_004() -> None: ...


@scenario(FEATURE, "A text given as a boolean input is refused")
def test_rdf_005() -> None: ...


@scenario(FEATURE, "A text given as a list input is refused")
def test_rdf_006() -> None: ...


@scenario(FEATURE, "A list given as an object input is refused")
def test_rdf_007() -> None: ...


@scenario(FEATURE, "A text given as a true_or_false input is refused")
def test_rdf_008() -> None: ...


@scenario(FEATURE, "A choice input outside its labels is refused")
def test_rdf_009() -> None: ...


@scenario(FEATURE, "A score input given as an answer object is judged by its value")
def test_rdf_010() -> None: ...


@scenario(
    FEATURE,
    "With two inputs of another type the first one Start declares is named, "
    "in whatever order they are given",
)
def test_rdf_011() -> None: ...


@scenario(
    FEATURE,
    "An input Start does not declare is refused before any type is looked at: "
    "the state holds only declared keys",
)
def test_rdf_012() -> None: ...


@scenario(FEATURE, "An answer given as an input carries its value and nothing else")
def test_rdf_013() -> None: ...


@scenario(
    FEATURE,
    "A step that reads a key only the body of a fold over an empty list would have written "
    "fails before the agent is asked",
)
def test_rdf_014() -> None: ...


@scenario(
    FEATURE, "The same procedure over a list with one note hands the step what the pass wrote"
)
def test_rdf_015() -> None: ...


@scenario(FEATURE, "An Execute whose second Read finds no key fails before its script is launched")
def test_rdf_016() -> None: ...


@scenario(
    FEATURE, "A Route with no answer to read fails for the missing key, not for a missing branch"
)
def test_rdf_017() -> None: ...


@scenario(FEATURE, "End leaves out a key the run did not produce and the run ends well")
def test_rdf_018() -> None: ...


@scenario(FEATURE, "A field an agent's answer does not carry is not in the state")
def test_rdf_019() -> None: ...


@scenario(FEATURE, "A typed Read on the item of a list fails the pass whose item has another type")
def test_rdf_020() -> None: ...


@scenario(
    FEATURE,
    "A typed Read of an answer is judged by the answer's value, whole or by its field, "
    "and a choice needs no labels there",
)
def test_rdf_021() -> None: ...


@scenario(
    FEATURE,
    "An item that is not a list fails the run at the loop that goes over it, "
    "with invalid_input and no step",
)
def test_rdf_022() -> None: ...


@scenario(FEATURE, "A Decide whose Read finds no key fails before the decision model is asked")
def test_rdf_023() -> None: ...


@scenario(FEATURE, "A number with a fraction given as an integer input is refused")
def test_rdf_024() -> None: ...


@scenario(
    FEATURE,
    "Inputs with NaN are not a JSON object and are refused before any step runs",
)
def test_rdf_025() -> None: ...
