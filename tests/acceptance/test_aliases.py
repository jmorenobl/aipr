"""Acceptance tests of features/aliases.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/aliases.feature"


@scenario(FEATURE, "Agent_Task opens a Task_Agent")
def test_ali_001() -> None: ...


@scenario(FEATURE, "Input declares an input of Start and reads a key in any other step")
def test_ali_002() -> None: ...


@scenario(FEATURE, "Go_To says where a step goes and where a loop exits")
def test_ali_003() -> None: ...


@scenario(FEATURE, "Run and Script name the script of an Execute")
def test_ali_004() -> None: ...


@scenario(FEATURE, "Uses, Asset and Reference name the files a step uses")
def test_ali_005() -> None: ...


@scenario(
    FEATURE,
    "A file named with an alias is checked like any other, and the diagnostic keeps its wording",
)
def test_ali_006() -> None: ...


@scenario(FEATURE, "When may come before a branch, on some lines and not on others")
def test_ali_007() -> None: ...


@scenario(
    FEATURE, "A branch written with When is a branch: a value without one is still missing_branch"
)
def test_ali_008() -> None: ...


@scenario(
    FEATURE,
    "Next_Pass ends a pass, as the last clause of a step and as the target of a branch",
)
def test_ali_009() -> None: ...


@scenario(FEATURE, "Max is the cap of a loop")
def test_ali_010() -> None: ...


@scenario(FEATURE, "An alias is accepted in any case")
def test_ali_011() -> None: ...


@scenario(FEATURE, "A diagnostic names the canonical keyword, whatever alias was written")
def test_ali_012() -> None: ...


@scenario(
    FEATURE,
    "A list that ends in a comma before an alias is a syntax_error that names the alias as written",
)
def test_ali_013() -> None: ...


@scenario(FEATURE, "When without its arrow is a syntax_error at the line of the When")
def test_ali_014() -> None: ...


@scenario(FEATURE, "A key, a step and a label may still be called like an alias")
def test_ali_015() -> None: ...


@scenario(FEATURE, "Next_Pass as the exit of a nested loop ends the outer pass")
def test_ali_016() -> None: ...
