"""A run cut right after Start: its inputs were read, and are not judged as inputs again."""

from pathlib import Path

import pytest

from aipr import api
from tests.unit.test_pause_answering import PausingStore, _ports

PROCEDURE = """\
Procedure note "Write a note."

Start "Input." {
  tone: choice [angry, calm] "The tone."
  urgent: true_or_false "Whether it is urgent."
  Next_Step write
}

Task_Agent write "Write." {
  Read tone, urgent
  Produce note: string "A note."
  Next_Step end
}

End "Output." {
  Read note
}
"""


class CutOnce:
    """An agent whose process dies at the first question."""

    def __init__(self) -> None:
        self.asked = 0

    def ask(self, _request: api.AgentRequest) -> api.AgentReply:
        self.asked += 1
        if self.asked == 1:
            raise RuntimeError("killed")
        return api.AgentReply(text='{"note": "ok"}')


def test_a_run_cut_after_start_goes_on_with_the_answers_it_was_given(tmp_path: Path) -> None:
    (tmp_path / "procedure.aip").write_text(PROCEDURE, encoding="utf-8")
    loaded, store, options = api.load(tmp_path), PausingStore(), api.RunOptions(run_id="r1")
    ports = api.RunPorts(
        agent=CutOnce(), scripts=_ports(store).scripts, store=store, clock=_ports(store).clock
    )
    with pytest.raises(RuntimeError):
        api.run(loaded, {"tone": "calm", "urgent": True}, ports, options)

    done = api.resume(loaded, store.runs["r1"], ports, options, interrupted=True)

    assert (done.status, done.result) == ("done", {"note": "ok"})
