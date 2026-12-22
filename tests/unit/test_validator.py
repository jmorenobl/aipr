from dataclasses import replace

import pytest

from aipr.errors import Diagnostic, ProcedureError, diagnostic_text
from aipr.language.parser import parse_procedure
from aipr.model import Aggregation, Config, Field, Loop, Procedure, Question, Step, StepConfig
from aipr.validation.aggregations import (
    validate_aggregation_bars,
    validate_aggregation_plain_sources,
    validate_aggregation_source_paths,
    validate_aggregation_sources_read,
    validate_aggregations_present,
    validate_unique_aggregations,
)
from aipr.validation.config import validate_config, validate_safe_checks
from aipr.validation.flow import (
    validate_loop_entry,
    validate_loop_flow,
    validate_no_cycle_without_loop,
    validate_reachable,
    validate_unique_names,
)
from aipr.validation.labels import (
    validate_choice_comparisons,
    validate_comparison_labels,
    validate_question_labels,
)
from aipr.validation.producers import validate_duplicate_producers
from aipr.validation.reads import validate_reads, validate_reads_available, validate_reserved_keys
from aipr.validation.until import validate_loop_until
from aipr.validation.warnings import procedure_warnings


def test_two_reads_ending_in_the_same_word_are_ambiguous() -> None:
    procedure = parse_procedure(
        'Procedure p "P."\n\n'
        'Start "Input." {\n  a: string "A."\n  b: string "B."\n  Next_Step s\n}\n\n'
        'Execute s "S." {\n  Read a.value, b.value\n  Run_Script scripts/s.py\n'
        '  Produce o: string "O."\n  Next_Step end\n}\n\n'
        'End "E." {\n  Read o\n}\n'
    )
    with pytest.raises(ProcedureError, match=r"ambiguous_read: a\.value and b\.value both reach s"):
        validate_reads(procedure)


def test_criterion_for_missing_label_is_unknown_label() -> None:
    question = Question(
        "tone",
        "choice",
        ("angry", "calm"),
        "How?",
        criteria=(("angry", "A"), ("furious", "B")),
        criteria_lines=(10, 11),
    )
    procedure = Procedure("p", (Step("d", "decide", questions=(question,)),))
    with pytest.raises(ProcedureError, match=r"procedure\.aip:11: error unknown_label: furious"):
        validate_question_labels(procedure)


_NESTED = """Procedure p
  "d"

Start "s" {
  tickets: list
  Next_Step outer
}

For outer Over tickets As ticket, At_Most 5, Collect reply Into replies {
  Task_Agent draft "d" {
    Read ticket
    Produce reply: string
    Next_Step inner
  }

  Loop inner 2 Times {
    Task_Agent fix "f" {
      Read reply
      Produce note: string
      Continue
    }

    Continue
  }

  Next_Step end
}

End "e" {
  Read replies
}
"""


def test_next_step_to_a_nested_loop_in_the_same_body_is_accepted() -> None:
    validate_loop_flow(parse_procedure(_NESTED))


def _reading_inner_iterations(outer: str) -> str:
    return f"""Procedure p "P."

Start "S." {{
  tickets: list "T."
  Next_Step outer
}}

{outer} {{
  Loop inner 2 Times {{
    Task_Agent draft "D." {{
      Produce reply: string "R."
      Continue
    }}

    Continue
  }}

  Next_Step report
}}

Task_Agent report "R." {{
  Read inner.iterations
  Produce out: string "O."
  Next_Step end
}}

End "E." {{
  Read out
}}
"""


def test_iterations_of_a_loop_inside_a_for_are_unavailable_after_it() -> None:
    source = _reading_inner_iterations("For outer Over tickets As ticket, At_Most 3")
    with pytest.raises(ProcedureError, match=r"error unavailable_key: inner\.iterations"):
        validate_reads_available(parse_procedure(source))


def test_iterations_of_a_loop_inside_a_loop_are_available_after_it() -> None:
    source = _reading_inner_iterations("Loop outer 2 Times")
    validate_reads_available(parse_procedure(source))


def test_inner_loop_exit_outside_the_outer_body_is_flow_leaves_body() -> None:
    source = """Procedure p "P."

Start "S." {
  d: string "D."
  Next_Step outer
}

Loop outer 2 Times {
  Loop inner 2 Times {
    Task_Agent fix "f" {
      Read d
      Produce d: string "D."
      Continue
    }

    Next_Step publish
  }

  Next_Step publish
}

Task_Agent publish "p" {
  Read d
  Produce url: string "U."
  Next_Step end
}

End "e" {
  Read url
}
"""
    with pytest.raises(ProcedureError, match=r"procedure.aip:16: error flow_leaves_body"):
        validate_loop_flow(parse_procedure(source))


def test_decide_without_read_gets_a_warning() -> None:
    procedure = Procedure("p", (Step("d", "decide", line=8), Step("e", "decide", reads=("x",))))
    assert procedure_warnings(procedure) == (
        Diagnostic(
            severity="warning",
            code="decide_reads_nothing",
            message="Decide d has no Read, so the model judges nothing but its questions",
            file="procedure.aip",
            line=8,
        ),
    )


def test_unused_names_and_warnings_come_in_the_order_of_their_lines() -> None:
    procedure = Procedure(
        "p", (Step("d", "decide", line=8),), unused_strings=(("early", 1), ("late", 12))
    )

    found = procedure_warnings(procedure)

    assert [each.line for each in found] == [1, 8, 12]
    assert diagnostic_text(found[0]) == (
        "procedure.aip:1: info unused_name: early is a named string, but nothing uses it"
    )


def test_decide_without_questions_is_missing_clause() -> None:
    procedure = Procedure("p", (Step("d", "decide", line=8),))
    with pytest.raises(ProcedureError, match="8: error missing_clause: Decide d asks no question"):
        validate_aggregations_present(procedure)


@pytest.mark.parametrize("key", ["index", "iterations"])
def test_reserved_key_produced_by_a_step_is_rejected(key: str) -> None:
    step = Step("a", "agent", produces=(Field(key, "integer", line=7),))
    with pytest.raises(ProcedureError, match=f"procedure.aip:7: error reserved_key: {key}"):
        validate_reserved_keys(Procedure("p", (step,)))


def test_reserved_key_as_start_input_is_rejected() -> None:
    step = Step("s", "start", produces=(Field("index", "integer", line=4),))
    with pytest.raises(ProcedureError, match=r"procedure\.aip:4: error reserved_key: index"):
        validate_reserved_keys(Procedure("p", (step,)))


@pytest.mark.parametrize("path", ["../c.py", "/etc/c.py", "a/../../c.py", "C:\\c.py"])
def test_unsafe_check_path_is_rejected(path: str) -> None:
    config = Config((("a", StepConfig(checks=(path,))),))
    with pytest.raises(ProcedureError, match="unsafe_path"):
        validate_safe_checks(config)


def _choice_aggregated(operator: str) -> Procedure:
    producer = Step("measure", "script", produces=(Field("tone", "choice", labels=("calm",)),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(
            Aggregation("calm", "all", "tone", operator, "calm" if operator else "", line=19),
        ),
    )
    return Procedure("p", (producer, aggregate))


def test_choice_aggregated_without_comparison_is_comparison_required() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:19: error comparison_required: tone"):
        validate_choice_comparisons(_choice_aggregated(""))


def test_collected_decision_list_choice_question_is_comparison_required() -> None:
    ask = Question("fit", "choice", labels=("good", "poor"), line=5)
    decide = Step("check", "decide", produces=(Field("verdict", ""),), questions=(ask,))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_poor", "any", "verdicts.fit", "", "", line=26),),
    )
    loop = Loop(
        "review",
        "",
        5,
        False,
        ("check",),
        "end",
        20,
        8,
        form="for",
        collect="verdict",
        into="verdicts",
    )
    procedure = Procedure("p", (decide, aggregate), (loop,))
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:26: error comparison_required: verdicts\.fit"
    ):
        validate_choice_comparisons(procedure)


def test_choice_question_through_a_list_of_lists_of_decisions_is_comparison_required() -> None:
    ask = Question("fit", "choice", labels=("good", "poor"), line=5)
    decide = Step("check", "decide", produces=(Field("verdict", ""),), questions=(ask,))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_poor", "any", "rounds.fit", "", "", line=31),),
    )
    inner = Loop(
        "review",
        "",
        5,
        False,
        ("check",),
        "end",
        20,
        8,
        form="for",
        collect="verdict",
        into="verdicts",
    )
    outer = replace(inner, name="every", collect="verdicts", into="rounds", line=9)
    procedure = Procedure("p", (decide, aggregate), (inner, outer))
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:31: error comparison_required: rounds\.fit"
    ):
        validate_choice_comparisons(procedure)


_ITEM_OF_COLLECTED_DECISIONS = """Procedure policies "P."

Start "Input." {
  work: string "W."
  policies: list "P."
  Next_Step review
}

For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
  Decide check "C." {
    Read work
    Answer_Questions {
      fit: choice [good, poor] "How well? {policy}"
    }
    Produce verdict
    Continue
  }

  Next_Step again
}

For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
  Aggregate summarize "S." {
    Read one
    Aggregations {
      poor: Any one.fit%s
    }
    Produce summary
    Continue
  }

  Next_Step end
}

End "E." {
  Read summaries
}
"""


def test_choice_question_of_the_item_of_collected_decisions_is_comparison_required() -> None:
    procedure = parse_procedure(_ITEM_OF_COLLECTED_DECISIONS % "")
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:26: error comparison_required: one\.fit is a choice"
    ):
        validate_choice_comparisons(procedure)


def test_whole_item_of_collected_decisions_names_its_choice_question_as_the_item() -> None:
    source = _ITEM_OF_COLLECTED_DECISIONS.replace("Any one.fit%s", "Any one")
    with pytest.raises(ProcedureError, match=r"comparison_required: one\.fit is a choice"):
        validate_choice_comparisons(parse_procedure(source))


def test_compared_choice_question_of_the_item_of_collected_decisions_is_accepted() -> None:
    validate_choice_comparisons(parse_procedure(_ITEM_OF_COLLECTED_DECISIONS % " == poor"))


def test_list_collected_from_a_choice_is_comparison_required() -> None:
    producer = Step("rate", "agent", produces=(Field("rating", "choice", labels=("a", "b")),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_weak", "any", "ratings", "", "", line=21),),
    )
    loop = Loop(
        "each", "", 3, False, ("rate",), "end", 8, 8, form="for", collect="rating", into="ratings"
    )
    procedure = Procedure("p", (producer, aggregate), (loop,))
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:21: error comparison_required: ratings"
    ):
        validate_choice_comparisons(procedure)


def test_whole_decision_with_choice_question_is_comparison_required() -> None:
    ask = Question("tone", "choice", labels=("angry", "calm"), line=5)
    decide = Step("classify", "decide", produces=(Field("verdict", ""),), questions=(ask,))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("all_yes", "all", "verdict", "", "", line=22),),
    )
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:22: error comparison_required: verdict\.tone"
    ):
        validate_choice_comparisons(Procedure("p", (decide, aggregate)))


def _compared(field: Field, value: str) -> Procedure:
    producer = Step("measure", "script", produces=(field,))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "any", field.name, "==", value, line=19),),
    )
    return Procedure("p", (producer, aggregate))


def test_choice_compared_with_missing_label_is_unknown_label() -> None:
    procedure = _compared(Field("tone", "choice", labels=("calm",)), "happy")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:19: error unknown_label: happy"):
        validate_comparison_labels(procedure)


def test_choice_compared_with_its_label_is_accepted() -> None:
    validate_comparison_labels(_compared(Field("tone", "choice", labels=("calm",)), "calm"))


def test_until_compared_with_missing_label_is_unknown_label() -> None:
    procedure = _compared(Field("tone", "choice", labels=("calm",)), "calm")
    loop = Loop("l", "tone", 3, False, ("measure",), "end", 9, 7, until_operator="==")
    loop = replace(loop, until_value="happy")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:7: error unknown_label: happy"):
        validate_comparison_labels(replace(procedure, loops=(loop,)))


def test_until_on_decision_choice_without_comparison_is_comparison_required() -> None:
    question = Question("tone", "choice", ("angry", "calm"), "How?")
    decide = Step("classify", "decide", questions=(question,), produces=(Field("c", "object"),))
    loop = Loop("l", "c.tone", 3, False, ("classify",), "end", 9, 7)
    procedure = Procedure("p", (decide,), loops=(loop,))
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:7: error comparison_required: c\.tone"
    ):
        validate_loop_until(procedure)


def test_until_without_comparison_is_not_checked_for_labels() -> None:
    procedure = _compared(Field("tone", "choice", labels=("calm",)), "calm")
    loop = Loop("l", "tone", 3, False, ("measure",), "end", 9, 7)
    validate_comparison_labels(replace(procedure, loops=(loop,)))


def test_true_or_false_compared_with_other_value_is_unknown_label() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:19: error unknown_label: ok"):
        validate_comparison_labels(_compared(Field("ok", "true_or_false"), "yes"))


def test_aggregation_compared_with_other_value_is_unknown_label() -> None:
    first = Step(
        "first",
        "aggregate",
        aggregations=(Aggregation("ok", "all", "x", line=3),),
        produces=(Field("summary", ""),),
    )
    second = Step(
        "second",
        "aggregate",
        aggregations=(Aggregation("m", "all", "summary.ok", "==", "maybe", line=7),),
    )
    with pytest.raises(ProcedureError, match=r"procedure\.aip:7: error unknown_label: summary.ok"):
        validate_comparison_labels(Procedure("p", (first, second)))


def _decisions_collected_into_verdicts(value: str) -> Procedure:
    ask = Question("fit", "choice", labels=("good", "poor"), line=5)
    decide = Step("check", "decide", produces=(Field("verdict", ""),), questions=(ask,))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_poor", "any", "verdicts.fit", "==", value, line=27),),
    )
    loop = Loop("review", "", 5, False, ("check",), "summarize", 9, 7, form="for", items="policies")
    loop = replace(loop, item="policy", collect="verdict", into="verdicts")
    return Procedure("p", (decide, aggregate), loops=(loop,))


def test_question_through_list_of_decisions_compared_with_missing_label_is_unknown_label() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:27: error unknown_label: "
        r"maybe is not a label of verdicts\.fit \(good, poor\)",
    ):
        validate_comparison_labels(_decisions_collected_into_verdicts("maybe"))


def test_question_through_list_of_decisions_compared_with_its_label_is_accepted() -> None:
    validate_comparison_labels(_decisions_collected_into_verdicts("poor"))


def test_true_or_false_compared_with_true_is_accepted() -> None:
    validate_comparison_labels(_compared(Field("ok", "true_or_false"), "true"))


def test_choice_aggregated_with_comparison_is_accepted() -> None:
    validate_choice_comparisons(_choice_aggregated("=="))


def test_aggregation_over_a_missing_question_through_a_for_list_is_unknown_field() -> None:
    decide = Step(
        "check",
        "decide",
        questions=(Question("follows", "true_or_false", (), "Ok?"),),
        produces=(Field("verdict", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "all", "verdicts.met", line=26),),
    )
    loop = Loop("r", "", 5, False, ("check",), "summarize", 20, 8, form="for")
    loop = replace(loop, collect="verdict", into="verdicts")
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:26: error unknown_field: verdicts has no question met",
    ):
        validate_aggregation_source_paths(Procedure("p", (decide, aggregate), (loop,)))


def test_read_of_a_field_through_a_list_collected_by_a_for_is_unknown_field() -> None:
    source = (
        'Procedure p "P."\n\n'
        'Start "Input." {\n  items: list "Items."\n  Next_Step each\n}\n\n'
        "For each Over items As item, At_Most 3, Collect reply Into replies {\n"
        '  Task_Agent ask "Ask {item}" {\n'
        '    Read item\n    Produce reply: string "Reply."\n    Continue\n  }\n\n'
        "  Next_Step report\n}\n\n"
        'Task_Agent report "Report." {\n  Read replies.length\n'
        '  Produce text: string "T."\n  Next_Step end\n}\n\n'
        'End "Done." {\n  Read text\n}\n'
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:19: error unknown_field: replies is a list and has no field length",
    ):
        validate_reads(parse_procedure(source))


@pytest.mark.parametrize("field", ["value", "confidence"])
def test_read_of_an_answer_field_through_a_list_collected_by_a_for_is_unknown_field(
    field: str,
) -> None:
    source = (
        'Procedure p "P."\n\n'
        'Start "Input." {\n  items: list "Items."\n  Next_Step each\n}\n\n'
        "For each Over items As item, At_Most 3, Collect rating Into ratings {\n"
        '  Task_Agent ask "Ask {item}" {\n'
        '    Read item\n    Produce rating: choice [strong, weak] "Rating."\n    Continue\n  }\n\n'
        "  Next_Step report\n}\n\n"
        f'Task_Agent report "Report." {{\n  Read ratings.{field}\n'
        '  Produce text: string "T."\n  Next_Step end\n}\n\n'
        'End "Done." {\n  Read text\n}\n'
    )
    expected = (
        rf"procedure\.aip:19: error unknown_field: ratings is a list and has no field {field}"
    )
    with pytest.raises(ProcedureError, match=expected):
        validate_reads(parse_procedure(source))


def _aggregation_over_an_item_of_collected_decisions(source: str) -> Procedure:
    decide = Step(
        "check",
        "decide",
        questions=(Question("follows", "true_or_false", (), "Ok?"),),
        produces=(Field("verdict", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "all", source, line=28),),
        loop="again",
    )
    first = Loop(
        "review",
        "",
        5,
        False,
        ("check",),
        "again",
        20,
        8,
        form="for",
        items="policies",
        item="policy",
        collect="verdict",
        into="verdicts",
    )
    second = Loop(
        "again",
        "",
        5,
        False,
        ("summarize",),
        "end",
        30,
        9,
        form="over",
        items="verdicts",
        item="one",
    )
    return Procedure("p", (decide, aggregate), (first, second))


def test_aggregation_over_a_missing_question_of_an_item_names_the_item() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:28: error unknown_field: one has no question nope$",
    ):
        validate_aggregation_source_paths(
            _aggregation_over_an_item_of_collected_decisions("one.nope")
        )


def test_aggregation_over_a_question_of_an_item_is_accepted() -> None:
    validate_aggregation_source_paths(
        _aggregation_over_an_item_of_collected_decisions("one.follows")
    )


def test_aggregation_over_the_value_of_a_question_of_an_item_is_plain() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:28: error condition_on_plain_value: "
        r"one\.follows\.value is not an answer and cannot be aggregated$",
    ):
        validate_aggregation_plain_sources(
            _aggregation_over_an_item_of_collected_decisions("one.follows.value")
        )


def test_aggregation_over_a_question_of_an_item_is_not_plain() -> None:
    validate_aggregation_plain_sources(
        _aggregation_over_an_item_of_collected_decisions("one.follows")
    )


def _aggregate_over_collected_decisions(source: str) -> Procedure:
    decide = Step(
        "check",
        "decide",
        questions=(Question("follows", "true_or_false", (), "Ok?"),),
        produces=(Field("verdict", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "all", source, line=26),),
    )
    loop = Loop("r", "", 5, False, ("check",), "summarize", 20, 8, form="for")
    return Procedure("p", (decide, aggregate), (replace(loop, collect="verdict", into="verdicts"),))


def test_aggregation_over_the_value_of_a_question_through_a_for_list_is_plain() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:26: error condition_on_plain_value: "
        r"verdicts\.follows\.value is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(
            _aggregate_over_collected_decisions("verdicts.follows.value")
        )


def test_aggregation_over_a_question_through_a_for_list_is_not_plain() -> None:
    validate_aggregation_plain_sources(_aggregate_over_collected_decisions("verdicts.follows"))


def test_aggregation_over_a_plain_value_is_condition_on_plain_value() -> None:
    procedure = _compared(Field("note", "string"), "true")
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:19: error condition_on_plain_value: note"
    ):
        validate_aggregation_plain_sources(procedure)


@pytest.mark.parametrize("source", ["index", "iterations", "polish", "polish.iterations"])
def test_aggregation_over_a_loop_key_is_condition_on_plain_value(source: str) -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("all_ran", "all", source, line=21),),
    )
    loop = Loop("polish", "", 2, False, ("improve",), "summarize", 17, 10, form="times")
    with pytest.raises(
        ProcedureError,
        match=rf"procedure\.aip:21: error condition_on_plain_value: {source} is not an answer",
    ):
        validate_aggregation_plain_sources(Procedure("p", (aggregate,), (loop,)))


def test_aggregation_over_a_list_collected_from_a_plain_key_is_condition_on_plain_value() -> None:
    annotate = Step("annotate", "agent", produces=(Field("note", "string"),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_note", "any", "notes", line=21),),
    )
    loop = replace(
        Loop("each", "", 3, False, ("annotate",), "summarize", 8, 8, form="for"),
        collect="note",
        into="notes",
    )
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:21: error condition_on_plain_value: notes"
    ):
        validate_aggregation_plain_sources(Procedure("p", (annotate, aggregate), (loop,)))


def test_aggregation_over_the_item_of_a_list_nothing_collected_is_condition_on_plain_value() -> (
    None
):
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("holds", "all", "claim", line=18),),
        loop="each",
    )
    loop = replace(
        Loop("each", "", 3, False, ("summarize",), "end", 8, 8, form="for"),
        items="claims",
        item="claim",
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:18: error condition_on_plain_value: "
        r"claim is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(Procedure("p", (aggregate,), (loop,)))


def _aggregate_over_collected_ratings(source: str) -> Procedure:
    rate = Step("rate", "agent", produces=(Field("rating", "choice", labels=("strong", "weak")),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_weak", "any", source, "==", "weak", line=21),),
    )
    loop = replace(
        Loop("each", "", 3, False, ("rate",), "summarize", 8, 8, form="for"),
        collect="rating",
        into="ratings",
    )
    return Procedure("p", (rate, aggregate), (loop,))


def test_aggregation_over_the_value_through_a_list_of_collected_answers_is_plain() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:21: error condition_on_plain_value: "
        r"ratings\.value is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(_aggregate_over_collected_ratings("ratings.value"))


def test_aggregation_over_a_list_of_collected_answers_is_not_plain() -> None:
    validate_aggregation_plain_sources(_aggregate_over_collected_ratings("ratings"))


def _aggregate_then_recheck(source: str) -> Procedure:
    first = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("ok", "all", "approved", line=3),),
        produces=(Field("summary", ""),),
    )
    second = Step(
        "recheck",
        "aggregate",
        aggregations=(Aggregation("every", "all", source, line=22),),
    )
    return Procedure("p", (first, second))


def test_aggregation_over_the_value_of_an_aggregation_is_condition_on_plain_value() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error condition_on_plain_value: "
        r"summary\.ok\.value is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(_aggregate_then_recheck("summary.ok.value"))


@pytest.mark.parametrize(
    "source", ["summary.ok", "summary", "summary.missing.value", "summary.ok.checked"]
)
def test_aggregation_over_an_aggregation_answer_is_not_plain(source: str) -> None:
    validate_aggregation_plain_sources(_aggregate_then_recheck(source))


@pytest.mark.parametrize("field", ["value", "confidence"])
def test_aggregation_over_a_field_of_an_input_answer_is_condition_on_plain_value(
    field: str,
) -> None:
    start = Step("begin", "start", produces=(Field("approved", "true_or_false"),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("ok", "all", f"approved.{field}", line=12),),
    )
    with pytest.raises(
        ProcedureError,
        match=rf"procedure\.aip:12: error condition_on_plain_value: "
        rf"approved\.{field} is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(Procedure("p", (start, aggregate)))


def test_aggregation_over_a_field_through_an_input_list_is_condition_on_plain_value() -> None:
    start = Step("begin", "start", produces=(Field("policies", "list"),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("ready", "all", "policies.ready", line=26),),
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:26: error condition_on_plain_value: "
        r"policies\.ready is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(Procedure("p", (start, aggregate)))


def test_aggregation_over_the_value_of_a_decision_question_is_condition_on_plain_value() -> None:
    decide = Step(
        "classify",
        "decide",
        questions=(Question("billing", "true_or_false", (), "Charge?"),),
        produces=(Field("classification", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("b", "all", "classification.billing.value", line=23),),
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:23: error condition_on_plain_value: "
        r"classification\.billing\.value is not an answer",
    ):
        validate_aggregation_plain_sources(Procedure("p", (decide, aggregate)))


def test_aggregation_over_a_missing_question_is_unknown_field() -> None:
    question = Question("tone", "choice", ("angry", "calm"), "How?")
    decide = Step(
        "classify",
        "decide",
        questions=(question,),
        produces=(Field("classification", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "any", "classification.urgent", line=22),),
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error unknown_field: classification has no question urgent",
    ):
        validate_aggregation_source_paths(Procedure("p", (decide, aggregate)))


def test_unknown_field_names_the_question_not_the_path_below_it() -> None:
    question = Question("tone", "choice", ("angry", "calm"), "How?")
    decide = Step(
        "classify",
        "decide",
        questions=(question,),
        produces=(Field("classification", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "all", "classification.nope.value", line=23),),
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:23: error unknown_field: classification has no question nope$",
    ):
        validate_aggregation_source_paths(Procedure("p", (decide, aggregate)))


def _summary_then_recheck(source: str) -> Procedure:
    summarize = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("ok", "all", "approved"),),
        produces=(Field("summary", ""),),
    )
    recheck = Step(
        "recheck",
        "aggregate",
        aggregations=(Aggregation("every", "all", source, line=22),),
    )
    return Procedure("p", (summarize, recheck))


def test_aggregation_over_an_aggregation_the_key_lacks_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error unknown_field: summary has no aggregation nope",
    ):
        validate_aggregation_source_paths(_summary_then_recheck("summary.nope"))


def test_aggregation_over_a_field_an_aggregation_lacks_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error unknown_field: summary\.ok is a true_or_false answer; "
        r"its fields are value and confidence",
    ):
        validate_aggregation_source_paths(_summary_then_recheck("summary.ok.checked"))


def test_aggregation_over_a_field_an_aggregation_has_is_accepted() -> None:
    validate_aggregation_source_paths(_summary_then_recheck("summary.ok.value"))


def _aggregation_over_an_input(source: str) -> Procedure:
    start = Step("start", "start", produces=(Field("approved", "true_or_false"),))
    summarize = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("ok", "all", source, line=12),),
        produces=(Field("summary", ""),),
    )
    return Procedure("p", (start, summarize))


def test_aggregation_over_a_field_an_answer_lacks_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:12: error unknown_field: approved is a true_or_false answer; "
        r"its fields are value and confidence",
    ):
        validate_aggregation_source_paths(_aggregation_over_an_input("approved.checked"))


def test_aggregation_over_an_answer_key_is_accepted_by_the_field_check() -> None:
    validate_aggregation_source_paths(_aggregation_over_an_input("approved"))


def test_aggregation_over_a_value_field_is_left_to_the_plain_value_check() -> None:
    validate_aggregation_source_paths(_aggregation_over_an_input("approved.value"))


def _aggregation_over_collected_ratings(source: str) -> Procedure:
    rate = Step("rate", "agent", produces=(Field("rating", "choice", ("strong", "weak")),))
    summarize = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("any_weak", "any", source, line=21),),
        produces=(Field("summary", ""),),
    )
    loop = Loop(
        "each", "", 3, False, ("rate",), "end", 8, 8, form="for", collect="rating", into="ratings"
    )
    return Procedure("p", (rate, summarize), (loop,))


def test_aggregation_over_a_field_a_collected_answer_lacks_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:21: error unknown_field: ratings is a choice answer; "
        r"its fields are value and confidence",
    ):
        validate_aggregation_source_paths(_aggregation_over_collected_ratings("ratings.nope"))


def test_aggregation_over_a_collected_answer_list_is_accepted_by_the_field_check() -> None:
    validate_aggregation_source_paths(_aggregation_over_collected_ratings("ratings"))


def _aggregation_over_a_plain_input(kind: str, source: str) -> Procedure:
    start = Step("start", "start", produces=(Field("message", kind),))
    summarize = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("ok", "all", source, line=12),),
        produces=(Field("summary", ""),),
    )
    return Procedure("p", (start, summarize))


def test_aggregation_over_a_field_of_a_string_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:12: error unknown_field: message is a string and has no field value",
    ):
        validate_aggregation_source_paths(
            _aggregation_over_a_plain_input("string", "message.value")
        )


def test_aggregation_over_a_field_of_an_integer_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"unknown_field: message is an integer and has no field value",
    ):
        validate_aggregation_source_paths(
            _aggregation_over_a_plain_input("integer", "message.value")
        )


@pytest.mark.parametrize(
    ("kind", "words"), [("boolean", "a boolean"), ("float", "a float"), ("object", "an object")]
)
def test_aggregation_over_a_field_of_any_other_plain_key_is_unknown_field(
    kind: str, words: str
) -> None:
    with pytest.raises(
        ProcedureError, match=rf"unknown_field: message is {words} and has no field x$"
    ):
        validate_aggregation_source_paths(_aggregation_over_a_plain_input(kind, "message.x"))


def test_aggregation_over_a_whole_string_is_left_to_the_plain_value_check() -> None:
    validate_aggregation_source_paths(_aggregation_over_a_plain_input("string", "message"))


def test_aggregation_over_a_field_of_a_list_is_left_to_the_plain_value_check() -> None:
    validate_aggregation_source_paths(_aggregation_over_a_plain_input("list", "message.value"))


def test_aggregation_over_an_existing_aggregation_is_accepted() -> None:
    validate_aggregation_source_paths(_summary_then_recheck("summary.ok"))


def test_aggregation_over_a_whole_aggregate_key_is_accepted() -> None:
    validate_aggregation_source_paths(_summary_then_recheck("summary"))


def _aggregation_over_a_tone_question(source: str) -> Procedure:
    question = Question("tone", "choice", ("angry", "calm"), "How?")
    decide = Step(
        "classify",
        "decide",
        questions=(question,),
        produces=(Field("classification", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "any", source, "==", "angry", line=22),),
    )
    return Procedure("p", (decide, aggregate))


def test_aggregation_over_a_field_a_question_lacks_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error unknown_field: classification\.tone is a choice answer; "
        r"its fields are value and confidence",
    ):
        validate_aggregation_source_paths(
            _aggregation_over_a_tone_question("classification.tone.checked")
        )


def test_aggregation_over_a_field_a_question_has_is_accepted_by_the_question_check() -> None:
    validate_aggregation_source_paths(
        _aggregation_over_a_tone_question("classification.tone.confidence")
    )


def test_aggregation_over_an_existing_question_is_accepted() -> None:
    question = Question("tone", "choice", ("angry", "calm"), "How?")
    decide = Step(
        "classify",
        "decide",
        questions=(question,),
        produces=(Field("classification", "decision"),),
    )
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("a", "any", "classification.tone", "==", "angry"),),
    )
    validate_aggregation_source_paths(Procedure("p", (decide, aggregate)))


def test_reading_an_aggregation_the_key_lacks_is_unknown_field() -> None:
    aggregate = Step("sum", "aggregate", produces=(Field("summary", "string"),))
    route = Step("go", "route", reads=("summary.shipped",), reads_line=18)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:18: error unknown_field: summary has no aggregation shipped",
    ):
        validate_reads(Procedure("p", (aggregate, route)))


def test_reading_a_field_an_aggregation_lacks_is_unknown_field() -> None:
    aggregate = Step(
        "sum",
        "aggregate",
        produces=(Field("summary", ""),),
        aggregations=(Aggregation("shipped", "all", "approved", line=3),),
    )
    end = Step("finish", "end", reads=("summary.shipped.checked",), reads_line=24)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:24: error unknown_field: summary\.shipped is a true_or_false "
        r"answer; its fields are value and confidence",
    ):
        validate_reads(Procedure("p", (aggregate, end)))


def test_reading_a_field_a_decision_answer_lacks_is_unknown_field() -> None:
    decide = Step(
        "classify",
        "decide",
        questions=(Question("tone", "choice", ("angry", "calm"), "How?"),),
        produces=(Field("classification", "decision"),),
    )
    reader = Step("reply", "agent", reads=("classification.tone.probabilities",), reads_line=18)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:18: error unknown_field: classification\.tone is a choice answer; "
        r"its fields are value and confidence",
    ):
        validate_reads(Procedure("p", (decide, reader)))


def test_a_field_of_a_question_the_decision_lacks_names_the_question_alone() -> None:
    decide = Step("classify", "decide", produces=(Field("classification", "decision"),))
    reader = Step("reply", "agent", reads=("classification.mood.value",), reads_line=18)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:18: error unknown_field: classification has no question mood$",
    ):
        validate_reads(Procedure("p", (decide, reader)))


def test_reading_a_question_the_decision_lacks_is_unknown_field() -> None:
    decide = Step("classify", "decide", produces=(Field("classification", "decision"),))
    reader = Step("reply", "agent", reads=("classification.mood",), reads_line=18)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:18: error unknown_field: classification has no question mood",
    ):
        validate_reads(Procedure("p", (decide, reader)))


def test_reading_a_field_an_answer_lacks_is_unknown_field() -> None:
    asker = Step("ask", "agent", produces=(Field("urgent", "true_or_false"),))
    reader = Step("look", "script", reads=("urgent.noul",), reads_line=17)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:17: error unknown_field: urgent is a true_or_false answer; "
        r"its fields are value and confidence",
    ):
        validate_reads(Procedure("p", (asker, reader)))


def _interpolating(key: str) -> Procedure:
    ask = Question("ok", "true_or_false", instruction=f"Follows {{{key}}}?", line=11)
    decide = Step("check", "decide", questions=(ask,), produces=(Field("verdict", "decision"),))
    return Procedure("p", (decide,))


def test_question_interpolating_a_key_nothing_produces_is_unknown_key() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:11: error unknown_key: policy"):
        validate_reads(_interpolating("policy"))


def test_question_interpolating_a_key_not_on_every_path_is_unavailable_key() -> None:
    decide = _interpolating("verdict").steps[0]
    with pytest.raises(ProcedureError, match=r"procedure\.aip:11: error unavailable_key: verdict"):
        validate_reads_available(Procedure("p", (decide,)))


def test_aggregation_over_an_answer_is_not_plain() -> None:
    validate_aggregation_plain_sources(_compared(Field("ok", "true_or_false"), "true"))


def _barred(producer_kind: str, bar: float | None) -> Procedure:
    producer = Step("judge", producer_kind, produces=(Field("passed", "true_or_false"),))
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("all_pass", "all", "passed", bar=bar, line=17),),
    )
    return Procedure("p", (producer, aggregate))


def test_bar_on_an_agent_answer_is_confidence_on_agent_answer() -> None:
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:17: error confidence_on_agent_answer"
    ):
        validate_aggregation_bars(_barred("agent", 0.7))


def test_bar_on_an_input_is_confidence_on_input() -> None:
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:17: error confidence_on_input: passed"
    ):
        validate_aggregation_bars(_barred("start", 0.5))


def test_bar_on_an_aggregation_is_confidence_on_aggregate() -> None:
    first = Step(
        "summarize",
        "aggregate",
        produces=(Field("summary", "aggregate"),),
        aggregations=(Aggregation("approved", "all", "approved", line=9),),
    )
    second = Step(
        "recheck",
        "aggregate",
        aggregations=(Aggregation("sure", "all", "summary.approved", bar=0.5, line=20),),
    )
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:20: error confidence_on_aggregate: summary\.approved"
    ):
        validate_aggregation_bars(Procedure("p", (first, second)))


def test_two_aggregations_with_one_name_are_duplicate_aggregation() -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(
            Aggregation("signed", "all", "approved", line=11),
            Aggregation("signed", "any", "approved", line=12),
        ),
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:12: error duplicate_aggregation: the aggregation signed",
    ):
        validate_unique_aggregations(Procedure("p", (aggregate,)))


def test_aggregate_without_aggregations_is_missing_clause() -> None:
    aggregate = Step("summarize", "aggregate", line=8)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:8: error missing_clause: Aggregate summarize has no aggregations",
    ):
        validate_aggregations_present(Procedure("p", (aggregate,)))


def test_aggregate_without_produce_is_missing_clause() -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        line=8,
        aggregations=(Aggregation("signed", "all", "approved", line=11),),
    )
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:8: error missing_clause: Aggregate summarize names no key",
    ):
        validate_aggregations_present(Procedure("p", (aggregate,)))


def test_source_missing_from_read_is_source_not_read() -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        reads=("note",),
        aggregations=(Aggregation("signed", "all", "approved", line=12),),
    )
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:12: error source_not_read: the source approved"
    ):
        validate_aggregation_sources_read(Procedure("p", (aggregate,)))


def test_dotted_source_whose_key_is_read_is_accepted() -> None:
    aggregate = Step(
        "recheck",
        "aggregate",
        reads=("summary",),
        aggregations=(Aggregation("again", "all", "summary.approved", line=12),),
    )
    validate_aggregation_sources_read(Procedure("p", (aggregate,)))


def test_source_written_exactly_as_the_read_is_accepted() -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        reads=("classification.billing",),
        aggregations=(Aggregation("billing", "all", "classification.billing", line=12),),
    )
    validate_aggregation_sources_read(Procedure("p", (aggregate,)))


def test_read_of_one_answer_does_not_cover_the_whole_key() -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        reads=("classification.billing",),
        aggregations=(Aggregation("every", "all", "classification", line=12),),
    )
    with pytest.raises(ProcedureError, match=r"source_not_read: the source classification is"):
        validate_aggregation_sources_read(Procedure("p", (aggregate,)))


def test_read_of_one_answer_does_not_cover_another_answer() -> None:
    aggregate = Step(
        "summarize",
        "aggregate",
        reads=("classification.billing",),
        aggregations=(Aggregation("tone", "all", "classification.tone", line=12),),
    )
    with pytest.raises(ProcedureError, match=r"source_not_read: the source classification.tone"):
        validate_aggregation_sources_read(Procedure("p", (aggregate,)))


def test_agent_answer_without_a_bar_is_accepted() -> None:
    validate_aggregation_bars(_barred("agent", None))


def test_bar_on_a_list_collected_from_an_agent_answer_is_confidence_on_agent_answer() -> None:
    base = _barred("agent", 0.7)
    aggregate = Step(
        "summarize",
        "aggregate",
        aggregations=(Aggregation("all_pass", "all", "verdicts", bar=0.7, line=21),),
    )
    loop = Loop("each", "", 3, False, ("check",), "end", 5, 4, form="for")
    procedure = Procedure("p", (*base.steps[:1], aggregate), (loop,))
    collected = Procedure("p", procedure.steps, (replace(loop, collect="passed", into="verdicts"),))
    with pytest.raises(
        ProcedureError, match=r"procedure\.aip:21: error confidence_on_agent_answer: verdicts"
    ):
        validate_aggregation_bars(collected)


def test_bar_on_a_script_answer_is_not_flagged_as_agent_answer() -> None:
    validate_aggregation_bars(_barred("script", 0.7))


def _looped(target: str) -> Procedure:
    body = Step("check", "agent", next_step=target, next_line=12, loop="l")
    return Procedure(
        "p",
        (body, Step("fix", "agent", loop="l")),
        (Loop("l", "ok", 3, False, ("check", "fix"), "end", 20, 8),),
    )


def test_loop_until_a_key_nothing_produces_is_rejected_at_the_loop_line() -> None:
    with pytest.raises(ProcedureError, match=r"procedure.aip:8: error unknown_key: ok"):
        validate_loop_until(_looped("fix"))


def test_loop_until_a_produced_key_is_accepted() -> None:
    procedure = _looped("fix")
    producer = Step("check", "agent", produces=(Field("ok", "true_or_false"),), loop="l")
    validate_loop_until(Procedure("p", (producer, procedure.step("fix")), procedure.loops))


def test_loop_until_a_plain_value_is_rejected_at_the_loop_line() -> None:
    procedure = _looped("fix")
    producer = Step("check", "agent", produces=(Field("ok", "string"),), loop="l")
    with pytest.raises(ProcedureError, match=r"procedure.aip:8: error condition_on_plain_value"):
        validate_loop_until(Procedure("p", (producer,), procedure.loops))


_POLISH = """Procedure polish "Rewrite a draft until every check passes."

Start "Input." {
  draft: string "A draft."
  Next_Step revise
}

Loop revise Until summary.all_pass%s, At_Most 3, Else_Fail {
  Task_Agent check "Check the draft: {draft}" {
    Read draft
    Produce passed: true_or_false "Whether the draft passes."
    Next_Step summarize
  }

  Aggregate summarize "Whether the draft passes." {
    Read passed
    Aggregations {
      all_pass: All passed
    }
    Produce summary
    Next_Step fix
  }

  Task_Agent fix "Fix the draft: {draft}" {
    Read draft
    Produce draft: string "The fixed draft."
    Continue
  }

  Next_Step end
}

End "The draft." {
  Read draft
}
"""


def test_loop_until_the_value_of_an_aggregation_is_condition_on_plain_value() -> None:
    procedure = parse_procedure(_POLISH % ".value")
    with pytest.raises(
        ProcedureError,
        match=r"procedure.aip:8: error condition_on_plain_value: summary.all_pass.value "
        r"is the Until of Loop revise but it is a plain value",
    ):
        validate_loop_until(procedure)


def test_loop_until_an_unknown_field_of_an_aggregation_is_unknown_field() -> None:
    procedure = parse_procedure(_POLISH % ".other")
    with pytest.raises(
        ProcedureError, match=r"procedure.aip:8: error unknown_field: summary.all_pass is a"
    ):
        validate_loop_until(procedure)


def test_loop_until_an_aggregation_is_accepted() -> None:
    validate_loop_until(parse_procedure(_POLISH % ""))


def _over(items: str) -> Procedure:
    start = Step("s", "start", produces=(Field("notes", "list"),))
    body = Step("edit", "agent", loop="l")
    loop = Loop("l", "", 3, False, ("edit",), "end", 20, 8, form="over", items=items, item="n")
    return Procedure("p", (start, body), (loop,))


def test_loop_over_a_key_nothing_produces_is_rejected_at_the_loop_line() -> None:
    with pytest.raises(ProcedureError, match=r"procedure.aip:8: error unknown_key: remarks"):
        validate_loop_until(_over("remarks"))


def test_loop_over_a_produced_key_is_accepted() -> None:
    validate_loop_until(_over("notes"))


def test_body_step_producing_the_over_item_is_rejected_at_the_produce_line() -> None:
    base = _over("notes")
    body = Step("edit", "agent", produces=(Field("n", "string", line=13),), loop="l")
    procedure = Procedure("p", (base.steps[0], body), base.loops)
    with pytest.raises(ProcedureError, match=r"procedure.aip:13: error duplicate_producer: n"):
        validate_duplicate_producers(procedure)


def test_start_input_named_like_the_over_item_is_rejected_at_the_loop_line() -> None:
    base = _over("notes")
    fields = (Field("notes", "list"), Field("n", "string", line=3))
    start = Step("s", "start", produces=fields, next_step="l")
    with pytest.raises(ProcedureError, match=r"procedure.aip:8: error duplicate_producer: n"):
        validate_duplicate_producers(Procedure("p", (start, base.steps[1]), base.loops))


def test_two_steps_of_one_pass_producing_the_same_key_are_duplicate_producer() -> None:
    text = """Procedure polish "Twice."

Start "Input." {
  topic: string "The topic."
  Next_Step rounds
}

Loop rounds 2 Times {
  Task_Agent write "Write." {
    Read topic
    Produce draft: string "The draft."
    Next_Step rewrite
  }

  Task_Agent rewrite "Rewrite." {
    Read draft
    Produce draft: string "The new draft."
    Continue
  }

  Next_Step end
}

End "Done." {
  Read draft
}
"""
    with pytest.raises(ProcedureError, match=r"procedure.aip:17: error duplicate_producer: draft"):
        validate_duplicate_producers(parse_procedure(text))


def test_step_going_outside_its_loop_is_rejected() -> None:
    with pytest.raises(ProcedureError, match=r"procedure.aip:12: error flow_leaves_body"):
        validate_loop_flow(_looped("publish"))


@pytest.mark.parametrize(
    ("body_step", "line"),
    [
        (Step("check", "route", branches=(("true", "publish"),), branch_lines=(14,)), 14),
        (Step("check", "route", confidence_target="publish", confidence_line=15), 15),
    ],
)
@pytest.mark.parametrize(("form", "word"), [("times", "Loop"), ("for", "For")])
def test_jump_leaving_a_body_is_reported_at_its_line_naming_the_loop(
    body_step: Step, line: int, form: str, word: str
) -> None:
    loop = Loop("l", "", 2, False, ("check",), "end", 20, 8, form=form)
    procedure = Procedure("p", (replace(body_step, loop="l"),), (loop,))
    expected = f"procedure.aip:{line}: error flow_leaves_body: check goes to publish, "
    with pytest.raises(ProcedureError, match=f"{expected}which is outside {word} l"):
        validate_loop_flow(procedure)


def test_nested_exit_leaving_a_for_names_both_loops_by_their_word() -> None:
    outer = Loop("each", "", 2, False, ("a",), "end", 30, 5, form="for")
    inner = Loop("polish", "", 2, False, ("a",), "publish", 25, 8, form="times", parent="each")
    procedure = Procedure("p", (Step("a", "agent", loop="polish"),), (outer, inner))
    expected = "25: error flow_leaves_body: Loop polish exits to publish, which is outside For each"
    with pytest.raises(ProcedureError, match=expected):
        validate_loop_flow(procedure)


def test_branch_back_to_an_earlier_step_without_loop_is_rejected() -> None:
    steps = (
        Step("check", "agent", next_step="route", next_line=5),
        Step("route", "route", branches=(("bad", "check"),), branch_lines=(9,)),
    )
    with pytest.raises(ProcedureError, match=r"procedure.aip:9: error cycle_without_loop"):
        validate_no_cycle_without_loop(Procedure("p", steps))


def test_step_of_a_loop_body_going_back_without_continue_is_a_cycle() -> None:
    steps = (
        Step("a", "agent", next_step="b", next_line=3, loop="L"),
        Step("b", "agent", next_step="a", next_line=4, loop="L"),
    )
    loop = Loop("L", "", 2, False, ("a", "b"), "end", 6, 1, form="times")
    with pytest.raises(ProcedureError, match=r"procedure.aip:4: error cycle_without_loop"):
        validate_no_cycle_without_loop(Procedure("p", steps, (loop,)))


def test_forward_flow_without_loop_is_accepted() -> None:
    steps = (Step("a", "agent", next_step="b", next_line=3), Step("b", "end"))
    validate_no_cycle_without_loop(Procedure("p", steps))


def _jumper(target: str) -> Procedure:
    outside = Step("route", "route", branches=(("true", target),), branch_lines=(11,))
    body = (Step("check", "agent", loop="l"), Step("fix", "agent", loop="l"))
    return Procedure(
        "p", (outside, *body), (Loop("l", "ok", 3, False, ("check", "fix"), "end", 20, 8),)
    )


def test_branch_into_the_middle_of_a_body_is_rejected() -> None:
    with pytest.raises(ProcedureError, match=r"procedure.aip:11: error jump_into_body"):
        validate_loop_entry(_jumper("fix"))


def test_branch_to_the_first_step_of_a_body_is_rejected() -> None:
    expected = "11: error jump_into_body: route goes to check, which is inside Loop l"
    with pytest.raises(ProcedureError, match=expected):
        validate_loop_entry(_jumper("check"))


def test_branch_to_a_loop_by_its_name_is_accepted() -> None:
    validate_loop_entry(_jumper("l"))


def test_confidence_below_into_a_for_body_is_rejected_at_its_line() -> None:
    check = Step("check", "route", confidence_target="fix", confidence_line=4)
    fix = Step("fix", "agent", loop="each")
    loop = Loop("each", "", 2, False, ("fix",), "end", 20, 8, form="for")
    expected = "4: error jump_into_body: check goes to fix, which is inside For each"
    with pytest.raises(ProcedureError, match=expected):
        validate_loop_entry(Procedure("p", (check, fix), (loop,)))


def test_loop_exit_into_another_body_is_rejected_at_the_exit_line() -> None:
    steps = (Step("a", "agent", loop="first"), Step("b", "agent", loop="second"))
    first = Loop("first", "", 2, False, ("a",), "b", 9, 5, form="times")
    second = Loop("second", "", 2, False, ("b",), "end", 20, 12, form="times")
    expected = "9: error jump_into_body: Loop first exits to b, which is inside Loop second"
    with pytest.raises(ProcedureError, match=expected):
        validate_loop_entry(Procedure("p", steps, (first, second)))


def test_nested_loop_exiting_to_a_step_of_the_body_around_it_is_accepted() -> None:
    inner_step = Step("improve", "agent", loop="inner")
    after = Step("review", "agent", loop="outer")
    outer = Loop("outer", "", 2, False, ("improve", "review"), "end", 30, 5, form="times")
    inner = Loop(
        "inner", "", 2, False, ("improve",), "review", 25, 14, form="times", parent="outer"
    )
    validate_loop_entry(Procedure("p", (inner_step, after), (outer, inner)))


def test_first_jump_into_a_body_by_line_is_reported() -> None:
    steps = (
        Step("late", "agent", next_step="fix", next_line=9),
        Step("early", "agent", next_step="fix", next_line=4),
        Step("fix", "agent", loop="l"),
    )
    loop = Loop("l", "", 2, False, ("fix",), "end", 20, 12, form="times")
    with pytest.raises(ProcedureError, match="4: error jump_into_body: early"):
        validate_loop_entry(Procedure("p", steps, (loop,)))


def test_outer_step_going_to_the_first_step_of_an_inner_body_is_rejected() -> None:
    outline = Step("outline", "agent", next_step="improve", next_line=12, loop="outer")
    improve = Step("improve", "agent", loop="inner")
    outer = Loop("outer", "", 2, False, ("outline",), "end", 30, 5, form="times")
    inner = Loop("inner", "", 2, False, ("improve",), "outer", 25, 14, form="times")
    with pytest.raises(ProcedureError, match=r"procedure.aip:12: error jump_into_body"):
        validate_loop_entry(Procedure("p", (outline, improve), (outer, inner)))


def test_step_going_to_a_sibling_in_its_loop_is_accepted() -> None:
    validate_loop_flow(_looped("fix"))


PROCEDURE = Procedure("p", (Step("a", "agent"), Step("s", "start")))


def _flow(reads: tuple[str, ...]) -> Procedure:
    return Procedure(
        "p",
        (
            Step("start", "start", produces=(Field("name", "string"),), next_step="hello"),
            Step("hello", "agent", reads=reads, reads_line=9, next_step="end"),
            Step("end", "end"),
        ),
    )


def test_config_naming_a_task_agent_is_accepted() -> None:
    validate_config(PROCEDURE, Config((("a", StepConfig()),)))


def test_config_naming_a_non_agent_step_is_refused() -> None:
    with pytest.raises(ProcedureError, match=r"unknown_step: aipr\.toml"):
        validate_config(PROCEDURE, Config((("s", StepConfig()),)))


def test_config_naming_a_missing_step_is_refused() -> None:
    with pytest.raises(ProcedureError, match="unknown_step"):
        validate_config(PROCEDURE, Config((("zzz", StepConfig()),)))


def test_reading_a_produced_key_is_accepted() -> None:
    validate_reads(_flow(("name",)))


def test_a_connected_flow_is_reachable() -> None:
    validate_reachable(_flow(("name",)))


def test_an_empty_procedure_is_reachable() -> None:
    validate_reachable(Procedure("p", ()))


def test_two_steps_with_the_same_name_are_refused() -> None:
    twice = Procedure("p", (Step("hello", "agent"), Step("hello", "agent")))
    with pytest.raises(ProcedureError, match="error duplicate_step: hello"):
        validate_unique_names(twice)


def test_a_loop_named_like_a_step_is_refused_on_its_header() -> None:
    loop = Loop("hello", "", 2, False, (), "end", 0, 9, form="times")
    clash = Procedure("p", (Step("hello", "agent", line=3),), loops=(loop,))
    with pytest.raises(ProcedureError, match=r"procedure.aip:9: error duplicate_step: hello"):
        validate_unique_names(clash)


def test_distinct_step_names_are_accepted() -> None:
    validate_unique_names(_flow(("name",)))


def test_a_step_nothing_reaches_is_refused() -> None:
    flow = _flow(("name",))
    with_orphan = Procedure("p", (*flow.steps, Step("orphan", "agent", next_step="end")))
    with pytest.raises(ProcedureError, match="error unreachable_step: orphan"):
        validate_reachable(with_orphan)


def _unreached(after_start: str, after_improve: str) -> Procedure:
    """A For inside a Loop, then two steps nothing points at."""
    steps = (
        Step("start", "start", line=3, next_step=after_start),
        Step("improve", "agent", line=9, loop="outer", next_step=after_improve),
        Step("apply", "agent", line=12, loop="each", continues=True),
        Step("orphan", "agent", line=20, next_step="end"),
        Step("stray", "agent", line=24, next_step="end"),
        Step("end", "end", line=28),
    )
    outer = Loop("outer", "", 2, False, ("improve", "apply"), "end", 18, 8, form="times")
    each = Loop("each", "", 2, False, ("apply",), "end", 15, 11, form="for")
    return Procedure("p", steps, (outer, each))


@pytest.mark.parametrize(
    ("after_start", "after_improve", "expected"),
    [
        ("end", "each", "procedure.aip:8: error unreachable_step: Loop outer is not reached"),
        ("outer", "end", "procedure.aip:11: error unreachable_step: For each is not reached"),
        ("outer", "each", "procedure.aip:20: error unreachable_step: orphan is not reached"),
    ],
)
def test_first_unreached_node_of_the_file_is_reported_at_its_line(
    after_start: str, after_improve: str, expected: str
) -> None:
    with pytest.raises(ProcedureError, match=expected):
        validate_reachable(_unreached(after_start, after_improve))


def test_unreached_step_of_an_entered_loop_is_reported_as_the_step() -> None:
    steps = (
        Step("start", "start", next_step="polish"),
        Step("improve", "agent", loop="polish", continues=True),
        Step("proofread", "agent", line=15, loop="polish", continues=True),
    )
    loop = Loop("polish", "", 2, False, ("improve", "proofread"), "end", 18, 8, form="times")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:15: error .*: proofread is not"):
        validate_reachable(Procedure("p", steps, (loop,)))


def _loop_then_read(key: str) -> Procedure:
    check = Step(
        "check",
        "agent",
        produces=(Field("passed", "true_or_false"),),
        next_step="fix",
        loop="l",
    )
    fix = Step(
        "fix",
        "agent",
        produces=(Field("note", "string"),),
        loop="l",
        continues=True,
    )
    publish = Step("publish", "agent", reads=(key,), reads_line=26, next_step="end")
    return Procedure(
        "p",
        (
            Step("start", "start", produces=(Field("draft", "string"),), next_step="check"),
            check,
            fix,
            publish,
            Step("end", "end", reads=("note",)),
        ),
        (Loop("l", "passed", 3, False, ("check", "fix"), "publish", 20, 8),),
    )


def test_key_written_after_a_possible_loop_exit_is_unavailable_after_the_loop() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:26: error unavailable_key: note"):
        validate_reads_available(_loop_then_read("note"))


def test_key_written_before_every_loop_exit_is_available_after_the_loop() -> None:
    validate_reads_available(_loop_then_read("draft"))


def test_an_empty_procedure_has_no_unavailable_reads() -> None:
    validate_reads_available(Procedure("p", ()))


def test_over_a_key_that_is_not_a_list_is_a_type_mismatch() -> None:
    start = Step("s", "start", produces=(Field("notes", "string"),))
    loop = Loop("l", "", 3, False, ("e",), "end", 9, 5, form="over", items="notes", item="n")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:5: error type_mismatch: notes"):
        validate_loop_until(Procedure("p", (start,), (loop,)))


@pytest.mark.parametrize("items", ["index", "iterations", "polish", "polish.iterations"])
@pytest.mark.parametrize(("form", "word"), [("over", "Loop"), ("for", "For")])
def test_loop_key_as_the_list_of_a_fold_is_a_type_mismatch(
    items: str, form: str, word: str
) -> None:
    polish = Loop("polish", "", 2, False, ("improve",), "recount", 9, 5, form="times")
    recount = Loop(
        "recount", "", 3, False, ("note",), "end", 30, 18, form=form, items=items, item="n"
    )
    with pytest.raises(
        ProcedureError,
        match=rf"procedure\.aip:18: error type_mismatch: {items} is the list of {word} recount "
        "but it is not a list",
    ):
        validate_loop_until(Procedure("p", (), (polish, recount)))


def test_for_over_a_key_nothing_produces_says_for() -> None:
    loop = Loop("l", "", 3, False, ("e",), "end", 9, 5, form="for", items="notes", item="n")
    with pytest.raises(ProcedureError, match=r"error unknown_key: notes is the list of For l "):
        validate_loop_until(Procedure("p", (), (loop,)))


def _until_on_aggregation(name: str) -> Procedure:
    aggregate = Step(
        "summarize",
        "aggregate",
        produces=(Field("summary", ""),),
        aggregations=(Aggregation("all_pass", "all", "passed", line=3),),
    )
    loop = Loop("l", f"summary.{name}", 3, False, ("summarize",), "end", 8, 5)
    return Procedure("p", (aggregate,), (loop,))


def test_until_on_a_question_the_decision_lacks_is_unknown_field() -> None:
    decide = Step(
        "classify",
        "decide",
        produces=(Field("classification", ""),),
        questions=(Question("tone", "true_or_false"),),
    )
    loop = Loop("l", "classification.polite", 3, False, ("classify",), "end", 8, 5)
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:5: error unknown_field: classification has no question polite",
    ):
        validate_loop_until(Procedure("p", (decide,), (loop,)))


def test_until_on_an_aggregation_the_key_lacks_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:5: error unknown_field: summary has no aggregation all_good",
    ):
        validate_loop_until(_until_on_aggregation("all_good"))


def test_until_on_an_aggregation_the_key_has_is_accepted() -> None:
    validate_loop_until(_until_on_aggregation("all_pass"))


def test_reading_an_unproduced_key_is_refused_with_its_line() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:9: error unknown_key: mood"):
        validate_reads(_flow(("name", "mood")))


def _chain(length: int) -> tuple[Step, ...]:
    """Steps s0 -> s1 -> ... -> s<length-1> -> end, one Next_Step each."""
    names = [f"s{index}" for index in range(length)]
    nexts = [*names[1:], "end"]
    return tuple(
        Step(name, "agent", next_step=target, next_line=index + 1)
        for index, (name, target) in enumerate(zip(names, nexts, strict=True))
    )


def test_a_chain_longer_than_the_recursion_limit_is_accepted() -> None:
    validate_no_cycle_without_loop(Procedure("p", (*_chain(5000), Step("end", "end"))))


def test_a_chain_longer_than_the_recursion_limit_that_goes_back_is_a_cycle() -> None:
    steps = _chain(5000)
    last = replace(steps[-1], next_step="s0", next_line=9999)
    with pytest.raises(ProcedureError, match=r"procedure\.aip:9999: error cycle_without_loop"):
        validate_no_cycle_without_loop(Procedure("p", (*steps[:-1], last, Step("end", "end"))))
