"""Unit tests of what every path carries past a Loop Until that may end at its head."""

import pytest

from aipr.language.parser import parse_procedure
from aipr.validation.availability import guaranteed_keys

_HEADER = 'Procedure p "P."\n\n'


def _agent(name: str, produces: str, then: str = "Continue") -> str:
    lines = [f'Produce {key}: {kind} "K."' for key, kind in _fields(produces)]
    body = "\n".join([*lines, then])
    return f'Task_Agent {name} "Work." {{\n{body}\n}}\n'


def _fields(produces: str) -> list[tuple[str, str]]:
    """`changes ready?` declares a string `changes` and a true_or_false `ready`."""
    return [
        (word.rstrip("?"), "true_or_false" if word.endswith("?") else "string")
        for word in produces.split()
    ]


def _start(inputs: str, first: str) -> str:
    lines = "".join(f'{key}: {kind} "K."\n' for key, kind in _fields(inputs))
    return f'Start "S." {{\n{lines}Next_Step {first}\n}}\n'


_END = 'End "E." {\n}\n'


def _until(name: str, answer: str, then: str, body: str) -> str:
    return f"Loop {name} Until {answer}, At_Most 3 {{\n{body}\n{then}\n}}\n"


def _body(prefix: str = "", written: str = "changes", answer: str = "ready?") -> str:
    """A body of two steps: one writes `written`, the other the answer."""
    first = _agent(f"{prefix}improve", written, f"Next_Step {prefix}check")
    return first + _agent(f"{prefix}check", answer)


_REPORT = _agent("report", "report", "Next_Step end")


def _keys(*blocks: str) -> dict[str, set[str]]:
    return guaranteed_keys(parse_procedure(_HEADER + "".join(blocks) + _END))


def _simple(inputs: str) -> dict[str, set[str]]:
    loop = _until("polish", "ready", "Next_Step report", _body())
    return _keys(_start(inputs, "polish"), loop, _REPORT)


def test_an_answer_from_start_leaves_out_what_only_the_body_writes() -> None:
    assert "changes" not in _simple("draft ready?")["report"]


def test_the_answer_is_there_after_the_loop() -> None:
    assert "ready" in _simple("draft ready?")["report"]


def test_the_head_exit_leaves_the_keys_from_before_the_loop() -> None:
    assert "draft" in _simple("draft ready?")["polish"]


def test_a_head_exit_counts_as_an_exit_of_the_loop() -> None:
    assert "exited polish" in _simple("draft ready?")["report"]


def test_a_loop_no_path_brings_the_answer_to_keeps_what_its_body_writes() -> None:
    assert "changes" in _simple("draft")["report"]


def _reviewed(review_writes: str) -> dict[str, set[str]]:
    route = 'Route by_review "R." {\nRead reviewed\ntrue -> review\nfalse -> polish\n}\n'
    loop = _until("polish", "ready", "Next_Step report", _body())
    review = _agent("review", review_writes, "Next_Step polish")
    return _keys(_start("reviewed?", "by_review"), route, review, loop, _REPORT)


def test_an_answer_from_one_arm_is_enough_to_end_at_the_head() -> None:
    assert "changes" not in _reviewed("ready?")["report"]


def test_a_key_every_path_with_the_answer_wrote_stays() -> None:
    assert "changes" in _reviewed("ready? changes")["report"]


def test_an_answer_from_a_decision_question_ends_the_loop_at_its_head() -> None:
    decide = (
        'Decide judge "J." {\nAnswer_Questions {\npolite: true_or_false "P?"\n}\n'
        "Produce verdict\nNext_Step polish\n}\n"
    )
    rejudge = (
        'Decide rejudge "J." {\nAnswer_Questions {\npolite: true_or_false "P?"\n}\n'
        "Produce verdict\nContinue\n}\n"
    )
    body = _agent("rewrite", "note", "Next_Step rejudge") + rejudge
    loop = _until("polish", "verdict.polite", "Next_Step report", body)

    keys = _keys(_start("reply", "judge"), decide, loop, _REPORT)

    assert "note" not in keys["report"]


def test_two_untils_in_a_row_chain_their_head_exits() -> None:
    first = _until("first", "complete", "Next_Step second", _body("a_", "summary", "complete?"))
    second = _until("second", "brief", "Next_Step report", _body("b_", "summary", "brief?"))

    keys = _keys(_start("complete? brief?", "first"), first, second, _REPORT)

    assert "summary" not in keys["report"]


def _for(name: str, then: str, body: str) -> str:
    return f"For {name} Over items As item, At_Most 5 {{\n{body}\n{then}\n}}\n"


def _loop(name: str, then: str, body: str) -> str:
    return f"Loop {name} 2 Times {{\n{body}\n{then}\n}}\n"


def _marked(around: str) -> dict[str, set[str]]:
    """A round that either accepts, writing the answer, or polishes until ready."""
    route = 'Route by_mark "R." {\nRead marked\ntrue -> accept\nfalse -> polish\n}\n'
    look = _agent("look", "marked?", "Next_Step by_mark")
    accept = _agent("accept", "ready?")
    polish = _until("polish", "ready", "Next_Step file", _body())
    body = look + route + accept + polish + _agent("file", "filed")
    return _keys(_start("items", "each"), around.replace("BODY", body))


def test_a_later_pass_of_a_loop_around_brings_the_answer_of_another_arm() -> None:
    keys = _marked(_loop("each", "Next_Step end", "BODY"))

    assert "changes" not in keys["file"]


def test_a_pass_of_a_for_brings_nothing_of_another_pass() -> None:
    keys = _marked(_for("each", "Next_Step end", "BODY"))

    assert "changes" in keys["file"]


def test_a_loop_that_is_the_whole_pass_of_a_for_still_brings_the_answer() -> None:
    keys = _marked(_for("every", "Next_Step end", _loop("each", "Continue", "BODY")))

    assert "changes" not in keys["file"]


def test_a_later_pass_brings_what_its_own_body_wrote_with_the_answer() -> None:
    polish = _until("polish", "ready", "Next_Step file", _body())
    rounds = _loop("each", "Next_Step end", polish + _agent("file", "filed"))

    keys = _keys(_start("items", "each"), rounds)

    assert "changes" in keys["file"]


def test_an_until_that_is_the_only_content_of_a_loop_may_end_every_pass_at_its_head() -> None:
    polish = _until("polish", "ready", "Continue", _body())
    rounds = _loop("rounds", "Next_Step report", polish)

    keys = _keys(_start("ready?", "rounds"), rounds, _REPORT)

    assert "changes" not in keys["report"]


@pytest.mark.parametrize(("inputs", "kept"), [("items ready?", False), ("items", True)])
def test_an_until_alone_in_a_loop_inside_a_for(inputs: str, kept: bool) -> None:
    polish = _until("polish", "ready", "Continue", _body())
    fold = _loop("rounds", "Next_Step log", polish) + _agent("log", "log")
    each = _for("each", "Next_Step end", fold)

    keys = _keys(_start(inputs, "each"), each)

    assert ("changes" in keys["log"]) is kept


def test_the_item_of_a_loop_two_levels_out_is_on_every_path() -> None:
    fix = _until("fix", "item.ready", "Next_Step log", _body("", "progress", "other?"))
    twice = _loop("twice", "Continue", fix + _agent("log", "note"))
    each = _for("each", "Next_Step end", twice)

    keys = _keys(_start("items", "each"), each)

    assert "progress" not in keys["log"]


def test_an_answer_a_pass_of_an_earlier_for_wrote_is_gone() -> None:
    look = _for("each", "Next_Step polish", _agent("look", "ready?"))
    polish = _until("polish", "ready", "Next_Step report", _body())

    keys = _keys(_start("items", "each"), look, polish, _REPORT)

    assert "changes" in keys["report"]
