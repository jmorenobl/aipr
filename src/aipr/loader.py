"""Loading and validating a procedure folder (reads files, nothing else)."""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from aipr.errors import ProcedureError, UsageError, config_diagnostic, folder_diagnostic
from aipr.lexer import syntax_error
from aipr.model import Config, Procedure, Step
from aipr.parser import config_syntax_error, parse_config, parse_procedure
from aipr.record import is_bundled
from aipr.resources import (
    ABSENT,
    NOT_TEXT,
    OUTSIDE,
    RESOURCE_DIRECTORIES,
    is_asset,
    is_inside,
    resources_of,
)
from aipr.structure import validate_structure
from aipr.text import decode_text, not_text_reason
from aipr.validation import PROCEDURE_CHECKS
from aipr.validation.config import validate_config, validate_safe_checks
from aipr.version import RunVersion, run_version


@dataclass(frozen=True)
class LoadedFolder:
    """A valid procedure folder and the bytes it was parsed from."""

    procedure: Procedure
    config: Config
    source: bytes
    config_source: bytes | None
    """The bytes of aipr.toml, or None when the folder has none."""
    resources: Mapping[str, bytes]
    """The prompt files and assets the steps name, by normalised relative path."""


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise folder_diagnostic(f"missing_file: {path}") from error


def _read_config_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise config_diagnostic("missing_file: aipr.toml cannot be read") from error


def _source_text(data: bytes, refuse: Callable[[int, str], ProcedureError]) -> str:
    """The text of procedure.aip or aipr.toml; `refuse` gets the line of a byte that is not text."""
    try:
        return decode_text(data)
    except UnicodeDecodeError as error:
        line = decode_text(data[: error.start]).count("\n") + 1
        raise refuse(line, not_text_reason(data, error)) from error


def _read_resources(folder: Path, procedure: Procedure) -> tuple[dict[str, str], dict[str, bytes]]:
    """The prompt files and assets, each read once: texts by path as written, bytes by file."""
    texts: dict[str, str] = {}
    files: dict[str, bytes] = {}
    for resource in resources_of(procedure):
        if resource.is_read_as_text and resource.path not in texts:
            name = str(PurePosixPath(resource.path))
            if name not in files:
                files[name] = _read_bytes(folder / resource.path)
            try:
                texts[resource.path] = decode_text(files[name])
            except UnicodeDecodeError as error:
                diagnostic = resource.diagnostic(NOT_TEXT, code="unsupported")
                raise ProcedureError(diagnostic) from error
    return texts, files


def _attach_files(step: Step, texts: Mapping[str, str]) -> Step:
    """Give a step its files: assets for scripts, the prompt file for the agent."""
    assets = tuple((Path(path).stem, texts[path]) for path in step.uses if is_asset(path))
    instruction = texts[step.prompt_file] if step.prompt_file else step.instruction
    return replace(step, assets=assets, instruction=instruction)


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:  # a name too long to look up is not a file either
        return False


def _require_resources(folder: Path, procedure: Procedure) -> None:
    """Refuse the first path that is outside the resource directories or names no file."""
    for resource in resources_of(procedure):
        if not is_inside(resource.path):
            raise ProcedureError(resource.diagnostic(OUTSIDE))
        if not _is_file(folder / resource.path):
            raise ProcedureError(resource.diagnostic(ABSENT))


def _require_checks(folder: Path, config: Config) -> None:
    """Refuse a check script that is not in the procedure folder."""
    for _, settings in config.steps:
        for check in settings.checks:
            if not _is_file(folder / check):
                raise folder_diagnostic(f"missing_file: {check} is not in the procedure folder")


def read_folder(folder: Path) -> LoadedFolder:
    """Parse and validate procedure.aip and the optional aipr.toml of a folder."""
    source = _read_bytes(folder / "procedure.aip")
    parsed = parse_procedure(_source_text(source, syntax_error))
    validate_structure(parsed)
    _require_resources(folder, parsed)
    texts, resources = _read_resources(folder, parsed)
    procedure = replace(parsed, steps=tuple(_attach_files(step, texts) for step in parsed.steps))
    for check in PROCEDURE_CHECKS:
        check(procedure)
    toml_path = folder / "aipr.toml"
    config = Config()
    config_source: bytes | None = None
    if toml_path.is_file():
        config_source = _read_config_bytes(toml_path)
        config = parse_config(
            _source_text(config_source, lambda _line, reason: config_syntax_error(reason))
        )
    validate_config(procedure, config)
    validate_safe_checks(config)
    _require_checks(folder, config)
    return LoadedFolder(procedure, config, source, config_source, resources)


def load_folder(folder: Path) -> tuple[Procedure, Config]:
    """The valid procedure and configuration of a folder, for who does not need its version."""
    loaded = read_folder(folder)
    return loaded.procedure, loaded.config


def _bundled_paths(folder: Path) -> Iterator[tuple[str, Path]]:
    """Every file of the bundle, by relative POSIX path; a linked resource folder is left out."""
    for directory in RESOURCE_DIRECTORIES:
        if (folder / directory).is_symlink():
            continue
        for path in (folder / directory).rglob("*"):
            relative = PurePosixPath(path.relative_to(folder).as_posix())
            if path.is_file() and is_bundled(relative):
                yield str(relative), path


def read_version(folder: Path, loaded: LoadedFolder) -> RunVersion:
    """The version of a run, from the bytes already loaded and the bundled files still unread."""
    toml_path = folder / "aipr.toml"
    if loaded.config_source is None and toml_path.exists():
        raise UsageError(f"cannot read {toml_path}")
    try:
        files = {
            name: loaded.resources[name] if name in loaded.resources else path.read_bytes()
            for name, path in _bundled_paths(folder)
        }
    except OSError as error:
        raise UsageError(f"cannot read {folder}") from error
    return run_version(loaded.source, files, loaded.config_source)
