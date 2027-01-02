"""What a For keeps of the passes that wait, and the pause it stops with."""

from aipr.execution.waiting import Waiting, as_waiting_pass, open_pass, pause_tasks, stop_for
from aipr.model import JsonObject
from aipr.runs.position import FinishedPass, OpenLoop, OtherPass, Position, WaitingPass

FOR = OpenLoop("each", 1, items=("a", "b", "c"), state={}, exited={})


def _waiting(number: int, step: str = "approve") -> Waiting:
    task: JsonObject = {"index": 0, "prompt": f"pass {number}"}
    loops = (open_pass(FOR, number, {}),)
    return Waiting(step, {"n": number}, {}, loops, ((step, task),))


def test_the_tasks_of_a_pause_are_those_at_its_step_counted_from_zero() -> None:
    elsewhere: JsonObject = {"index": 0, "prompt": "elsewhere"}
    here: JsonObject = {"index": 0, "prompt": "here"}
    later: JsonObject = {"index": 0, "prompt": "later"}
    waiting = Waiting(
        "approve", {}, {}, (), (("approve", here), ("write", elsewhere), ("approve", later))
    )
    assert [task["prompt"] for task in pause_tasks(waiting)] == ["here", "later"]
    assert [task["index"] for task in pause_tasks(waiting)] == [0, 1]


def test_a_pass_that_waits_keeps_what_is_inside_its_for() -> None:
    inner = OpenLoop("inner", 2)
    waiting = Waiting("work", {"x": 1}, {"early": 1}, (FOR, inner), ())
    assert as_waiting_pass(2, waiting, 0) == WaitingPass(
        2, {"x": 1}, Position("work", {"early": 1}, (inner,))
    )


def test_the_passes_of_a_for_are_collected_while_none_waits() -> None:
    others: dict[int, OtherPass] = {2: FinishedPass(2, "b"), 1: FinishedPass(1, "a")}
    assert open_pass(FOR, 3, others) == OpenLoop(
        "each", 3, items=("a", "b", "c"), state={}, exited={}, collected=("a", "b")
    )


def test_the_passes_of_a_for_are_kept_by_pass_when_one_waits() -> None:
    waiting_pass = WaitingPass(3, {}, Position("approve"))
    others: dict[int, OtherPass] = {3: waiting_pass, 1: FinishedPass(1, "a")}
    opened = open_pass(FOR, 2, others)
    assert opened.collected == ()
    assert opened.others == (FinishedPass(1, "a"), waiting_pass)


def test_a_for_stops_at_the_first_pass_that_waits_with_the_tasks_of_all_of_them() -> None:
    waited = {3: _waiting(3), 1: _waiting(1)}
    others: dict[int, OtherPass] = {
        1: as_waiting_pass(1, waited[1], 0),
        2: FinishedPass(2, "b"),
        3: as_waiting_pass(3, waited[3], 0),
    }
    stopped = stop_for(FOR, (), others, waited)
    assert stopped.state == {"n": 1}
    assert [task["prompt"] for task in pause_tasks(stopped)] == ["pass 1", "pass 3"]
    (opened,) = stopped.loops
    assert opened.number == 1
    assert [each.number for each in opened.others] == [2, 3]


def test_a_for_whose_later_passes_ended_keeps_them_by_pass_though_no_other_waits() -> None:
    opened = open_pass(OpenLoop("each", 1, ("a", "b")), 1, {2: FinishedPass(2, "done")})

    assert (opened.collected, opened.others) == ((), (FinishedPass(2, "done"),))
