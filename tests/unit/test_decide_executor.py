import json

import pytest

from aipr.errors import StepFailedError
from aipr.execution.decide import DecideExecutor, build_request
from aipr.model import DecisionModelConfig, Field, JsonObject, Question, Step
from aipr.ports import HttpReply

MODEL = DecisionModelConfig("http://model/v1", "d3")

STEP = Step(
    "classify",
    "decide",
    reads=("message",),
    produces=(),
    next_step="end",
    questions=(
        Question(
            "billing",
            "true_or_false",
            instruction="About {topic}?",
            criteria=(("true", "a charge"),),
        ),
        Question("tone", "choice", ("angry", "calm"), "Tone?", (("angry", "upset"),)),
    ),
)
DECISION_STEP = Step(
    "classify",
    "decide",
    reads=STEP.reads,
    produces=(Field("c", "decision"),),
    next_step="end",
    questions=STEP.questions,
)
GOOD: JsonObject = {
    "model": "d3b",
    "answers": {
        "billing": {"type": "noul", "noul": 0.9, "extra": 1},
        "tone": {
            "type": "choice",
            "choice": "angry",
            "probabilities": {"angry": 0.9, "calm": 0.1},
            "confidence": 0.8,
        },
    },
}


class FakeClient:
    def __init__(self, reply: HttpReply) -> None:
        self.reply = reply
        self.posted: list[tuple[str, JsonObject]] = []

    def post(self, url: str, body: JsonObject) -> HttpReply:
        self.posted.append((url, body))
        return self.reply


def run(reply: HttpReply, model: DecisionModelConfig | None = MODEL) -> FakeClient:
    client = FakeClient(reply)
    DecideExecutor(client, model)(DECISION_STEP, {"message": "hi", "topic": {"a": 1}})
    return client


def failure(reply: HttpReply) -> str:
    with pytest.raises(StepFailedError) as caught:
        run(reply)
    return caught.value.reason


def ok(body: object, status: int = 200) -> HttpReply:
    return HttpReply(status=status, text=json.dumps(body))


def test_request_interpolates_json_values_and_fills_choice_criteria() -> None:
    body = build_request(STEP, {"message": "hi", "topic": {"a": 1}}, "d3")
    assert body["questions"] == {
        "billing": {
            "type": "noul",
            "instructions": 'About {"a": 1}?',
            "criteria": {"true": "a charge"},
        },
        "tone": {
            "type": "choice",
            "instructions": "Tone?",
            "criteria": {"angry": "upset", "calm": "calm"},
        },
    }


def test_request_leaves_unknown_placeholder() -> None:
    body = build_request(STEP, {"message": "hi"}, "d3")
    assert "About {topic}?" in json.dumps(body)


def test_answers_are_stored_whole_with_the_replying_model() -> None:
    outcome = DecideExecutor(FakeClient(ok(GOOD)), MODEL)(
        DECISION_STEP, {"message": "hi", "topic": "t"}
    )
    assert outcome.updates == {
        "c": {
            "billing": {"value": True, "confidence": 0.8, "noul": 0.9},
            "tone": {
                "value": "angry",
                "confidence": 0.8,
                "probabilities": {"angry": 0.9, "calm": 0.1},
            },
        }
    }
    assert outcome.extra["answered_by"] == {"model": "d3b", "endpoint": "http://model/v1"}


def test_configured_model_is_named_when_reply_has_none() -> None:
    reply = {key: value for key, value in GOOD.items() if key != "model"}
    outcome = DecideExecutor(FakeClient(ok(reply)), MODEL)(DECISION_STEP, {"message": "hi"})
    assert outcome.extra["answered_by"] == {"model": "d3", "endpoint": "http://model/v1"}


def test_no_decision_model_fails() -> None:
    with pytest.raises(StepFailedError) as caught:
        run(ok(GOOD), None)
    assert caught.value.reason.startswith("no_decision_model: classify is a decision")


def test_http_error_reports_the_error_field() -> None:
    assert failure(ok({"error": "boom"}, 500)).endswith("failed on classify: HTTP 500: boom")


def test_http_error_reports_plain_text() -> None:
    assert failure(HttpReply(status=502, text="bad gateway")).endswith("HTTP 502: bad gateway")


def test_unreachable_model_fails() -> None:
    assert failure(HttpReply(status=None, text="refused")).endswith("unreachable: refused")


def test_reply_that_is_not_an_object_fails() -> None:
    assert failure(HttpReply(status=200, text="nope")).endswith("the reply is not a JSON object")


def test_reply_without_answers_fails() -> None:
    assert failure(ok({"model": "d3"})).endswith("the reply has no answers")


def test_missing_answer_fails() -> None:
    answers = {"tone": {"type": "choice", "choice": "calm", "probabilities": {}, "confidence": 1}}
    assert failure(ok({"answers": answers})) == "no answer to billing"


def test_unknown_label_fails() -> None:
    answers = {
        "billing": {"type": "noul", "noul": 0.1},
        "tone": {"type": "choice", "choice": "furious", "probabilities": {}, "confidence": 1},
    }
    assert failure(ok({"answers": answers})) == (
        "tone: 'furious' is not one of the labels ['angry', 'calm']"
    )


@pytest.mark.parametrize("noul", [1.7, -0.1])
def test_noul_outside_zero_to_one_is_not_a_noul_answer(noul: float) -> None:
    answers = {"billing": {"type": "noul", "noul": noul}, "tone": {}}
    assert failure(ok({"answers": answers})) == "billing: not a noul answer"


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity", "1e400"])
def test_reply_with_a_non_json_number_is_not_a_json_object(constant: str) -> None:
    text = '{"answers": {"billing": {"type": "noul", "noul": ' + constant + "}}}"
    assert failure(HttpReply(status=200, text=text)).endswith("the reply is not a JSON object")


@pytest.mark.parametrize("noul", [0, 1])
def test_noul_at_the_ends_of_zero_to_one_is_an_answer(noul: int) -> None:
    tone = {"type": "choice", "choice": "calm", "probabilities": {}, "confidence": 1}
    answers = {"billing": {"type": "noul", "noul": noul}, "tone": tone}
    outcome = DecideExecutor(FakeClient(ok({"answers": answers})), MODEL)(
        DECISION_STEP, {"message": "hi"}
    )
    assert outcome.updates["c"] == {
        "billing": {"value": bool(noul), "confidence": 1.0, "noul": noul},
        "tone": {"value": "calm", "confidence": 1, "probabilities": {}},
    }


def test_answers_that_do_not_fit_fail_with_invalid_output() -> None:
    answers = {"billing": {"type": "noul", "noul": 1.7}, "tone": {}}
    with pytest.raises(StepFailedError) as caught:
        run(ok({"answers": answers}))
    assert caught.value.code == "invalid_output"


@pytest.mark.parametrize(
    ("confidence", "probabilities"),
    [(1.8, {"angry": 0.9}), (0.8, {"angry": 1.5})],
)
def test_choice_outside_zero_to_one_is_not_a_choice_answer(
    confidence: float, probabilities: dict[str, float]
) -> None:
    tone = {
        "type": "choice",
        "choice": "angry",
        "probabilities": probabilities,
        "confidence": confidence,
    }
    answers = {"billing": {"type": "noul", "noul": 0.1}, "tone": tone}
    assert failure(ok({"answers": answers})) == "tone: not a choice answer"


def test_answer_to_a_question_the_step_does_not_ask_fails() -> None:
    tone = {"type": "choice", "choice": "calm", "probabilities": {}, "confidence": 1}
    answers = {
        "billing": {"type": "noul", "noul": 0.1},
        "tone": tone,
        "urgency": {"type": "noul", "noul": 0.7},
    }
    assert failure(ok({"answers": answers})) == "urgency is not a question of classify"


def test_wrong_answer_type_fails() -> None:
    answers = {"billing": {"type": "choice", "choice": "x"}, "tone": {}}
    assert failure(ok({"answers": answers})) == "billing: not a noul answer"
