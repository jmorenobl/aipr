"""The parser and the named strings of a procedure."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure

PROCEDURE = """Procedure p "x"
Start "in" {
  Next_Step end
}
End "out" {
}
"""
ONCE = 'text = "one"\n'


@pytest.mark.parametrize(
    ("source", "line", "first"),
    [
        (ONCE + ONCE + PROCEDURE, 2, 1),
        (ONCE + PROCEDURE + ONCE, 8, 1),
        (ONCE + ONCE + ONCE + PROCEDURE, 2, 1),
        ('other = "x"\n' + ONCE + PROCEDURE + ONCE, 9, 2),
        ('text = "one" text = "two"\n' + PROCEDURE, 1, 1),
    ],
)
def test_second_definition_of_a_name_is_duplicate_name(source: str, line: int, first: int) -> None:
    with pytest.raises(ProcedureError) as raised:
        parse_procedure(source)

    assert str(raised.value) == (
        f"procedure.aip:{line}: error duplicate_name: "
        f"text is already a named string, defined on line {first}"
    )


def test_names_that_differ_only_in_case_are_two_names() -> None:
    source = ONCE + 'Text = "two"\n' + PROCEDURE

    assert parse_procedure(source).name == "p"


USES = """Procedure p about
  Use_When
    occasion
Start "in" {
  topic: string
    topic_text
  Next_Step ask
}
Task_Agent ask
  ask_text {
  Read topic
  Use references/r.md
    style
  Produce answer: string
    answer_text
  Next_Step judge
}
Decide judge "Judge." {
  Read answer
  Answer_Questions {
    good: true_or_false
      question
  }
  Produce verdict
  Next_Step end
}
End "out" {
}
"""
USE_LINES = {
    "about": 1,
    "occasion": 2,
    "topic_text": 5,
    "ask_text": 9,
    "style": 12,
    "answer_text": 14,
    "question": 21,
}


def definitions(names: list[str]) -> str:
    return "".join(f'{name} = "a text"\n' for name in names)


def test_every_name_may_be_defined_below_its_use() -> None:
    assert parse_procedure(USES + definitions(list(USE_LINES))).name == "p"


@pytest.mark.parametrize(("missing", "line"), USE_LINES.items())
def test_undefined_name_is_unknown_name_at_the_line_of_its_clause(missing: str, line: int) -> None:
    source = USES + definitions([name for name in USE_LINES if name != missing])

    with pytest.raises(ProcedureError) as raised:
        parse_procedure(source)

    assert str(raised.value) == (
        f"procedure.aip:{line}: error unknown_name: "
        f"{missing} is used where a string goes, but no named string has that name"
    )


def test_names_nothing_uses_are_kept_in_file_order_with_their_lines() -> None:
    source = 'zeta = "z"\nused = "u"\n' + PROCEDURE.replace('"x"', "used") + 'alpha = "a"\n'

    assert parse_procedure(source).unused_strings == (("zeta", 1), ("alpha", 9))


def test_names_used_above_their_definitions_are_not_unused() -> None:
    assert parse_procedure(USES + definitions(list(USE_LINES))).unused_strings == ()


@pytest.mark.parametrize("keyword", ["Start", "End"])
def test_word_after_start_or_end_is_its_description_by_name(keyword: str) -> None:
    source = ONCE + PROCEDURE.replace(
        f'{keyword} "{"in" if keyword == "Start" else "out"}"', f"{keyword} text"
    )

    procedure = parse_procedure(source)

    step = next(step for step in procedure.steps if step.kind == keyword.lower())
    assert (step.name, step.instruction) == (keyword.lower(), "one")
    assert procedure.unused_strings == ()


def decide(entries: str) -> str:
    return (
        'Procedure p "x"\n'
        'Decide judge "Judge." {\n'
        "  Answer_Questions {\n"
        f"{entries}"
        "  }\n"
        "  Produce verdict\n"
        "  Next_Step end\n"
        "}\n"
        'End "out" {\n'
        "}\n"
    )


TONE = '    tone: choice [angry, calm] "How?"\n'


def test_named_string_may_be_the_text_of_a_criterion() -> None:
    entries = TONE + '    angry: text\n    calm: "Else."\n    sure: true_or_false\n'

    procedure = parse_procedure(ONCE + decide(entries))

    step = next(step for step in procedure.steps if step.kind == "decide")
    assert [question.name for question in step.questions] == ["tone", "sure"]
    assert step.questions[0].criteria == (("angry", "one"), ("calm", "Else."))
    assert procedure.unused_strings == ()


def test_undefined_text_of_a_criterion_is_unknown_name_at_the_line_of_the_criterion() -> None:
    source = decide(TONE + "    angry:\n      nothing\n")

    with pytest.raises(ProcedureError, match=r"procedure\.aip:5: error unknown_name: nothing "):
        parse_procedure(source)


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ("    angry: text\n", "expected a type after 'angry:', got 'text'"),
        (TONE + "    angry: STRING\n", "expected a type after 'angry:', got 'STRING'"),
        (TONE + "    mood: pick [a, b]\n", "expected a type after 'mood:', got 'pick'"),
        (TONE + '    mood: pick "How?"\n', "expected a type after 'mood:', got 'pick'"),
    ],
)
def test_word_that_is_no_criterion_text_opens_a_question(entries: str, message: str) -> None:
    with pytest.raises(ProcedureError, match=message):
        parse_procedure(ONCE + decide(entries))


@pytest.mark.parametrize("keyword", ["Do_Not_Use_When", "Avoid"])
def test_undefined_name_of_a_header_clause_is_at_the_line_of_its_keyword(keyword: str) -> None:
    source = f'Procedure p "x"\n  {keyword}\n    nothing\nEnd "out" {{\n}}\n'

    with pytest.raises(ProcedureError, match=r"procedure\.aip:2: error unknown_name: nothing "):
        parse_procedure(source)
