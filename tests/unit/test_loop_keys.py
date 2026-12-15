"""Unit tests of the loop keys: what a body step may read and what the keys hold."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from aipr.errors import ProcedureError
from aipr.loop_keys import body_keys, exit_marks, keys_behind, loop_view, name_problem
from aipr.model import Field, JsonObject, Loop, LoopPass, Procedure, Question, Step
from aipr.validator import (
    validate_loop_until,
    validate_reads,
    validate_reads_available,
    validate_route_plain_reads,
)

INNER_STEP = Step("improve", "agent", loop="inner")
OUTER_STEP = Step("note", "agent", loop="outer")
AFTER = Step("publish", "agent")
NESTED = Procedure(
    "p",
    (INNER_STEP, OUTER_STEP, AFTER),
    (
        Loop("outer", "", 2, False, ("improve", "note"), "publish", 9, 1, "times"),
        Loop("inner", "", 2, False, ("improve",), "note", 5, 2, "times"),
    ),
)


@pytest.mark.parametrize(
    ("step", "keys"),
    [
        (INNER_STEP, {"index", "outer", "outer.index", "inner", "inner.index"}),
        (OUTER_STEP, {"index", "outer", "outer.index"}),
        (AFTER, set[str]()),
    ],
    ids=["nested body", "outer body", "outside"],
)
def test_body_keys_are_those_of_every_loop_around(step: Step, keys: set[str]) -> None:
    assert body_keys(NESTED, step) == keys


def reading(key: str, at: str) -> Procedure:
    """A two-pass loop between `first` and `last`, with the step `at` reading `key`."""

    def step(name: str, kind: str = "agent", **fields: str) -> Step:
        reads = (key,) if name == at else ()
        return Step(name, kind, reads=reads, reads_line=7, **fields)

    steps = (
        step("first", next_step="polish"),
        step("improve", loop="polish", next_step="@continue"),
        step("last", next_step="end"),
        step("end", "end"),
    )
    loop = Loop("polish", "", 2, False, ("improve",), "last", 3, 4, "times")
    body = replace(steps[1], next_step="", continues=True)
    return Procedure("p", (steps[0], body, *steps[2:]), (loop,))


@pytest.mark.parametrize(
    ("form", "word", "path"),
    [
        ("times", "Loop", "polish.iterations"),
        ("times", "Loop", "polish.count"),
        ("for", "For", "polish.iterations"),
    ],
    ids=["count", "no such field", "for"],
)
def test_other_field_read_in_the_body_is_unknown_field(form: str, word: str, path: str) -> None:
    procedure = reading(path, "improve")
    looped = replace(procedure, loops=(replace(procedure.loops[0], form=form),))
    message = (
        f"procedure.aip:7: error unknown_field: {path}: polish is the key of {word} polish, "
        "which has only index inside its body"
    )
    with pytest.raises(ProcedureError, match=message):
        validate_reads(looped)


def test_outer_loop_count_read_in_an_inner_body_is_unknown_field() -> None:
    step = replace(INNER_STEP, reads=("outer.iterations",))
    with pytest.raises(ProcedureError, match=r"error unknown_field: outer\.iterations: "):
        validate_reads(replace(NESTED, steps=(step, OUTER_STEP, AFTER)))


@pytest.mark.parametrize("at", ["last", "end"])
@pytest.mark.parametrize(
    ("form", "word", "path"),
    [
        ("times", "Loop", "polish.index"),
        ("times", "Loop", "polish.count"),
        ("for", "For", "polish.index"),
    ],
    ids=["pass", "no such field", "for"],
)
def test_other_field_read_after_the_loop_is_unknown_field(
    form: str, word: str, path: str, at: str
) -> None:
    procedure = reading(path, at)
    looped = replace(procedure, loops=(replace(procedure.loops[0], form=form),))
    message = (
        f"procedure.aip:7: error unknown_field: {path}: polish is the key of {word} polish, "
        "which has only iterations after it exits"
    )
    with pytest.raises(ProcedureError, match=message):
        validate_reads(looped)


@pytest.mark.parametrize("key", ["index", "polish", "polish.index"])
def test_pass_key_is_readable_in_the_body(key: str) -> None:
    validate_reads(reading(key, "improve"))
    validate_reads_available(reading(key, "improve"))


def test_count_named_by_a_question_in_the_body_is_unknown_field() -> None:
    procedure = reading("draft", "nowhere")
    ask = Question("done", "true_or_false", instruction="Is {polish.iterations} enough?", line=9)
    judge = replace(procedure.steps[1], kind="decide", questions=(ask,))
    steps = (procedure.steps[0], judge, *procedure.steps[2:])
    with pytest.raises(ProcedureError, match=r"procedure\.aip:9: error unknown_field: "):
        validate_reads(replace(procedure, steps=steps))


@pytest.mark.parametrize("at", ["last", "end"])
@pytest.mark.parametrize("key", ["iterations", "polish", "polish.iterations"])
def test_exit_key_is_readable_after_the_loop(key: str, at: str) -> None:
    validate_reads(reading(key, at))
    validate_reads_available(reading(key, at))


@pytest.mark.parametrize("key", ["iterations", "polish", "polish.iterations"])
def test_exit_key_read_before_the_loop_is_unavailable_key(key: str) -> None:
    with pytest.raises(ProcedureError, match=f"error unavailable_key: {key} "):
        validate_reads_available(reading(key, "first"))


@pytest.mark.parametrize(
    ("key", "at", "why"),
    [
        (
            "polish.iterations",
            "first",
            "polish.iterations is read in first, where Loop polish is neither running nor behind "
            "on every path",
        ),
        (
            "polish.index",
            "first",
            "polish.index is read in first, where Loop polish is neither running nor behind "
            "on every path",
        ),
        ("index", "last", "index is read in last, which is in no loop body"),
        ("index", "end", "index is read in end, which is in no loop body"),
        ("iterations", "first", "iterations is read in first, but no loop has exited on every "),
    ],
    ids=["count before", "pass before", "bare index", "bare index in End", "bare count before"],
)
def test_loop_key_without_a_value_is_unavailable_key(key: str, at: str, why: str) -> None:
    procedure = reading(key, at)
    validate_reads(procedure)
    with pytest.raises(ProcedureError, match=f"procedure.aip:7: error unavailable_key: {why}"):
        validate_reads_available(procedure)


@pytest.mark.parametrize("key", ["iterations", "polish"])
def test_route_on_an_exit_key_is_condition_on_plain_value(key: str) -> None:
    route = Step("choose", "route", reads=(key,), reads_line=4)
    loop = Loop("polish", "", 2, False, ("improve",), "choose", 3, 4, "times")
    with pytest.raises(ProcedureError, match=f"error condition_on_plain_value: {key} "):
        validate_route_plain_reads(Procedure("p", (route,), (loop,)))


BEHIND = Loop("a", "", 2, False, ("x",), "y", 1, 1, "times")


@pytest.mark.parametrize(
    ("target", "keys"),
    [("y", {"iterations", "a", "a.iterations"}), ("x", set[str]())],
    ids=["leaving", "staying"],
)
def test_keys_behind_an_edge(target: str, keys: set[str]) -> None:
    procedure = Procedure("p", (), (BEHIND,))
    assert keys_behind(procedure, exit_marks(procedure.loops, target)) == keys


def test_bare_iterations_is_behind_when_each_path_left_a_different_loop() -> None:
    other = replace(BEHIND, name="b", steps=("z",))
    procedure = Procedure("p", (), (BEHIND, other))
    common = exit_marks((BEHIND,), "y") & exit_marks((other,), "y")
    assert keys_behind(procedure, common) == {"iterations"}


@pytest.mark.parametrize(
    ("passes", "exited", "view"),
    [
        ((), {}, {}),
        ((LoopPass("a", 1, 2),), {}, {"index": 0, "a": {"index": 0}}),
        (
            (LoopPass("a", 2, 2), LoopPass("b", 1, 2)),
            {},
            {"index": 0, "a": {"index": 1}, "b": {"index": 0}},
        ),
        ((), {"a": 0}, {"iterations": 0, "a": {"iterations": 0}}),
        (
            (),
            {"b": 3, "a": 1},
            {"iterations": 1, "a": {"iterations": 1}, "b": {"iterations": 3}},
        ),
    ],
    ids=["no loop", "one running", "nested", "no pass ran", "exit order"],
)
def test_loop_view(passes: Sequence[LoopPass], exited: dict[str, int], view: JsonObject) -> None:
    assert loop_view(passes, exited) == view


def watching(path: str) -> Procedure:
    """The nested loops, with `inner` an Until on `path`."""
    outer, inner = NESTED.loops
    until = replace(inner, form="until", until=path)
    return replace(NESTED, loops=(outer, until))


@pytest.mark.parametrize("path", ["index", "outer", "outer.index"])
def test_until_on_a_readable_loop_key_is_condition_on_plain_value(path: str) -> None:
    message = (
        f"procedure.aip:2: error condition_on_plain_value: {path} is the Until of Loop inner "
        "but it is a plain value"
    )
    with pytest.raises(ProcedureError, match=message):
        validate_loop_until(watching(path))


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("outer.iterations", "unknown_field: outer.iterations: outer is the key of Loop outer"),
        ("iterations", "unavailable_key: iterations is read in improve, but no loop has exited"),
    ],
    ids=["no such field", "not behind"],
)
def test_until_on_an_unreadable_loop_key_is_judged_as_a_read(path: str, message: str) -> None:
    with pytest.raises(ProcedureError, match=f"procedure.aip:2: error {message}"):
        validate_loop_until(watching(path))


@pytest.mark.parametrize("key", ["index", "outer", "outer.index"])
def test_route_on_a_loop_key_is_condition_on_plain_value(key: str) -> None:
    route = Step("choose", "route", reads=(key,), reads_line=4, loop="outer")
    loop = Loop("outer", "", 2, False, ("choose",), "end", 9, 1, "times")
    with pytest.raises(ProcedureError, match=f"error condition_on_plain_value: {key} "):
        validate_route_plain_reads(Procedure("p", (route,), (loop,)))


def named(loop: str = "polish", key: str = "draft", item: str = "", into: str = "") -> Procedure:
    step = Step("improve", "agent", produces=(Field(key, "string", line=9),))
    node = Loop(loop, "", 2, False, ("improve",), "end", 12, 8, "for", "notes", item, into=into)
    return Procedure("p", (step,), (node,))


@pytest.mark.parametrize(
    ("procedure", "problem"),
    [
        (named(loop="index"), "8: error reserved_key: index is the name of a loop"),
        (named(key="index"), "9: error reserved_key: index is produced in improve"),
        (named(item="iterations"), "8: error reserved_key: iterations is the item of For polish"),
        (named(into="index"), "8: error reserved_key: index is the Into list of For polish"),
        (named(key="polish"), "9: error duplicate_name: polish is produced in improve"),
        (named(item="polish"), "8: error duplicate_name: polish is the item of For polish"),
        (named(into="polish"), "8: error duplicate_name: polish is the Into list of For polish"),
    ],
    ids=[
        "loop",
        "produced",
        "item",
        "into",
        "produced like a loop",
        "item like a loop",
        "into like a loop",
    ],
)
def test_a_name_that_is_already_held_is_refused(procedure: Procedure, problem: str) -> None:
    assert name_problem(procedure).startswith(f"procedure.aip:{problem} but ")


def test_names_nobody_holds_are_accepted() -> None:
    assert name_problem(named(item="note", into="notes_done")) == ""
