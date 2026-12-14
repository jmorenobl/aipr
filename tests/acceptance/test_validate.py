"""Acceptance tests of features/validate.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/validate.feature"


@scenario(FEATURE, "A valid procedure is accepted")
def test_val_001() -> None: ...


@scenario(FEATURE, "Comments, keyword case, aliases and With/On are accepted")
def test_val_002() -> None: ...


@scenario(FEATURE, "A procedure without End is rejected")
def test_val_003() -> None: ...


@scenario(FEATURE, "A step that points to a step that does not exist is rejected with its line")
def test_val_004() -> None: ...


@scenario(FEATURE, "A step that nothing reaches is rejected")
def test_val_005() -> None: ...


@scenario(FEATURE, "A key read before any step produces it is rejected")
def test_val_006() -> None: ...


@scenario(FEATURE, "A route must name every label of the answer it reads")
def test_val_007() -> None: ...


@scenario(FEATURE, "A script that does not exist is rejected")
def test_val_008() -> None: ...


@scenario(FEATURE, "A question type aipr does not support yet is reported as unsupported")
def test_val_009() -> None: ...


@scenario(FEATURE, "Diagnostics can be printed as JSON")
def test_val_010() -> None: ...


@scenario(FEATURE, "The billing-support-agent example from the AIP repository is accepted")
def test_val_011() -> None: ...


@scenario(FEATURE, "A line that is not part of any step is rejected")
def test_val_012() -> None: ...


@scenario(FEATURE, "Two steps with the same name are rejected")
def test_val_013() -> None: ...


@scenario(FEATURE, "A step without its closing brace is rejected")
def test_val_014() -> None: ...


@scenario(FEATURE, "A script outside the procedure folder is rejected")
def test_val_015() -> None: ...


@scenario(FEATURE, "A script with an absolute path is rejected")
def test_val_016() -> None: ...


@scenario(FEATURE, "JSON diagnostics keep the code of an error found on a line")
def test_val_017() -> None: ...


@scenario(FEATURE, "A procedure.aip without a Procedure header is a syntax error")
def test_val_018() -> None: ...
