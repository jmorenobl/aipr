import json

import pytest

from aipr.errors import StepFailedError
from aipr.execution.decide import DecideExecutor, build_request
from aipr.model import DecisionModelConfig, Field, JsonObject, JsonValue, Question, Step
from aipr.ports import HttpReply

LEVELS = ("low", "medium", "high")
STEP = Step(
    "rate",
    "decide",
    reads=("message",),
    produces=(Field("rating", "decision"),),
    next_step="end",
    questions=(Question("urgency", "score", LEVELS, "How urgent?", (("low", "It can wait."),)),),
)


class FakeClient:
    def __init__(self, answer: JsonObject) -> None:
        self.reply = HttpReply(status=200, text=json.dumps({"answers": {"urgency": answer}}))
        self.posted: list[tuple[str, JsonObject]] = []

    def post(self, url: str, body: JsonObject) -> HttpReply:
        self.posted.append((url, body))
        return self.reply


def answer(**changes: JsonValue) -> JsonObject:
    base: JsonObject = {
        "type": "score",
        "score": 1.7,
        "confidence": 0.85,
        "probabilities": {"0": 0.1, "1": 0.1, "2": 0.8},
    }
    return {**base, **changes}


def ask(raw: JsonObject) -> JsonObject:
    executor = DecideExecutor(FakeClient(raw), DecisionModelConfig("http://m", "d3"))
    return executor(STEP, {"message": "hi"}).updates


def test_score_question_is_requested_with_criteria_as_an_array() -> None:
    body = build_request(STEP, {"message": "hi"}, "d3")
    assert body["questions"] == {
        "urgency": {
            "type": "score",
            "instructions": "How urgent?",
            "criteria": ["It can wait.", "medium", "high"],
        }
    }


def test_score_answer_is_stored_under_the_label_of_the_likeliest_level() -> None:
    assert ask(answer()) == {
        "rating": {
            "urgency": {
                "value": "high",
                "confidence": 0.85,
                "score": 1.7,
                "probabilities": {"low": 0.1, "medium": 0.1, "high": 0.8},
            }
        }
    }


def test_score_tie_goes_to_the_first_level() -> None:
    tied = answer(probabilities={"0": 0.4, "1": 0.4, "2": 0.2})
    rating = ask(tied)["rating"]
    assert isinstance(rating, dict)
    urgency = rating["urgency"]
    assert isinstance(urgency, dict)
    assert urgency["value"] == "low"


@pytest.mark.parametrize(
    "raw",
    [
        answer(type="choice"),
        answer(score="high"),
        answer(confidence=None),
        answer(probabilities=[0.1]),
        answer(probabilities={"0": 0.1, "1": 0.1}),
        answer(probabilities={"0": 0.1, "1": 0.1, "2": "x"}),
    ],
)
def test_malformed_score_answer_fails_the_step(raw: JsonObject) -> None:
    with pytest.raises(StepFailedError) as caught:
        ask(raw)
    assert caught.value.reason == "urgency: not a score answer"


@pytest.mark.parametrize(
    "raw",
    [
        answer(confidence=1.2),
        answer(confidence=-0.1),
        answer(probabilities={"0": 0.1, "1": 1.4, "2": 0.8}),
        answer(probabilities={"0": -0.2, "1": 0.1, "2": 0.8}),
    ],
)
def test_score_answer_outside_zero_to_one_is_not_a_score_answer(raw: JsonObject) -> None:
    with pytest.raises(StepFailedError) as caught:
        ask(raw)
    assert (caught.value.reason, caught.value.code) == (
        "urgency: not a score answer",
        "invalid_output",
    )


def test_score_field_itself_is_not_range_checked() -> None:
    assert ask(answer(score=7)) == {
        "rating": {
            "urgency": {
                "value": "high",
                "confidence": 0.85,
                "score": 7,
                "probabilities": {"low": 0.1, "medium": 0.1, "high": 0.8},
            }
        }
    }
