"""The ids that name the version of a run, with no I/O."""

import hashlib

from aipr.runs.record import bundle_id
from aipr.runs.version import RunVersion, config_id, run_version
from aipr.views.trace import version_fields, version_lines

BUNDLE = "b" * 64
CONFIG = "c" * 64


def test_config_id_is_the_sha256_of_the_bytes() -> None:
    assert config_id(b"a = 1\n") == hashlib.sha256(b"a = 1\n").hexdigest()


def test_config_id_is_none_without_a_config() -> None:
    assert config_id(None) is None


def test_empty_config_still_has_an_id() -> None:
    assert config_id(b"") == hashlib.sha256(b"").hexdigest()


def test_run_version_uses_the_bundle_id_of_the_record() -> None:
    files = {"assets/a.txt": b"a"}
    version = run_version(b"source", files, b"cfg")
    assert version == RunVersion(bundle_id(b"source", files), config_id(b"cfg"))


def test_config_does_not_change_the_bundle_id() -> None:
    assert run_version(b"s", {}, b"x").bundle_id == run_version(b"s", {}, None).bundle_id


def test_version_lines_name_the_bundle_then_the_config() -> None:
    assert version_lines({"bundle_id": BUNDLE, "config_id": CONFIG}) == [
        f"bundle {BUNDLE}",
        f"config {CONFIG}",
    ]


def test_version_lines_skip_a_null_config() -> None:
    assert version_lines({"bundle_id": BUNDLE, "config_id": None}) == [f"bundle {BUNDLE}"]


def test_version_lines_are_empty_for_a_run_file_without_ids() -> None:
    assert version_lines({"trace": []}) == []


def test_version_fields_copy_both_ids_as_the_run_file_has_them() -> None:
    record = {"bundle_id": BUNDLE, "config_id": None, "state": {}}
    assert version_fields(record) == {"bundle_id": BUNDLE, "config_id": None}


def test_version_fields_are_empty_for_a_run_file_without_ids() -> None:
    assert version_fields({"trace": []}) == {}
