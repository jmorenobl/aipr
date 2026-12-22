from aipr.execution.aggregate import fold, resolve
from aipr.execution.executors import execute_aggregate
from aipr.model import Aggregation, Field, Step

TONE = {"value": "calm", "probabilities": {"calm": 0.71, "angry": 0.25}}


def test_choice_probability_above_the_bar_holds() -> None:
    aggregation = Aggregation("sure", "all", "tone", "==", "calm", 0.7)
    [resolution] = resolve(aggregation, {"tone": TONE})
    assert resolution["holds"] is True
    assert resolution["probability"] == 0.71


def test_probability_equal_to_the_bar_is_barred() -> None:
    aggregation = Aggregation("sure", "all", "tone", "==", "calm", 0.71)
    [resolution] = resolve(aggregation, {"tone": TONE})
    assert resolution["barred"] is True
    assert resolution["holds"] is False


def test_not_equal_reads_one_minus_the_probability() -> None:
    aggregation = Aggregation("ok", "all", "tone", "!=", "angry", 0.7)
    [resolution] = resolve(aggregation, {"tone": TONE})
    assert resolution["probability"] == 0.75
    assert resolution["holds"] is True


def test_whole_aggregate_key_resolves_one_answer_per_aggregation() -> None:
    aggregation = Aggregation("every", "all", "summary", "", "", None)
    resolutions = resolve(aggregation, {"summary": {"ok": True, "clean": False}})
    assert [r["source"] for r in resolutions] == ["summary.ok", "summary.clean"]
    assert fold("all", resolutions) is False


def test_whole_decision_resolves_one_answer_per_question() -> None:
    aggregation = Aggregation("any_fails", "any", "check", "==", "false", None)
    decision = {
        "pii": {"value": True, "noul": 0.9},
        "claims": {"value": False, "noul": 0.4},
    }
    resolutions = resolve(aggregation, {"check": decision})
    assert [r["source"] for r in resolutions] == ["check.pii", "check.claims"]
    assert fold("any", resolutions) is True


def test_boolean_answer_uses_noul_and_its_complement_for_false() -> None:
    aggregation = Aggregation("bad", "any", "passed", "==", "false", 0.8)
    [resolution] = resolve(aggregation, {"passed": {"value": False, "noul": 0.1}})
    assert resolution["probability"] == 0.9
    assert resolution["holds"] is True


def test_plain_answer_has_no_probability_and_a_barred_none_counts_against() -> None:
    aggregation = Aggregation("quiet", "none", "tone", "==", "angry", 0.2)
    [resolution] = resolve(aggregation, {"tone": "calm"})
    assert resolution["probability"] is None
    assert resolution["holds"] is True
    assert fold("none", [resolution]) is False


def test_list_source_names_each_element_by_position() -> None:
    aggregation = Aggregation("all_hold", "all", "verdicts")
    resolutions = resolve(aggregation, {"verdicts": [True, False]})
    assert [item["source"] for item in resolutions] == ["verdicts[0]", "verdicts[1]"]


def test_list_of_decisions_resolves_each_question_of_each_element() -> None:
    aggregation = Aggregation("any_false", "any", "verdicts", "==", "false", None)
    verdicts = [
        {"follows": {"value": True, "noul": 0.9}, "clear": {"value": True, "noul": 0.8}},
        {"follows": {"value": True, "noul": 0.95}, "clear": {"value": False, "noul": 0.3}},
    ]
    resolutions = resolve(aggregation, {"verdicts": verdicts})
    assert [r["source"] for r in resolutions] == [
        "verdicts[0].follows",
        "verdicts[0].clear",
        "verdicts[1].follows",
        "verdicts[1].clear",
    ]
    assert fold("any", resolutions) is True


def test_field_through_a_list_resolves_each_elements_answer() -> None:
    aggregation = Aggregation("any_poor", "any", "verdicts.fit", "==", "poor", None)
    verdicts = [{"fit": "good"}, {"fit": {"value": "poor"}}, "odd"]
    resolutions = resolve(aggregation, {"verdicts": verdicts})
    assert [r["source"] for r in resolutions] == [
        "verdicts[0].fit",
        "verdicts[1].fit",
        "verdicts[2].fit",
    ]
    assert [r["holds"] for r in resolutions] == [False, True, False]


def test_field_through_a_list_of_lists_names_each_element_by_both_positions() -> None:
    aggregation = Aggregation("any_poor", "any", "rounds.fit", "==", "poor", None)
    rounds = [
        [{"fit": {"value": "good"}}, {"fit": {"value": "good"}}],
        [{"fit": {"value": "poor"}}],
    ]
    resolutions = resolve(aggregation, {"rounds": rounds})
    assert [r["source"] for r in resolutions] == [
        "rounds[0][0].fit",
        "rounds[0][1].fit",
        "rounds[1][0].fit",
    ]
    assert fold("any", resolutions) is True


def test_whole_list_of_lists_of_plain_answers_names_each_element_by_both_positions() -> None:
    aggregation = Aggregation("all_hold", "all", "rounds")
    resolutions = resolve(aggregation, {"rounds": [[True, False], [True]]})
    assert [r["source"] for r in resolutions] == ["rounds[0][0]", "rounds[0][1]", "rounds[1][0]"]


def test_list_three_lists_deep_resolves_each_innermost_question() -> None:
    aggregation = Aggregation("any_false", "any", "games", "==", "false", None)
    decision = {"clear": {"value": False}}
    resolutions = resolve(aggregation, {"games": [[[decision]]]})
    assert [r["source"] for r in resolutions] == ["games[0][0][0].clear"]


def test_aggregation_source_reads_the_named_aggregation() -> None:
    aggregation = Aggregation("again", "all", "summary.ok")
    [resolution] = resolve(aggregation, {"summary": {"ok": True}})
    assert resolution["source"] == "summary.ok"
    assert resolution["holds"] is True


def test_missing_source_is_empty() -> None:
    assert resolve(Aggregation("x", "all", "nope"), {}) == []


def test_fold_of_nothing() -> None:
    assert (fold("all", []), fold("any", []), fold("none", [])) == (True, False, True)


def test_aggregate_step_writes_an_answer_object_per_aggregation() -> None:
    step = Step(
        "summarize",
        "aggregate",
        produces=(Field("summary", "aggregate"),),
        aggregations=(Aggregation("passed", "all", "passed"),),
        next_step="end",
    )
    outcome = execute_aggregate(step, {"passed": True})
    assert outcome.updates == {"summary": {"passed": {"value": True}}}
    assert outcome.next_step == "end"
    assert outcome.extra["resolutions"] == {
        "passed": [
            {
                "source": "passed",
                "value": True,
                "holds": True,
                "probability": None,
                "barred": False,
            }
        ]
    }
