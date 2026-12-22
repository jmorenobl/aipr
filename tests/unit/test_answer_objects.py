from aipr.execution.executors import _answer_object
from aipr.jsonio import answer_value


def test_plain_value_is_stored_as_an_answer_object() -> None:
    assert _answer_object(False) == {"value": False}


def test_answer_object_is_kept_whole() -> None:
    assert _answer_object({"value": "high", "confidence": 0.5}) == {
        "value": "high",
        "confidence": 0.5,
    }


def test_route_compares_the_value_of_an_answer_object() -> None:
    assert answer_value({"value": True, "confidence": 0.9}) is True
