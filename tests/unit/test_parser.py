"""Unit tests of the procedure.aip and aipr.toml parsers."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_config, parse_procedure
from aipr.model import CONTINUE_TARGET, Step

SOURCE = """Procedure summary "Summarise a text."

Start "Input." {
  text: string "The text."
  Next_Step summarise
}

Task_Agent summarise "Summarise {text}" {
  Read text
  Produce tone: choice [angry, calm] "The tone."
  Next_Step end
}

End "The summary." {
  Read tone
}
"""


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("Requires", "expected an interpreter after 'Requires', such as 'python 3.10'"),
        ("Requires python", "expected a version after 'Requires python'"),
        ("Requires python x", "expected a version after 'Requires python', got 'x'"),
        ("Requires python 3 4", "unexpected '4' after 'Requires python 3'"),
        ("Requires python>=3", "unexpected character '>'"),
        ("Requires python 3=", "unexpected '=' after 'Requires python 3'"),
        ("Requires 3 4", "expected an interpreter after 'Requires', such as 'python 3.10'"),
    ],
)
def test_malformed_requires_is_a_syntax_error_on_its_line(line: str, message: str) -> None:
    text = SOURCE.replace('summary "Summarise a text."', f'summary "Summarise a text."\n{line}')
    with pytest.raises(ProcedureError, match=f"procedure.aip:2: error syntax_error: {message}"):
        parse_procedure(text)


@pytest.mark.parametrize(
    ("line", "word"),
    [
        ("Requires python 3.11", "Requires"),
        ("trigger_when something", "Use_When"),
        ("ANTI_PATTERN", "Avoid"),
        ("Do_Not_Use_When never", "Do_Not_Use_When"),
    ],
)
def test_header_line_after_the_first_step_is_a_syntax_error(line: str, word: str) -> None:
    between = SOURCE.replace("\nTask_Agent", f"\n{line}\n\nTask_Agent", 1)
    inside = SOURCE.replace("  Read text\n", f"  Read text\n  {line}\n", 1)
    for text in (between, inside):
        number = text.splitlines().index(next(s for s in text.splitlines() if line in s)) + 1
        with pytest.raises(
            ProcedureError,
            match=f"procedure.aip:{number}: error syntax_error: '{word}' belongs in the header",
        ):
            parse_procedure(text)


def test_branch_label_named_like_a_header_word_is_not_a_header_line() -> None:
    text = 'Procedure p "P."\nRoute r {\n  avoid -> end\n}\nEnd {\n}\n'
    assert parse_procedure(text).steps[0].branches == (("avoid", "end"),)


def test_well_formed_requires_is_lowercased_in_the_model() -> None:
    text = SOURCE.replace('"Summarise a text."', '"Summarise a text."\nRequires PYTHON 3.10')
    assert parse_procedure(text).requires == (("python", "3.10"),)


def test_requires_of_another_interpreter_is_unsupported_on_its_line() -> None:
    text = SOURCE.replace(
        'summary "Summarise a text."', 'summary "Summarise a text."\nRequires node 20'
    )
    message = (
        "procedure.aip:2: error unsupported: Requires node 20: "
        "aipr runs python scripts only; write Requires python <version>"
    )
    with pytest.raises(ProcedureError) as raised:
        parse_procedure(text)
    assert str(raised.value) == message


def _step_with_use(use_line: str, header: str = "") -> Step:
    text = SOURCE.replace(
        "  Read text\n  Produce tone", f"  Read text\n  {use_line}\n  Produce tone"
    )
    return parse_procedure(header + text).step("summarise")


def test_use_keeps_a_quoted_description_with_commas_for_references_only() -> None:
    step = _step_with_use('Use assets/a.md, references/b.md "Only for x, y or z."')
    assert step.references == (("references/b.md", "Only for x, y or z."),)
    assert step.uses == ("assets/a.md", "references/b.md")


def test_use_takes_the_description_from_a_named_text() -> None:
    step = _step_with_use("Use references/b.md note", 'note = "A named text."\n')
    assert step.references == (("references/b.md", "A named text."),)


def test_use_without_description_gives_an_empty_one() -> None:
    assert _step_with_use("Use references/b.md").references == (("references/b.md", ""),)


def test_decide_produce_with_a_type_is_a_syntax_error_on_its_line() -> None:
    text = SOURCE.replace(
        'Task_Agent summarise "Summarise {text}" {\n  Read text\n  Produce tone: choice'
        ' [angry, calm] "The tone."',
        'Decide summarise "Summarise." {\n  Read text\n  Answer_Questions {\n'
        '    billing: true_or_false "Charge?"\n  }\n  Produce tone: object "The tone."',
    )
    with pytest.raises(ProcedureError, match=r"procedure\.aip:13: error syntax_error"):
        parse_procedure(text)


def test_loop_without_at_most_is_missing_cap_on_its_header_line() -> None:
    text = SOURCE.replace(
        'Task_Agent summarise "Summarise {text}" {',
        'Loop again Until tone, Else_Fail {\n  Task_Agent summarise "Summarise {text}" {',
    )
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error missing_cap"):
        parse_procedure(text)


TIMES_SOURCE = (
    'Procedure p "P."\n\nStart "In." {\n  Next_Step again\n}\n\n'
    "{header}\n"
    '  Task_Agent fix "Fix." {\n    Produce draft: string "D."\n    Continue\n  }\n'
    '  Next_Step end\n}\n\nEnd "Done." {\n}\n'
)


def test_times_loop_is_a_loop_node_with_its_count() -> None:
    loop = parse_procedure(TIMES_SOURCE.replace("{header}", "Loop again 2 Times {")).loops[0]
    assert (loop.form, loop.at_most, loop.steps) == ("times", 2, ("fix",))


@pytest.mark.parametrize("cap", [1, 5])
def test_at_most_after_times_leaves_the_count_as_the_cap(cap: int) -> None:
    header = f"Loop again 2 Times, At_Most {cap} {{"
    loop = parse_procedure(TIMES_SOURCE.replace("{header}", header)).loops[0]
    assert (loop.form, loop.at_most) == ("times", 2)


@pytest.mark.parametrize("header", ["Loop again 0 Times {", "Loop again 0 Times, At_Most 5 {"])
def test_zero_times_is_missing_cap_on_its_header_line(header: str) -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:7: error missing_cap"):
        parse_procedure(TIMES_SOURCE.replace("{header}", header))


def test_else_fail_after_times_is_syntax_error_on_its_header_line() -> None:
    header = "Loop again 2 Times, Else_Fail {"
    with pytest.raises(ProcedureError, match=r"procedure\.aip:7: error syntax_error"):
        parse_procedure(TIMES_SOURCE.replace("{header}", header))


def test_over_loop_is_a_loop_node_with_its_list_and_item() -> None:
    header = "Loop again Over notes As note, At_Most 3 {"
    loop = parse_procedure(TIMES_SOURCE.replace("{header}", header)).loops[0]
    assert (loop.form, loop.items, loop.item, loop.at_most) == ("over", "notes", "note", 3)


@pytest.mark.parametrize("word", ["max", "Max", "MAX"])
@pytest.mark.parametrize(
    "header",
    ["Loop again Over notes As note, {word} 3 {", "For again Over notes As note, {word} 3 {"],
)
def test_max_in_any_case_is_the_cap_of_a_loop(header: str, word: str) -> None:
    source = TIMES_SOURCE.replace("{header}", header.replace("{word}", word))
    assert parse_procedure(source).loops[0].at_most == 3


def test_over_without_at_most_is_missing_cap_on_its_header_line() -> None:
    header = "Loop again Over notes As note {"
    with pytest.raises(ProcedureError, match=r"procedure\.aip:7: error missing_cap"):
        parse_procedure(TIMES_SOURCE.replace("{header}", header))


NESTED_SOURCE = (
    'Procedure p "P."\n\nStart "In." {\n  Next_Step outer\n}\n\n'
    "Loop outer 2 Times {\n"
    "  Loop inner 3 Times {\n"
    '    Task_Agent fix "Fix." {\n      Continue\n    }\n'
    "    Next_Step review\n  }\n"
    '  Task_Agent review "Review." {\n    Continue\n  }\n'
    '  Next_Step end\n}\n\nEnd "Done." {\n}\n'
)


def test_nested_loop_keeps_its_steps_in_the_innermost_loop() -> None:
    procedure = parse_procedure(NESTED_SOURCE)
    assert [(step.name, step.loop) for step in procedure.steps[1:3]] == [
        ("fix", "inner"),
        ("review", "outer"),
    ]


def test_nested_loop_body_belongs_to_the_loop_that_contains_it() -> None:
    procedure = parse_procedure(NESTED_SOURCE)
    assert [(loop.name, loop.steps) for loop in procedure.loops] == [
        ("inner", ("fix",)),
        ("outer", ("fix", "review")),
    ]


ROUTE_SOURCE = (
    'Procedure p "P."\n\nStart "In." {\n  Next_Step again\n}\n\n'
    "{header}\n"
    '  Route On verdict "R." {\n    ok -> Continue\n    bad -> Continue\n  }\n'
    '  Next_Step end\n}\n\nEnd "Done." {\n}\n'
)


def test_route_branch_to_continue_inside_a_loop_is_kept_as_the_continue_target() -> None:
    header = "Loop again 2 Times {"
    procedure = parse_procedure(ROUTE_SOURCE.replace("{header}", header))
    assert procedure.step("verdict").branches == (("ok", CONTINUE_TARGET), ("bad", CONTINUE_TARGET))


def test_route_branch_to_continue_outside_a_loop_is_continue_outside_loop() -> None:
    text = (
        'Procedure p "P."\n\nStart "In." {\n  Next_Step verdict\n}\n\n'
        'Route On verdict "R." {\n  ok -> continue\n}\n\nEnd "Done." {\n}\n'
    )
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error continue_outside_loop"):
        parse_procedure(text)


def test_end_inside_loop_body_is_end_in_loop_on_its_line() -> None:
    text = (
        'Procedure p "P."\n\nStart "In." {\n  Next_Step again\n}\n\n'
        "Loop again Until ok, At_Most 2 {\n"
        '  End "Done." {\n  }\n  Next_Step end\n}\n'
    )
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error end_in_loop"):
        parse_procedure(text)


@pytest.mark.parametrize(
    ("header", "noun"),
    [("Loop again 2 Times {", "Loop"), ("For again Over items As item, At_Most 2 {", "For")],
)
def test_start_inside_a_body_is_start_in_loop_on_its_line(header: str, noun: str) -> None:
    text = f'Procedure p "P."\n{header}\n  Start "In." {{\n  }}\n  Next_Step end\n}}\n'
    message = rf"procedure\.aip:3: error start_in_loop: Start is inside {noun} again"
    with pytest.raises(ProcedureError, match=message):
        parse_procedure(text)


@pytest.mark.parametrize(
    "rest",
    ['"The greeting."\n  Next_Step end\n}', "\n  Next_Step end\n}", "}", '[a, b] "Tone."\n}'],
)
def test_produce_key_without_a_type_is_missing_type_on_the_produce_line(rest: str) -> None:
    text = f'Procedure p "P."\nTask_Agent hello "Hi." {{\n  Produce greeting {rest}\n'
    message = (
        "procedure.aip:3: error missing_type: greeting is produced in hello without a type; "
        "write greeting: <type>"
    )

    with pytest.raises(ProcedureError) as raised:
        parse_procedure(text)

    assert str(raised.value) == message


@pytest.mark.parametrize(
    "kind",
    [
        "string",
        "integer",
        "float",
        "number",
        "boolean",
        "list",
        "array",
        "object",
        "true_or_false",
        "choice",
        "score",
        "decision",
        "aggregation",
    ],
)
def test_produce_type_of_the_language_is_kept_as_written(kind: str) -> None:
    step = f'Task_Agent hello "Hi." {{\n  Produce greeting: {kind}\n  Next_Step end\n}}\n'
    text = f'Procedure p "P."\n{step}End "E." {{\n}}\n'

    assert parse_procedure(text).steps[0].produces[0].type == kind


@pytest.mark.parametrize(
    ("written", "found"),
    [
        ("STRING", "'STRING'"),
        ("String", "'String'"),
        ("text", "'text'"),
        ('"The greeting."', "a string"),
        ("\n  Next_Step end", "'Next_Step'"),
    ],
)
@pytest.mark.parametrize("opener", ['Start "In." {\n  ', 'Task_Agent a "A." {\n  Produce '])
def test_word_that_is_no_type_is_a_syntax_error(opener: str, written: str, found: str) -> None:
    text = f'Procedure p "P."\n{opener}greeting: {written}\n}}\n'
    message = f"procedure.aip:3: error syntax_error: expected a type after 'greeting:', got {found}"

    with pytest.raises(ProcedureError) as raised:
        parse_procedure(text)

    assert str(raised.value) == message


def test_question_type_in_capitals_is_a_syntax_error() -> None:
    text = 'Procedure p "P."\nDecide d "D." {\n  Answer_Questions {\n    tone: CHOICE [a, b]\n'
    message = "procedure.aip:4: error syntax_error: expected a type after 'tone:', got 'CHOICE'"

    with pytest.raises(ProcedureError) as raised:
        parse_procedure(text)

    assert str(raised.value) == message


def test_word_outside_any_step_is_a_syntax_error() -> None:
    text = SOURCE.replace('End "The summary."', 'Bogus_Keyword hello\n\nEnd "The summary."')
    message = "procedure.aip:14: error syntax_error: expected a step, a loop or a named string"
    with pytest.raises(ProcedureError, match=f"{message}, got 'Bogus_Keyword'"):
        parse_procedure(text)


def test_step_followed_by_another_block_is_unclosed() -> None:
    text = SOURCE.replace("  Next_Step summarise\n}", "  Next_Step summarise", 1)
    with pytest.raises(ProcedureError, match="unclosed_step: start"):
        parse_procedure(text)


def test_step_open_at_end_of_file_is_unclosed() -> None:
    with pytest.raises(ProcedureError, match="unclosed_step: end"):
        parse_procedure(SOURCE.rstrip().removesuffix("}"))


EXTENDED = '''Procedure ext
  "Multi-line header."
  Requires python 3.10

# a comment
ask_prompt = """Ask about
{text}"""
alias = "The reference."

Start "Input." {
  text: string "The text."
  Next_Step ask
}

Task_Agent With ask ask_prompt {
  Read text
  Prompt assets/ask.md
  Use assets/a.json, references/r.md alias
  Produce tone: choice [angry, calm] "The tone."
  Next_Step end
}

End "Done." {
  Read tone
}
'''


def test_variable_is_the_instruction_of_a_step() -> None:
    assert parse_procedure(EXTENDED).step("ask").instruction == "Ask about\n{text}"


def test_use_lists_the_first_word_of_each_item() -> None:
    assert parse_procedure(EXTENDED).step("ask").uses == ("assets/a.json", "references/r.md")


def test_prompt_file_is_read_from_the_prompt_line() -> None:
    assert parse_procedure(EXTENDED).step("ask").prompt_file == "assets/ask.md"


def test_procedure_name_is_read() -> None:
    assert parse_procedure(SOURCE).name == "summary"


def test_steps_keep_declaration_order_and_kinds() -> None:
    steps = parse_procedure(SOURCE).steps
    assert [(step.name, step.kind) for step in steps] == [
        ("start", "start"),
        ("summarise", "agent"),
        ("end", "end"),
    ]


@pytest.mark.parametrize("position", [0, 1, 2])
def test_start_comes_first_wherever_it_is_written(position: int) -> None:
    blocks = ["End {\n}\n", "Task_Agent work {\n  Next_Step end\n}\n"]
    blocks.insert(position, "Start {\n  Next_Step work\n}\n")
    steps = parse_procedure('Procedure p "d"\n' + "".join(blocks)).steps
    others = [name for name in ("end", "work", "start") if name != "start"]
    assert [step.name for step in steps] == ["start", *others]


def test_start_fields_are_the_inputs() -> None:
    start = parse_procedure(SOURCE).step("start")
    assert [(item.name, item.type) for item in start.produces] == [("text", "string")]


def test_choice_labels_are_read() -> None:
    field = parse_procedure(SOURCE).step("summarise").produces[0]
    assert field.labels == ("angry", "calm")


def test_reads_and_next_step_are_read() -> None:
    step = parse_procedure(SOURCE).step("summarise")
    assert (step.reads, step.next_step) == (("text",), "end")


def test_unknown_step_lookup_is_an_error() -> None:
    with pytest.raises(ProcedureError, match="unknown_step"):
        parse_procedure(SOURCE).step("nope")


def test_short_aliases_are_accepted() -> None:
    text = (
        'Procedure p "x"\nStart "i" {\n  Next hello\n}\n'
        'Task hello "Say hi." {\n  Reads name\n  Produce greeting: string "g"\n'
        '  Next end\n}\nEnd "e" {\n}\n'
    )
    step = parse_procedure(text).step("hello")
    assert (step.kind, step.reads, step.next_step) == ("agent", ("name",), "end")


@pytest.mark.parametrize("keyword", ["Run", "RUN", "run", "Script", "SCRIPT", "script"])
def test_run_and_script_name_the_script_of_an_execute(keyword: str) -> None:
    text = (
        'Procedure p "x"\nStart "i" {\n  Next_Step s\n}\n'
        f'Execute s "d" {{\n  {keyword} scripts/s.py\n  Next_Step end\n}}\nEnd "e" {{\n}}\n'
    )
    assert parse_procedure(text).step("s").script == "scripts/s.py"


@pytest.mark.parametrize("keyword", ["Run", "script", "run_script"])
def test_a_script_clause_without_a_path_names_run_script(keyword: str) -> None:
    text = f'Procedure p "x"\nExecute s "d" {{\n  {keyword} }}\nEnd "e" {{\n}}\n'
    with pytest.raises(ProcedureError, match="expected a path after 'Run_Script', got '}'"):
        parse_procedure(text)


_PATH_CLAUSES = [
    ("Execute", "Run_Script", "Run_Script"),
    ("Execute", "run", "Run_Script"),
    ("Execute", "SCRIPT", "Run_Script"),
    ("Task_Agent", "Prompt", "Prompt"),
    ("Task_Agent", "template", "Prompt"),
]


@pytest.mark.parametrize("word", ["Produce", "produce", "NEXT_STEP", "return", "Use", "End"])
@pytest.mark.parametrize(("kind", "keyword", "name"), _PATH_CLAUSES)
def test_a_keyword_in_any_case_is_not_the_path_of_a_clause(
    kind: str, keyword: str, name: str, word: str
) -> None:
    text = f'Procedure p "x"\n{kind} s "d" {{\n  {keyword}\n  {word} end\n}}\nEnd "e" {{\n}}\n'
    with pytest.raises(ProcedureError) as raised:
        parse_procedure(text)
    assert str(raised.value) == (
        f"procedure.aip:3: error syntax_error: expected a path after '{name}', got '{word}'"
    )


def test_a_word_that_is_no_keyword_is_the_path_of_a_script() -> None:
    text = (
        'Procedure p "x"\nStart "i" {\n  Next_Step s\n}\n'
        'Execute s "d" {\n  Run_Script scripts/run\n  Next_Step end\n}\nEnd "e" {\n}\n'
    )
    assert parse_procedure(text).step("s").script == "scripts/run"


@pytest.mark.parametrize("keyword", ["Return", "OUTPUT", "produces"])
def test_aggregate_produce_aliases_name_the_produced_key(keyword: str) -> None:
    text = (
        'Procedure p "x"\nStart "i" {\n  Next s\n}\n'
        'aggregate s "d" {\n  Read tone\n  AGGREGATIONS {\n'
        "    calm: all tone == calm w/ Prob 0.7\n  }\n"
        f'  {keyword} summary\n  Next_Step end\n}}\nEnd "e" {{\n}}\n'
    )
    step = parse_procedure(text).step("s")
    assert (step.kind, step.produces[0].name, step.aggregations[0].bar) == (
        "aggregate",
        "summary",
        0.7,
    )


def test_missing_header_is_refused() -> None:
    with pytest.raises(ProcedureError, match="syntax_error"):
        parse_procedure("Start {\n}\n")


def test_missing_end_is_refused() -> None:
    with pytest.raises(ProcedureError, match="missing_end"):
        parse_procedure('Procedure p "x"\nStart "i" {\n}\n')


def test_next_step_to_nowhere_is_refused() -> None:
    text = 'Procedure p "x"\nStart "i" {\n  Next_Step nowhere\n}\nEnd "e" {\n}\n'
    with pytest.raises(ProcedureError, match="unknown_step"):
        parse_procedure(text)


def test_next_step_to_nowhere_reports_its_line() -> None:
    text = 'Procedure p "x"\nStart "i" {\n  Next_Step nowhere\n}\nEnd "e" {\n}\n'
    with pytest.raises(ProcedureError, match=r"procedure\.aip:3: error unknown_step: nowhere"):
        parse_procedure(text)


_AFTER_FIX = "    Continue\n  }\n"


def _route_after_fix(line: str) -> str:
    """LOOP_SOURCE's last body step followed by a Route whose first line is line 17."""
    return f"{_AFTER_FIX}  Route r {{\n    {line}\n  }}\n"


@pytest.mark.parametrize(
    ("original", "replacement", "line"),
    [
        ("    Next_Step fix\n", "    Next_Step start\n", 10),
        ("  Next_Step end\n}\n", "  Next_Step start\n}\n", 16),
        (_AFTER_FIX, _route_after_fix("ok -> start"), 17),
        (_AFTER_FIX, _route_after_fix("Confidence_Below 0.5 -> start"), 17),
    ],
    ids=["next_step", "loop_exit", "branch", "confidence_below"],
)
def test_no_flow_goes_to_start(original: str, replacement: str, line: int) -> None:
    message = (
        rf"procedure\.aip:{line}: error unknown_step: "
        "start is the Start step, and no flow goes to it"
    )

    with pytest.raises(ProcedureError, match=message):
        parse_procedure(LOOP_SOURCE.replace(original, replacement))


@pytest.mark.parametrize(
    ("original", "replacement", "line"),
    [
        ("  Next_Step end\n}\n", "  Next_Step nowhere\n}\n", 16),
        (_AFTER_FIX, _route_after_fix("ok -> nowhere"), 17),
        (_AFTER_FIX, _route_after_fix("Confidence_Below 0.5 -> nowhere"), 17),
    ],
    ids=["loop_exit", "branch", "confidence_below"],
)
def test_unknown_target_reports_its_line(original: str, replacement: str, line: int) -> None:
    message = rf"procedure\.aip:{line}: error unknown_step: nowhere"

    with pytest.raises(ProcedureError, match=message):
        parse_procedure(LOOP_SOURCE.replace(original, replacement))


def test_string_after_a_loop_name_is_a_syntax_error() -> None:
    with pytest.raises(ProcedureError, match="after 'Loop again', got a string"):
        parse_procedure('Procedure p "x"\nLoop again "x" {\n}\n')


LOOP_SOURCE = """Procedure p "x"
Start "i" {
  d: string "d"
  Next_Step again
}
Loop again Until ok, At_Most 3, Else_Fail {
  Execute check "c" {
    Run_Script scripts/c.py
    Produce ok: true_or_false "ok"
    Next_Step fix
  }
  Task_Agent fix "f" {
    Produce d: string "d"
    Continue
  }
  Next_Step end
}
End "e" {
}
"""


def test_loop_steps_are_counted_and_the_loop_is_not() -> None:
    assert [step.name for step in parse_procedure(LOOP_SOURCE).steps] == [
        "start",
        "check",
        "fix",
        "end",
    ]


def test_reference_to_a_loop_points_at_the_loop_node() -> None:
    assert parse_procedure(LOOP_SOURCE).step("start").next_step == "again"


def test_loop_node_holds_its_body_and_exit() -> None:
    loop = parse_procedure(LOOP_SOURCE).find_loop("again")
    assert loop is not None
    assert (loop.steps, loop.exit, loop.at_most) == (("check", "fix"), "end", 3)


def test_continue_step_is_marked_and_belongs_to_its_loop() -> None:
    fix = parse_procedure(LOOP_SOURCE).step("fix")
    assert (fix.continues, fix.loop) == (True, "again")


def test_continue_outside_a_loop_is_reported_on_its_own_line() -> None:
    text = 'Procedure p "d."\n\nTask_Agent a "A." {\n  Continue\n}\n'
    with pytest.raises(ProcedureError) as caught:
        parse_procedure(text)
    assert str(caught.value) == (
        "procedure.aip:4: error continue_outside_loop: Continue in step a is outside a loop body"
    )


@pytest.mark.parametrize(
    ("header", "message"),
    [
        (
            "Loop again While ok",
            "syntax_error: expected 'Until', 'Over' or '<n> Times' after 'Loop again', got 'While'",
        ),
        (
            "loop again",
            "syntax_error: expected 'Until', 'Over' or '<n> Times' after 'Loop again', got '{'",
        ),
        (
            "For_Each again Until ok",
            "syntax_error: expected 'Over' after 'For again', got 'Until'",
        ),
        (
            "For again Over xs As x, At_Most 2, Shuffle",
            "syntax_error: expected 'At_Most' or 'Collect' after ',', got 'Shuffle'",
        ),
        (
            "Loop again Until ok, At_Most 3,",
            "syntax_error: expected 'At_Most', 'Else_Fail' or 'Else_Exit' after ',', got '{'",
        ),
        (
            "Loop again 3 Times, Until ok",
            "syntax_error: expected 'At_Most' after ',', got 'Until'",
        ),
        (
            "Loop again Over xs As x, Collect a Into b",
            "syntax_error: expected 'At_Most' after ',', got 'Collect'",
        ),
        (
            "For again Over xs As x At_Most 3",
            "syntax_error: expected ',' or '{' after 'x', got 'At_Most'",
        ),
        (
            "For again Over xs As x, At_Most 0",
            "missing_cap: For again has At_Most 0, and a cap is at least 1",
        ),
        (
            "Loop again Until ok, At_Most 0",
            "missing_cap: Loop again has At_Most 0, and a cap is at least 1",
        ),
    ],
)
def test_bad_loop_header_says_what_was_expected(header: str, message: str) -> None:
    with pytest.raises(ProcedureError) as caught:
        parse_procedure(TIMES_SOURCE.replace("{header}", f"{header} {{"))
    assert str(caught.value) == f"procedure.aip:7: error {message}"


def test_nested_loop_left_open_is_refused_at_the_end() -> None:
    header = "Loop again Until ok, At_Most 3, Else_Fail {"
    with pytest.raises(ProcedureError, match="end_in_loop"):
        parse_procedure(LOOP_SOURCE.replace("  Execute", f"  {header}\n  Execute", 1))


def test_unclosed_loop_is_refused() -> None:
    text = LOOP_SOURCE.replace('  Next_Step end\n}\nEnd "e" {\n}\n', "  Next_Step end\n")
    with pytest.raises(ProcedureError, match="unclosed_step: again"):
        parse_procedure(text)


def test_loop_without_exit_is_refused_on_its_header_line() -> None:
    text = LOOP_SOURCE.replace("  Next_Step end\n}\nEnd", "}\nEnd")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:6: error missing_loop_exit"):
        parse_procedure(text)


EXITLESS = (
    'Procedure p "P."\n\nStart "In." {\n  xs: list "Xs."\n  Next_Step again\n}\n\n'
    "{open}\n"
    '  Task_Agent fix "Fix." {\n    Continue\n  }\n'
    "{close}\n"
    'End "Done." {\n}\n'
)
EXIT_LINE = "the last line of its block is Next_Step <step>"
OR_CONTINUE = ", or Continue to end the pass of the loop around it"


@pytest.mark.parametrize(
    ("opening", "closing", "message"),
    [
        (
            "Loop again 2 Times {",
            "}",
            f"8: error missing_loop_exit: Loop again has no exit line: {EXIT_LINE}",
        ),
        (
            "For again Over xs As x, At_Most 2 {",
            "}",
            f"8: error missing_loop_exit: For again has no exit line: {EXIT_LINE}",
        ),
        (
            "Loop outer 2 Times {\nLoop again 2 Times {",
            "}\n  Next_Step end\n}",
            f"9: error missing_loop_exit: Loop again has no exit line: {EXIT_LINE}{OR_CONTINUE}",
        ),
        (
            "Loop outer 2 Times {\nFor again Over xs As x, At_Most 2 {",
            "}\n  Next_Step end\n}",
            f"9: error missing_loop_exit: For again has no exit line: {EXIT_LINE}{OR_CONTINUE}",
        ),
    ],
)
def test_missing_loop_exit_names_the_loop_and_what_its_exit_may_be(
    opening: str, closing: str, message: str
) -> None:
    text = EXITLESS.replace("{open}", opening).replace("{close}", closing)
    with pytest.raises(ProcedureError) as caught:
        parse_procedure(text)
    assert str(caught.value) == f"procedure.aip:{message}"


@pytest.mark.parametrize(
    ("opening", "word"),
    [
        ("Loop again 2 Times {", "Loop"),
        ("For again Over xs As x, At_Most 2 {", "For"),
    ],
)
@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("  Next_Step end\n", "8: error empty_loop: {word} again has no steps"),
        (
            '  End "Done." {\n  }\n  Next_Step end\n',
            "9: error end_in_loop: End is inside {word} again",
        ),
        (
            '  Task_Agent fix "Fix." {\n    Continue\n  }\n  Continue\n',
            "12: error continue_outside_loop: "
            "Continue ends {word} again, which is not inside another loop",
        ),
    ],
)
def test_a_loop_diagnostic_names_the_loop_by_its_word(
    opening: str, word: str, body: str, message: str
) -> None:
    start = 'Procedure p "P."\n\nStart "In." {\n  xs: list "Xs."\n  Next_Step again\n}\n\n'
    with pytest.raises(ProcedureError) as caught:
        parse_procedure(f"{start}{opening}\n{body}}}\n")
    assert str(caught.value) == f"procedure.aip:{message.format(word=word)}"


def test_word_between_loop_steps_is_a_syntax_error() -> None:
    text = LOOP_SOURCE.replace("  Task_Agent", "  bogus\n  Task_Agent")
    message = "syntax_error: expected a step, a loop or the loop's exit, got 'bogus'"
    with pytest.raises(ProcedureError, match=message):
        parse_procedure(text)


def test_continue_outside_a_loop_is_refused() -> None:
    text = SOURCE.replace("  Next_Step end\n", "  Continue\n")
    with pytest.raises(ProcedureError, match="error continue_outside_loop"):
        parse_procedure(text)


def test_loop_exit_to_nowhere_is_refused() -> None:
    with pytest.raises(ProcedureError, match="unknown_step: nowhere"):
        parse_procedure(
            LOOP_SOURCE.replace("  Next_Step end\n}\nEnd", "  Next_Step nowhere\n}\nEnd")
        )


def test_unknown_keyword_is_a_syntax_error() -> None:
    with pytest.raises(ProcedureError, match=r"2: error syntax_error: .* got 'Bogus'"):
        parse_procedure('Procedure p "x"\nBogus thing "x" {\n}\n')


def test_unknown_word_in_a_block_is_a_syntax_error() -> None:
    message = "3: error syntax_error: expected a clause or '}', got 'what'"
    with pytest.raises(ProcedureError, match=message):
        parse_procedure('Procedure p "x"\nStart "i" {\n  what is this\n}\n')


def test_config_reads_checks_and_attempts() -> None:
    config = parse_config('[steps.summarise]\nchecks = ["scripts/short.py"]\nmax_attempts = 3\n')
    step = config.for_step("summarise")
    assert (step.checks, step.max_attempts) == (("scripts/short.py",), 3)


def test_config_for_a_step_without_settings_is_empty() -> None:
    step = parse_config("").for_step("summarise")
    assert (step.checks, step.max_attempts) == ((), None)


def test_config_with_bad_checks_is_refused() -> None:
    with pytest.raises(ProcedureError, match="invalid_config"):
        parse_config("[steps.a]\nchecks = 3\n")


def test_config_with_a_judge_that_is_not_a_string_is_refused() -> None:
    with pytest.raises(ProcedureError, match="judge"):
        parse_config('[steps.a]\njudge = ["not", "a", "string"]\n')


def test_config_with_a_judge_with_an_unclosed_quote_is_refused() -> None:
    with pytest.raises(ProcedureError, match="judge"):
        parse_config('[steps.a]\njudge = "python \'x"\n')


def test_config_keeps_a_valid_judge_command() -> None:
    step = parse_config('[steps.a]\njudge = "python judge.py"\n').for_step("a")
    assert step.judge == "python judge.py"


def test_config_with_a_steps_value_that_is_not_a_table_is_refused() -> None:
    with pytest.raises(ProcedureError, match="steps"):
        parse_config("steps = 3\n")


def test_config_with_a_step_that_is_not_a_table_is_refused() -> None:
    with pytest.raises(ProcedureError, match="steps"):
        parse_config("[steps]\na = 3\n")


@pytest.mark.parametrize(
    "text",
    [
        'decision_model = "d3"\n',
        'decision_model = {url = "u"}\n',
        'decision_model = {url = "u", model = ""}\n',
        'decision_model = {url = "u", model = "m", extra = "x"}\n',
    ],
)
def test_config_with_a_malformed_decision_model_is_refused(text: str) -> None:
    with pytest.raises(ProcedureError, match="invalid_config: decision_model"):
        parse_config(text)


def test_config_with_a_valid_decision_model_is_accepted() -> None:
    parse_config('decision_model = {url = "http://x", model = "m"}\n')


def test_config_with_invalid_toml_is_refused() -> None:
    with pytest.raises(ProcedureError, match=r"aipr\.toml: error syntax_error"):
        parse_config("[steps")


@pytest.mark.parametrize("judge", ['""', '"   "'])
def test_config_with_an_empty_judge_is_refused(judge: str) -> None:
    with pytest.raises(ProcedureError, match="invalid_config: judge must not be empty"):
        parse_config(f"[steps.draft]\njudge = {judge}\n")


@pytest.mark.parametrize("value", ['"2"', "2.5", "0", "-1", "true"])
def test_config_with_max_attempts_that_is_not_a_positive_whole_number_is_refused(
    value: str,
) -> None:
    with pytest.raises(ProcedureError, match="invalid_config: max_attempts"):
        parse_config(f"[steps.draft]\nmax_attempts = {value}\n")


def test_config_with_criteria_that_is_not_a_text_is_refused() -> None:
    with pytest.raises(ProcedureError, match="invalid_config: criteria must be a text"):
        parse_config("[steps.draft]\ncriteria = 3\n")


def test_config_with_criteria_and_no_judge_is_refused() -> None:
    with pytest.raises(ProcedureError, match="invalid_config: draft has criteria and no judge"):
        parse_config('[steps.draft]\ncriteria = "Short."\n')


def test_config_with_empty_criteria_needs_no_judge() -> None:
    config = parse_config('[steps.draft]\ncriteria = ""\n')
    assert config.for_step("draft").criteria == ""


def test_config_with_a_judge_needs_no_criteria() -> None:
    config = parse_config('[steps.draft]\njudge = "j"\n')
    assert config.for_step("draft").judge == "j"
