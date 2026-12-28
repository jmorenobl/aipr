"""What a run id may be."""

from aipr.errors import UsageError


def _names_no_file(run_id: str) -> bool:
    """Whether no file can be called so: a NUL, or text that UTF-8 cannot write."""
    try:
        return b"\0" in run_id.encode("utf-8")
    except UnicodeEncodeError:
        return True


def require_plain_run_id(run_id: object, kind: str = "run") -> None:
    """Refuse a run id that could name anything but one file in the runs folder.

    `kind` is what the id belongs to in the message: the id of a make is checked the same way.
    """
    if not isinstance(run_id, str):
        raise UsageError(f"invalid {kind} id {run_id}: it must be a plain name")
    if not run_id or run_id == ".." or "/" in run_id or "\\" in run_id:
        raise UsageError(f"invalid {kind} id {run_id}: it must be a plain name")
    if _names_no_file(run_id):
        raise UsageError(f"invalid {kind} id {run_id!a}: it must be a plain name")
