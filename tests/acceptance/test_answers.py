"""Acceptance tests of features/answers.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/answers.feature"


@scenario(FEATURE, "A script answer written as an object drives the Route by its value")
def test_ans_001() -> None: ...


@scenario(FEATURE, "An answer object with the fields a measured answer has is kept whole")
def test_ans_002() -> None: ...


@scenario(FEATURE, "A script value of the wrong type fails the step and says why")
def test_ans_003() -> None: ...


@scenario(FEATURE, "A script label outside the choice fails the step, also inside an answer object")
def test_ans_004() -> None: ...


@scenario(FEATURE, "An answer object with a field its type does not have fails the step")
def test_ans_005() -> None: ...


@scenario(FEATURE, "A script value of a plain type is checked too")
def test_ans_006() -> None: ...


@scenario(FEATURE, "A bare answer from a script is stored as an answer object")
def test_ans_007() -> None: ...


@scenario(FEATURE, "A step that reads answers whole receives the answer objects")
def test_ans_008() -> None: ...


@scenario(FEATURE, 'A step that reads an answer\'s value receives it under "value"')
def test_ans_009() -> None: ...


@scenario(FEATURE, 'A step that reads an answer\'s confidence receives it under "confidence"')
def test_ans_010() -> None: ...


@scenario(
    FEATURE,
    'End returns an answer it reads whole as the object, and a value it reads under "value"',
)
def test_ans_011() -> None: ...


@scenario(FEATURE, "A template writes a whole answer as JSON and a field as its plain value")
def test_ans_012() -> None: ...


@scenario(
    FEATURE,
    "The State line of a prompt shows the answers the step reads as answer objects",
)
def test_ans_013() -> None: ...


@scenario(
    FEATURE,
    "A check receives the state the step reads with its answers as answer objects",
)
def test_ans_014() -> None: ...


@scenario(FEATURE, "A check receives a bare answer of the agent as an answer object")
def test_ans_015() -> None: ...


@scenario(FEATURE, "The judge sees a bare answer of the agent as an answer object")
def test_ans_016() -> None: ...


@scenario(
    FEATURE,
    "A step that reads fields of a decision's answers and an aggregation receives each "
    "under its last word",
)
def test_ans_017() -> None: ...


@scenario(
    FEATURE,
    "A template names the value of a decision's answer and of an aggregation, and End "
    "returns an aggregation's value",
)
def test_ans_018() -> None: ...


@scenario(FEATURE, "Reads of the fields of answers, of decisions and of aggregations are valid")
def test_ans_019() -> None: ...


@scenario(FEATURE, 'Two reads of one step that end in "value" are ambiguous_read')
def test_ans_020() -> None: ...


@scenario(
    FEATURE,
    "A whole key and a question of the same name in one step are ambiguous_read",
)
def test_ans_021() -> None: ...


@scenario(FEATURE, "A field an answer does not have is unknown_field")
def test_ans_022() -> None: ...


@scenario(FEATURE, "A field of a key that is not an answer is unknown_field")
def test_ans_023() -> None: ...


@scenario(FEATURE, "A field a decision's answer does not have is unknown_field")
def test_ans_024() -> None: ...


@scenario(
    FEATURE,
    "The judge sees the state the step reads with its answers as answer objects",
)
def test_ans_025() -> None: ...


@scenario(FEATURE, "A script answer with a confidence outside 0 to 1 fails the step")
def test_ans_026() -> None: ...


@scenario(FEATURE, "A script answer with a probability outside 0 to 1 fails the step")
def test_ans_027() -> None: ...


@scenario(FEATURE, "A script answer with a noul outside 0 to 1 fails the step")
def test_ans_028() -> None: ...
