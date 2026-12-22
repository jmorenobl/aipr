"""The version of a run: which bundle and which aipr.toml it ran with (pure, no I/O)."""

from collections.abc import Mapping
from dataclasses import dataclass

from aipr.runs.record import bundle_id, sha256_hex


@dataclass(frozen=True)
class RunVersion:
    """The ids a run file carries: the bundle, and aipr.toml apart (None: the folder has none)."""

    bundle_id: str
    config_id: str | None


def config_id(config: bytes | None) -> str | None:
    """The sha256 of the bytes of aipr.toml, or None when there is no aipr.toml."""
    return None if config is None else sha256_hex(config)


def run_version(source: bytes, files: Mapping[str, bytes], config: bytes | None) -> RunVersion:
    """The version of a run from what was read of its folder."""
    return RunVersion(bundle_id(source, files), config_id(config))
