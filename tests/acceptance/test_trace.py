"""Acceptance tests of features/trace.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/trace.feature"


@scenario(FEATURE, "The trace lists every step that ran, in order, with its attempts")
def test_tra_001() -> None: ...


@scenario(FEATURE, "The trace of one step shows each attempt and why it was rejected")
def test_tra_002() -> None: ...


@scenario(FEATURE, "The run file is JSON and records the status and the result")
def test_tra_003() -> None: ...


@scenario(FEATURE, "An unknown run id is an error")
def test_tra_004() -> None: ...


@scenario(FEATURE, "A run id that is a path is an error")
def test_tra_005() -> None: ...


@scenario(FEATURE, "A run file outside the runs folder is never read, even when it exists")
def test_tra_006() -> None: ...


@scenario(FEATURE, "A run id with a folder separator is an error, even inside the runs folder")
def test_tra_007() -> None: ...


@scenario(
    FEATURE,
    'The JSON trace lists each entry once, under "trace", as the run file does',
)
def test_tra_008() -> None: ...
