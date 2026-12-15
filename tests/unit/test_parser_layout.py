"""Unit tests of the layout of procedure.aip: newlines carry no meaning."""

import re

import pytest

from aipr.errors import ProcedureError
from aipr.parser import parse_procedure

HEADER = 'Procedure p "P."\n\nStart "In." {\n  name: string "A name."\n  Next_Step hello\n}\n\n'
END = '\nEnd "Done." {\n  Read greeting\n}\n'


def _step(block: str) -> str:
    return f'{HEADER}Task_Agent hello "Greet." {{\n{block}\n}}\n{END}'


def test_read_produce_and_next_step_may_wrap() -> None:
    text = _step('  Read\n    name\n  Produce greeting:\n    string "G."\n  Next_Step\n    end')
    step = parse_procedure(text).step("hello")
    assert (step.reads, step.produces[0].name, step.next_step) == (("name",), "greeting", "end")


def test_whole_file_may_sit_on_one_line() -> None:
    text = (
        'Procedure p "P." Start "In."{name:string "A name." Next_Step hello} '
        'Task_Agent hello "Greet." { Read name Produce greeting: string "G." Next_Step end } '
        'End "Done." { Read greeting }'
    )
    assert [step.name for step in parse_procedure(text).steps] == ["start", "hello", "end"]


def test_description_and_brace_may_sit_on_other_lines() -> None:
    text = f'{HEADER}Task_Agent hello\n  "Greet."\n{{\n  Read name\n  Next_Step end\n}}\n{END}'
    assert parse_procedure(text).step("hello").instruction == "Greet."


def test_string_keeps_its_lines_and_escapes() -> None:
    text = f'{HEADER}Task_Agent hello "a\\n  b\nc" {{\n  Next_Step end\n}}\n{END}'
    assert parse_procedure(text).step("hello").instruction == "a\n  b\nc"


def test_line_of_a_clause_is_the_line_of_its_first_token() -> None:
    step = parse_procedure(_step("  Read\n    name\n  Next_Step\n    end")).step("hello")
    assert (step.reads_line, step.next_line) == (9, 11)


def test_keys_named_like_keywords_are_read() -> None:
    text = _step("  Read name, task, output\n  Next_Step end")
    assert parse_procedure(text).step("hello").reads == ("name", "task", "output")


def test_named_string_is_defined_after_its_use() -> None:
    text = f'{HEADER}Task_Agent hello greet {{\n  Next_Step end\n}}\n{END}greet = "Hi."\n'
    assert parse_procedure(text).step("hello").instruction == "Hi."


@pytest.mark.parametrize(
    ("block", "message"),
    [
        (
            "  Read name,\n  Produce g: string",
            "9: error syntax_error: expected a key after ',', got 'Produce'",
        ),
        ("  Read name\n    other", "10: error syntax_error: expected a clause or '}', got 'other'"),
        (
            '  Produce g: string "a" "b"',
            "9: error syntax_error: expected a clause or '}', got a string",
        ),
        (
            "  Produce g: choice [a b]",
            "9: error syntax_error: expected ',' or ']' after the label a, got 'b'",
        ),
        ("  Produce g: choice [a,]", "9: error syntax_error: expected a label after ',', got ']'"),
        (
            "  Use assets/a.md,\n  Next_Step end",
            "9: error syntax_error: expected a path after ',', got 'Next_Step'",
        ),
        ("  Next_Step", "9: error syntax_error: expected a step after 'Next_Step', got '}'"),
        ("  Read name;", "9: error syntax_error: unexpected character ';'"),
        ('  g = "x"', "9: error syntax_error: a named string is written at top level"),
        ("  Produce g:", "9: error syntax_error: expected a type after 'g:', got '}'"),
    ],
)
def test_malformed_clause_is_a_syntax_error_at_the_line_of_its_first_token(
    block: str, message: str
) -> None:
    with pytest.raises(ProcedureError, match=re.escape(f"procedure.aip:{message}")):
        parse_procedure(_step(block))


def test_file_ending_inside_a_clause_is_not_an_unclosed_step() -> None:
    with pytest.raises(ProcedureError, match="expected a key after ',', got the end of the file"):
        parse_procedure(f'{HEADER}End "Done." {{\n  Read a,\n    b,\n')


def test_step_keyword_inside_a_block_is_an_unclosed_step_at_its_line() -> None:
    text = f'{HEADER}Task_Agent hello "G." {{ Read name End "Done." {{ }}'
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error unclosed_step: hello"):
        parse_procedure(text)


def test_header_clause_after_a_named_string_belongs_in_the_header() -> None:
    text = 'Procedure p "P."\nt = "x"\nRequires python 3.10\n' + HEADER.split("\n\n", 1)[1]
    with pytest.raises(ProcedureError, match=r"procedure\.aip:3: error syntax_error: 'Requires'"):
        parse_procedure(text + END)


def test_wrapped_requires_is_one_clause() -> None:
    text = 'Procedure p "P."\n  Requires\n    python\n    3.10\n\n' + HEADER.split("\n\n", 1)[1]
    text = text.replace("Next_Step hello", "Next_Step end") + END
    assert parse_procedure(text).requires == (("python", "3.10"),)


def test_use_may_wrap_after_its_commas_and_keeps_reference_descriptions() -> None:
    text = _step(
        '  Use assets/a.md,\n    references/b.md "B.",\n    references/c.md "C."\n  Next_Step end'
    )
    step = parse_procedure(text).step("hello")
    assert step.references == (("references/b.md", "B."), ("references/c.md", "C."))


def test_route_on_one_line_with_a_wrapped_confidence_below() -> None:
    text = (
        f'{HEADER}Route hello "R." {{ Read name a->end b->end\n  Confidence_Below\n    0.9\n'
        f"    -> end }}\n{END}"
    )
    step = parse_procedure(text).step("hello")
    assert (step.branches, step.confidence_below) == ((("a", "end"), ("b", "end")), 0.9)


def test_malformed_confidence_below_keeps_its_message() -> None:
    text = f'{HEADER}Route hello "R." {{ Read name Confidence_Below 0.9 }}\n{END}'
    with pytest.raises(ProcedureError, match="Confidence_Below needs a bar and a target"):
        parse_procedure(text)


def test_loop_header_may_wrap() -> None:
    text = (
        'Procedure p "P."\nStart "In." { Next_Step again }\n'
        "Loop again\n  Until ok,\n  At_Most\n  2\n{\n"
        '  Task_Agent fix "F." {\n    Produce ok: true_or_false "ok"\n    Continue\n  }\n'
        "  Next_Step\n    end\n}\n"
        'End "Done." { }\n'
    )
    loop = parse_procedure(text).loops[0]
    assert (loop.until, loop.at_most, loop.exit, loop.exit_line) == ("ok", 2, "end", 12)


def test_for_header_with_unknown_option_is_unsupported() -> None:
    text = (
        'Procedure p "P."\nStart "In." { Next_Step each }\n'
        "For each Over xs As x, At_Most 2, Shuffle yes {\n"
        '  Task_Agent a "A." { Continue }\n  Next_Step end\n}\nEnd "Done." { }\n'
    )
    with pytest.raises(ProcedureError, match="unsupported: For option Shuffle yes is not"):
        parse_procedure(text)


def test_loop_form_that_is_not_supported_quotes_its_header() -> None:
    text = 'Procedure p "P."\nStart "In." { Next_Step again }\nLoop again "x" {\n}\n'
    with pytest.raises(ProcedureError, match='unsupported: Loop again "x" is not supported'):
        parse_procedure(text)


def test_named_string_inside_a_loop_body_is_a_syntax_error() -> None:
    text = (
        'Procedure p "P."\nStart "In." { Next_Step again }\n'
        'Loop again 2 Times {\n  t = "x"\n  Task_Agent a "A." { Continue }\n'
        '  Next_Step end\n}\nEnd "Done." { }\n'
    )
    message = r"procedure\.aip:4: error syntax_error: a named string"
    with pytest.raises(ProcedureError, match=message):
        parse_procedure(text)


def test_file_without_procedure_header_is_a_syntax_error() -> None:
    with pytest.raises(ProcedureError, match="syntax_error: no Procedure header"):
        parse_procedure("")
