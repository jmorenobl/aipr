import pytest

from aipr.errors import UsageError
from aipr.runs.run_ids import require_plain_run_id


@pytest.mark.parametrize("run_id", ["", "..", "a/b", "a\\b", "../case"])
def test_a_run_id_that_is_not_a_plain_name_is_refused(run_id: str) -> None:
    with pytest.raises(UsageError, match="it must be a plain name"):
        require_plain_run_id(run_id)


@pytest.mark.parametrize("run_id", ["case-1", "run.2", "a..b"])
def test_a_plain_run_id_is_accepted(run_id: str) -> None:
    require_plain_run_id(run_id)
