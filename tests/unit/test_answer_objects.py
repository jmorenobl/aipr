from aipr.executors import _plain_answer, answer_value


def test_answer_object_with_only_value_is_stored_plain() -> None:
    assert _plain_answer({"value": False}) is False


def test_answer_object_with_extra_fields_is_kept_whole() -> None:
    assert _plain_answer({"value": "high", "confidence": 0.5}) == {
        "value": "high",
        "confidence": 0.5,
    }


def test_route_compares_the_value_of_an_answer_object() -> None:
    assert answer_value({"value": True, "confidence": 0.9}) is True
