"""What a run id may be."""

from aipr.errors import UsageError


def require_plain_run_id(run_id: str) -> None:
    """Refuse a run id that could name anything but one file in the runs folder."""
    if not run_id or run_id == ".." or "/" in run_id or "\\" in run_id:
        raise UsageError(f"invalid run id {run_id}: it must be a plain name")
