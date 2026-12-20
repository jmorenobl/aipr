"""Acceptance tests of features/loop_keys.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_keys.feature"


@scenario(
    FEATURE,
    "A step in a loop body may read the pass by the loop's name, bare, or the loop whole",
)
def test_lky_001() -> None: ...


@scenario(
    FEATURE,
    "A step after a loop may read its count bare or the loop whole, "
    "and End may read it by the loop's name",
)
def test_lky_002() -> None: ...


@scenario(FEATURE, "A loop's count read inside its own body is unknown_field")
def test_lky_003() -> None: ...


@scenario(FEATURE, "A loop's pass read after the loop is unknown_field")
def test_lky_004() -> None: ...


@scenario(
    FEATURE,
    "An outer loop's count read in an inner loop's body is unknown_field, "
    "since the outer loop is still running",
)
def test_lky_005() -> None: ...


@scenario(FEATURE, "A field a loop key never has is unknown_field")
def test_lky_006() -> None: ...


@scenario(
    FEATURE,
    "A loop's count read after a Route that may send the run around the loop is unavailable_key",
)
def test_lky_007() -> None: ...


@scenario(
    FEATURE,
    "An inner loop's count read in the outer body before the inner loop is unavailable_key, "
    "even though an earlier outer pass ran it",
)
def test_lky_008() -> None: ...


@scenario(FEATURE, "A loop read whole before the loop is unavailable_key")
def test_lky_009() -> None: ...


@scenario(FEATURE, "Bare index read outside every loop body is unavailable_key")
def test_lky_010() -> None: ...


@scenario(FEATURE, "Bare iterations read where no loop has exited yet is unavailable_key")
def test_lky_011() -> None: ...


@scenario(
    FEATURE,
    "A Decide question that names a loop's count inside the loop is unknown_field, "
    "on the line of the question",
)
def test_lky_012() -> None: ...


@scenario(FEATURE, "A Route on a loop's pass is condition_on_plain_value")
def test_lky_013() -> None: ...


@scenario(FEATURE, "An Until on an outer loop's pass is condition_on_plain_value")
def test_lky_014() -> None: ...


@scenario(FEATURE, "A loop called index is reserved_key")
def test_lky_015() -> None: ...


@scenario(FEATURE, "The item of a fold called iterations is reserved_key")
def test_lky_016() -> None: ...


@scenario(FEATURE, "The list a For collects into called index is reserved_key")
def test_lky_017() -> None: ...


@scenario(FEATURE, "An input of Start called iterations is reserved_key")
def test_lky_018() -> None: ...


@scenario(FEATURE, "A key named like a loop is duplicate_name")
def test_lky_019() -> None: ...


@scenario(FEATURE, "The item of a fold named like a loop inside it is duplicate_name")
def test_lky_020() -> None: ...


@scenario(FEATURE, "The list a For collects into named like a loop is duplicate_name")
def test_lky_021() -> None: ...


@scenario(
    FEATURE,
    "A For's count read inside its own body is unknown_field, and the message calls it a For",
)
def test_lky_022() -> None: ...


@scenario(FEATURE, "End may read a loop that only some paths ran")
def test_lky_023() -> None: ...


@scenario(
    FEATURE,
    "A bare iterations read after a Route that may send the run around every loop "
    "is unavailable_key",
)
def test_lky_024() -> None: ...


@scenario(FEATURE, "An aggregation over a loop's count is condition_on_plain_value")
def test_lky_025() -> None: ...


@scenario(FEATURE, "An aggregation over the bare index is condition_on_plain_value")
def test_lky_026() -> None: ...


@scenario(FEATURE, "A loop's key as the list of a fold is type_mismatch")
def test_lky_027() -> None: ...


@scenario(FEATURE, "A loop's count as the list of a For is type_mismatch")
def test_lky_028() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a loop's count written exactly as the Read "
    "is still condition_on_plain_value",
)
def test_lky_029() -> None: ...


@scenario(
    FEATURE,
    "An Aggregate before a loop that reads the loop's key is unavailable_key on its Read",
)
def test_lky_030() -> None: ...
