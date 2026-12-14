"""Acceptance tests of features/nested.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/nested.feature"


@scenario(FEATURE, "A loop inside another loop validates")
def test_nst_001() -> None: ...


@scenario(FEATURE, "A loop inside a For loop validates")
def test_nst_002() -> None: ...


@scenario(FEATURE, "A For loop inside another loop validates")
def test_nst_003() -> None: ...


@scenario(FEATURE, "Loops nest three deep")
def test_nst_004() -> None: ...


@scenario(FEATURE, "The ticket-triage example validates")
def test_nst_005() -> None: ...


@scenario(FEATURE, "The dynamic-policy example validates")
def test_nst_006() -> None: ...


@scenario(
    FEATURE,
    "An inner loop may exit to a step of the outer body, which reads its iterations",
)
def test_nst_007() -> None: ...


@scenario(FEATURE, "An outer Until may watch an answer only the inner body produces")
def test_nst_008() -> None: ...


@scenario(FEATURE, "A nested loop without an exit line is missing_loop_exit on its header")
def test_nst_009() -> None: ...


@scenario(
    FEATURE,
    "Continue as the exit line of a loop that is not nested is continue_outside_loop",
)
def test_nst_010() -> None: ...


@scenario(
    FEATURE,
    "An inner loop that exits to a step outside the outer body "
    "is flow_leaves_body on its exit line",
)
def test_nst_011() -> None: ...


@scenario(
    FEATURE,
    "A step of the outer body that points into the inner body is jump_into_body",
)
def test_nst_012() -> None: ...


@scenario(
    FEATURE,
    "A step of the outer body that leads back to the inner loop is cycle_without_loop",
)
def test_nst_013() -> None: ...


@scenario(
    FEATURE,
    "A nested loop named like the loop around it is duplicate_step on its header",
)
def test_nst_014() -> None: ...


@scenario(
    FEATURE,
    "The iterations of a loop inside a For are not available after the For",
)
def test_nst_015() -> None: ...


@scenario(
    FEATURE,
    "A key only some passes of an inner Until loop reach is not available after it",
)
def test_nst_016() -> None: ...


@scenario(
    FEATURE,
    "Two steps of one pass that produce the same key are duplicate_producer",
)
def test_nst_017() -> None: ...


@scenario(
    FEATURE,
    "A step after an inner loop that produces a key the inner body produces is duplicate_producer",
)
def test_nst_018() -> None: ...


@scenario(
    FEATURE,
    "A step of an inner loop may rewrite a key a step of the outer body produced",
)
def test_nst_019() -> None: ...


@scenario(
    FEATURE,
    "The text graph writes a nested loop after the loop around it, "
    "and its Continue exit goes to that loop",
)
def test_nst_020() -> None: ...


@scenario(
    FEATURE,
    "The text graph points a loop whose body starts with a loop at that loop",
)
def test_nst_021() -> None: ...


@scenario(
    FEATURE,
    "The Mermaid graph draws a nested loop as a subgraph inside the subgraph of the loop around it",
)
def test_nst_022() -> None: ...


@scenario(
    FEATURE,
    "A step of the inner body that goes to a step of the outer body is flow_leaves_body",
)
def test_nst_023() -> None: ...


@scenario(
    FEATURE,
    "The Mermaid graph sends the Continue exit of a nested loop to the loop around it",
)
def test_nst_024() -> None: ...
