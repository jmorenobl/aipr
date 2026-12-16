"""Acceptance tests of features/clauses.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/clauses.feature"


@scenario(FEATURE, "A Read after a Produce is a syntax_error that names the order of a step")
def test_cls_001() -> None: ...


@scenario(FEATURE, "A Produce after the Next_Step is a syntax_error that names the order of a step")
def test_cls_002() -> None: ...


@scenario(
    FEATURE,
    "The line of a kind after the Produce is a syntax_error: "
    "Run_Script comes before what the step produces",
)
def test_cls_003() -> None: ...


@scenario(
    FEATURE,
    "A Read after a line of the kind is a syntax_error, also when another Read came first",
)
def test_cls_004() -> None: ...


@scenario(
    FEATURE,
    "The questions of a Decide before its Read are a syntax_error on the line of the Read",
)
def test_cls_005() -> None: ...


@scenario(
    FEATURE,
    "An input of Start after its Next_Step is a syntax_error: the inputs are the lines of its kind",
)
def test_cls_006() -> None: ...


@scenario(
    FEATURE,
    "The Read of a Route after a branch is a syntax_error that names the order of a Route",
)
def test_cls_007() -> None: ...


@scenario(
    FEATURE, "A Produce after the Continue is a syntax_error: Continue is where the step goes"
)
def test_cls_008() -> None: ...


@scenario(
    FEATURE,
    "The order message writes a clause by its canonical keyword, "
    "whatever alias and case the file uses",
)
def test_cls_009() -> None: ...


@scenario(
    FEATURE,
    "Within one part of the card the clauses come in any order and Read, Use and Produce repeat",
)
def test_cls_010() -> None: ...


@scenario(
    FEATURE, "History may come before the questions, and the check of a Route between its branches"
)
def test_cls_011() -> None: ...


@scenario(FEATURE, "A Produce in End is a syntax_error that names the clauses End takes")
def test_cls_012() -> None: ...


@scenario(FEATURE, "A Next_Step in End is a syntax_error, not a cycle")
def test_cls_013() -> None: ...


@scenario(FEATURE, "A Read in Start is a syntax_error: Start reads nothing")
def test_cls_014() -> None: ...


@scenario(FEATURE, "A Produce in Start is a syntax_error: its inputs are written without a keyword")
def test_cls_015() -> None: ...


@scenario(
    FEATURE,
    "A Run_Script in a Task_Agent is a syntax_error that names the clauses a Task_Agent takes",
)
def test_cls_016() -> None: ...


@scenario(
    FEATURE, "A Prompt in an Execute is a syntax_error, and the message writes the alias as Prompt"
)
def test_cls_017() -> None: ...


@scenario(FEATURE, "A Use in a Decide is a syntax_error that names the clauses a Decide takes")
def test_cls_018() -> None: ...


@scenario(
    FEATURE,
    "The questions of a Decide in an Aggregate are a syntax_error "
    "that names the clauses an Aggregate takes",
)
def test_cls_019() -> None: ...


@scenario(FEATURE, "A Produce in a Route is a syntax_error that names the clauses a Route takes")
def test_cls_020() -> None: ...


@scenario(FEATURE, "A Next_Step in a Route is a syntax_error: its branches say where it goes")
def test_cls_021() -> None: ...


@scenario(
    FEATURE,
    "A Continue clause in a Route is a syntax_error: "
    "in a Route, Continue is the target of a branch",
)
def test_cls_022() -> None: ...


@scenario(
    FEATURE, "A Confidence_Below in a Task_Agent is a syntax_error: the check is a clause of Route"
)
def test_cls_023() -> None: ...


@scenario(
    FEATURE, "A branch line in a Task_Agent is a syntax_error: branches are a clause of Route"
)
def test_cls_024() -> None: ...


@scenario(
    FEATURE, "A key with a type in End is a syntax_error: End reads its result and declares nothing"
)
def test_cls_025() -> None: ...


@scenario(
    FEATURE,
    "A key with a type and no Produce before it is a syntax_error: it only continues a Produce",
)
def test_cls_026() -> None: ...


@scenario(FEATURE, "A second Run_Script in a step is a syntax_error on its line")
def test_cls_027() -> None: ...


@scenario(
    FEATURE, "A second Command in a step is a syntax_error: neither the first nor the last wins"
)
def test_cls_028() -> None: ...


@scenario(FEATURE, "A second Next_Step in a step is a syntax_error: a step goes to one place")
def test_cls_029() -> None: ...


@scenario(
    FEATURE,
    "A Next_Step and a Continue in one step are a syntax_error: a step takes one of the two",
)
def test_cls_030() -> None: ...


@scenario(FEATURE, "A second Produce in a Decide is a syntax_error: a decision writes one key")
def test_cls_031() -> None: ...


@scenario(
    FEATURE,
    "A second Answer_Questions block in a Decide is a syntax_error: the questions go in one block",
)
def test_cls_032() -> None: ...


@scenario(FEATURE, "A second Confidence_Below in a Route is a syntax_error: a Route has one check")
def test_cls_033() -> None: ...


@scenario(
    FEATURE,
    "A step after the exit line of a loop is a syntax_error on the step's line, "
    "not an unreachable step",
)
def test_cls_034() -> None: ...


@scenario(FEATURE, "A second exit line is a syntax_error: neither the first nor the last wins")
def test_cls_035() -> None: ...


@scenario(
    FEATURE,
    "An exit line written before the steps of the body is a syntax_error "
    "on the line of the step after it",
)
def test_cls_036() -> None: ...


@scenario(FEATURE, "A second At_Most in a loop header is a syntax_error on the header's line")
def test_cls_037() -> None: ...


@scenario(
    FEATURE,
    "Else_Fail and Else_Exit in one header are a syntax_error: an Until takes one of the two",
)
def test_cls_038() -> None: ...


@scenario(FEATURE, "A second Collect in a For header is a syntax_error: a For collects one key")
def test_cls_039() -> None: ...


@scenario(FEATURE, "The options of a loop header come in any order")
def test_cls_040() -> None: ...
