"""Loading and validating a procedure folder (reads files, nothing else)."""

from pathlib import Path

from aipr.errors import ProcedureError
from aipr.model import Config, Procedure
from aipr.parser import parse_config, parse_procedure
from aipr.validator import validate_config, validate_reads


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise ProcedureError(f"error missing_file: {path}") from error


def load_folder(folder: Path) -> tuple[Procedure, Config]:
    """Parse and validate procedure.aip and the optional aipr.toml of a folder."""
    procedure = parse_procedure(_read_text(folder / "procedure.aip"))
    validate_reads(procedure)
    toml_path = folder / "aipr.toml"
    config = parse_config(_read_text(toml_path)) if toml_path.is_file() else Config()
    validate_config(procedure, config)
    return procedure, config
