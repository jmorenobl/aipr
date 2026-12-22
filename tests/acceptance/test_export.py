"""Acceptance tests of features/export.feature: aipr.api.aip_record called in-process.

The ports of the library and the steps that run a procedure through it live in conftest.py.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pytest_bdd import parsers, scenario, then, when

from aipr import api

if TYPE_CHECKING:
    from tests.acceptance.conftest import Library

FEATURE = "../../features/export.feature"

CREATED = datetime(2026, 1, 2, 10, 0, tzinfo=UTC)
FINISHED = datetime(2026, 1, 2, 10, 5, tzinfo=UTC)
JSON_SCALAR = r'true|false|null|-?\d+(?:\.\d+)?|"[^"]*"'


@dataclass
class Exported:
    """What the last export came to: the folder as it was loaded, and the record it gave."""

    loaded: api.LoadedProcedure | None = None
    record: api.JsonObject | None = None


@pytest.fixture
def exported() -> Exported:
    return Exported()


@scenario(FEATURE, "A finished run is exported")
def test_exp_001() -> None: ...


@scenario(FEATURE, "A cancelled run is refused")
def test_exp_002() -> None: ...


@scenario(FEATURE, "A run of another version of the procedure is refused")
def test_exp_003() -> None: ...


@scenario(FEATURE, "A run that never finished is refused")
def test_exp_004() -> None: ...


@scenario(FEATURE, "The record says its times in UTC")
def test_exp_005() -> None: ...


@scenario(FEATURE, "A time with no zone is refused")
def test_exp_006() -> None: ...


@when(parsers.re(r'^I add the line "(?P<line>[^"]+)" to "(?P<path>[^"]+)"$'))
def _add_line(library: "Library", line: str, path: str) -> None:
    target = library.root / path
    text = target.read_text(encoding="utf-8")
    if text and not text.endswith("\n"):
        text += "\n"
    target.write_text(text + line + "\n", encoding="utf-8")


def _procedure_folder(root: Path) -> Path:
    folders = sorted(path for path in root.iterdir() if (path / "procedure.aip").is_file())
    assert len(folders) == 1, f"expected one procedure folder, found {folders!r}"
    return folders[0]


@when(parsers.re(r'^I export the run "(?P<run_id>[^"]+)" through the library$'))
def _export_plain(library: "Library", exported: Exported, run_id: str) -> None:
    _export(library, exported, run_id, CREATED, FINISHED)


@when(
    parsers.re(
        r'^I export the run "(?P<run_id>[^"]+)" through the library, '
        r'created at "(?P<created>[^"]+)" and finished at "(?P<finished>[^"]+)"$'
    )
)
def _export_at(
    library: "Library", exported: Exported, run_id: str, created: str, finished: str
) -> None:
    _export(
        library,
        exported,
        run_id,
        datetime.fromisoformat(created),
        datetime.fromisoformat(finished),
    )


def _export(
    library: "Library", exported: Exported, run_id: str, created: datetime, finished: datetime
) -> None:
    library.result = None
    library.error = None
    with library.lock:
        run_file = library.saved.get(run_id)
    assert run_file is not None, f"no run file was saved for {run_id}"
    folder = _procedure_folder(library.root)
    try:
        exported.loaded = api.load(folder)
        exported.record = api.aip_record(
            exported.loaded, run_file, workdir="/work", created=created, finished=finished
        )
    except NotImplementedError:
        raise
    except Exception as error:
        library.error = error


def _record_of(library: "Library", exported: Exported) -> api.JsonObject:
    assert library.error is None, f"the export raised {library.error!r}"
    assert exported.record is not None, "the export gave no record"
    return exported.record


def _value_at(record: api.JsonObject, path: str) -> object:
    value: object = record
    for key in path.split("."):
        assert isinstance(value, dict), f"no value at {path!r} in {record!r}"
        assert key in value, f"no value at {path!r} in {record!r}"
        value = value[key]
    return value


@then(parsers.re(rf'^the AIP record has "(?P<path>[^"]+)" with (?P<value>{JSON_SCALAR})$'))
def _record_has(library: "Library", exported: Exported, path: str, value: str) -> None:
    held = _value_at(_record_of(library, exported), path)
    expected = json.loads(value)
    assert type(held) is type(expected), held
    assert held == expected


@then("the AIP record has the bundle id of the loaded procedure")
def _record_has_bundle_id(library: "Library", exported: Exported) -> None:
    record = _record_of(library, exported)
    assert exported.loaded is not None, "no procedure was loaded"
    assert exported.loaded.bundle_id
    assert record.get("bundle_id") == exported.loaded.bundle_id
