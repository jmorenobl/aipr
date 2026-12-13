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
