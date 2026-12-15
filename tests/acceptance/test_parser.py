"""Acceptance tests of features/parser.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/parser.feature"


@scenario(
    FEATURE,
    "A Read, a Produce and a Next_Step that wrap onto the next line read as if written on one",
)
def test_par_001() -> None: ...


@scenario(
    FEATURE,
    "A description on the line after its name, and a brace on the line after the step header, "
    "are read as one header",
)
def test_par_002() -> None: ...


@scenario(
    FEATURE,
    "A whole step on one line, and two steps on one line, run as if laid out one clause per line",
)
def test_par_003() -> None: ...


@scenario(
    FEATURE,
    "The keys of a Read, the labels of a choice and the items of a Use continue on the line "
    "after their comma",
)
def test_par_004() -> None: ...


@scenario(
    FEATURE,
    "A Route written on one line, with a Confidence_Below that wraps, branches as if laid out "
    "one clause per line",
)
def test_par_005() -> None: ...


@scenario(
    FEATURE,
    "Questions and criteria of Answer_Questions written on one line or wrapped make the same "
    "request",
)
def test_par_006() -> None: ...


@scenario(
    FEATURE,
    "An Aggregations block on one line, with a probability bar that wraps, aggregates as if "
    "laid out one per line",
)
def test_par_007() -> None: ...


@scenario(
    FEATURE,
    "Loop headers and a loop's exit line that wrap, with the brace on a line of its own, loop "
    "as if written on one line",
)
def test_par_008() -> None: ...


@scenario(
    FEATURE,
    "A Requires whose interpreter and version sit on the lines below it is a Requires",
)
def test_par_009() -> None: ...


@scenario(
    FEATURE,
    "A comment may end any line, also inside a wrapped clause, and a # inside a string is text",
)
def test_par_010() -> None: ...


@scenario(
    FEATURE,
    "A key named like a clause keyword is still a key, also in a Read that wraps",
)
def test_par_045() -> None: ...


@scenario(
    FEATURE,
    "A wrapped Read of a key nothing produces is unknown_key at the line of the Read",
)
def test_par_011() -> None: ...


@scenario(
    FEATURE,
    "A wrapped Next_Step to a step that does not exist is unknown_step at the line of the "
    "Next_Step",
)
def test_par_012() -> None: ...


@scenario(FEATURE, "A diagnostic after a string that spans lines carries its own line")
def test_par_013() -> None: ...


@scenario(
    FEATURE,
    "Two steps on one line, the second going to a step that does not exist, is unknown_step at "
    "that line",
)
def test_par_014() -> None: ...


@scenario(FEATURE, "A diagnostic on a For header that wraps carries the line of the For")
def test_par_046() -> None: ...


@scenario(FEATURE, "A diagnostic on a Produce that wraps carries the line of the Produce")
def test_par_047() -> None: ...


@scenario(
    FEATURE,
    "A Use_When after a named string is a syntax_error that says it belongs in the header",
)
def test_par_027() -> None: ...


@scenario(
    FEATURE,
    "A Requires after a named string is only the syntax_error that says it belongs in the header",
)
def test_par_028() -> None: ...


@scenario(FEATURE, "A named string inside a step is a syntax_error at the line of its name")
def test_par_029() -> None: ...


@scenario(
    FEATURE,
    "A named string inside a loop body is a syntax_error at the line of its name",
)
def test_par_030() -> None: ...


@scenario(
    FEATURE,
    "The last string of the file left open is a syntax_error at the line of its opening quote",
)
def test_par_031() -> None: ...


@scenario(
    FEATURE,
    "A string that lacks its closing quote shifts the quotes after it, and the one diagnostic "
    "is at the last quote of the file",
)
def test_par_032() -> None: ...


@scenario(
    FEATURE,
    "A triple-quoted string left open is a syntax_error at the line of its opening quotes",
)
def test_par_033() -> None: ...


@scenario(FEATURE, "A Read that ends in a comma is a syntax_error at the line of the Read")
def test_par_034() -> None: ...


@scenario(
    FEATURE,
    "A word that opens no clause after the keys of a Read is a syntax_error at its own line",
)
def test_par_035() -> None: ...


@scenario(FEATURE, "A list of labels that ends in a comma is a syntax_error")
def test_par_036() -> None: ...


@scenario(FEATURE, "Two labels with no comma between them are a syntax_error")
def test_par_037() -> None: ...


@scenario(FEATURE, "A Use that ends in a comma is a syntax_error at the line of the Use")
def test_par_038() -> None: ...


@scenario(
    FEATURE,
    "A character that is not part of the language is a syntax_error at its line",
)
def test_par_039() -> None: ...


@scenario(FEATURE, "A second string after a description is a syntax_error")
def test_par_040() -> None: ...


@scenario(
    FEATURE,
    "A file that ends inside a Read, after a comma, is a syntax_error that expects a key, not "
    "an unclosed step",
)
def test_par_041() -> None: ...


@scenario(
    FEATURE,
    "A step left open and followed by another step on the same line is unclosed_step at that line",
)
def test_par_042() -> None: ...


@scenario(
    FEATURE,
    "A malformed line in an Aggregations block is a syntax_error that expects an aggregation",
)
def test_par_043() -> None: ...


@scenario(FEATURE, "A stray word between the header and the first step is a syntax_error")
def test_par_044() -> None: ...
