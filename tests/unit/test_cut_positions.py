"""Run files whose position says that a step ended when it cannot have: refused, never followed."""

from copy import deepcopy
from pathlib import Path

import pytest

from aipr import api
from aipr.errors import UsageError
from tests.unit.registries import StoppedClock
from tests.unit.test_pause_answering import PausingStore, Scripts, _folder

OPTIONS = api.RunOptions(run_id="r1", record_times=False)


def _ports(store: api.RunStore) -> api.RunPorts:
    return api.RunPorts(agent=None, scripts=Scripts(), store=store, clock=StoppedClock())


def _stopped_file(
    loaded: api.LoadedProcedure, status: str, step: str, after: str
) -> api.JsonObject:
    store = PausingStore()
    api.run(loaded, {"text": "Hi"}, _ports(store), OPTIONS)
    run_file = deepcopy(store.saves[-1])
    run_file.pop("pause")
    run_file["status"] = status
    run_file["position"] = {"step": step, "exited": [], "loops": [], "next": after}
    return run_file


@pytest.mark.parametrize(
    ("status", "step", "after"),
    [
        ("running", "end", ""),
        ("running", "start", ""),
        ("running", "start", "end"),
        ("failed", "start", "write"),
        ("cancelled", "start", "write"),
    ],
)
def test_a_step_that_cannot_have_ended_so_is_refused(
    tmp_path: Path, status: str, step: str, after: str
) -> None:
    loaded, store = _folder(tmp_path, ""), PausingStore()
    run_file = _stopped_file(loaded, status, step, after)

    with pytest.raises(UsageError, match="does not say where it stopped"):
        api.resume(loaded, run_file, _ports(store), OPTIONS, interrupted=True)

    assert store.saves == []
