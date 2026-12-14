from aipr.model import Loop


def test_until_condition_is_written_in_canonical_form() -> None:
    loop = Loop(
        "revise",
        "tone",
        3,
        False,
        ("measure",),
        "end",
        1,
        1,
        "until",
        "",
        "",
        "",
        "",
        "==",
        "calm",
        "0.80",
    )

    assert loop.until_condition == "tone == calm With Probability_Above 0.80"


def test_until_condition_without_comparison_is_the_answer() -> None:
    loop = Loop("revise", "passed", 3, False, ("measure",), "end", 1, 1)

    assert loop.until_condition == "passed"
