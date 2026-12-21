"""Loading and validating a procedure folder (reads files, nothing else)."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path

from aipr.errors import ProcedureError
from aipr.lexer import syntax_error
from aipr.model import Config, Procedure, Step
from aipr.parser import config_syntax_error, parse_config, parse_procedure
from aipr.resources import ABSENT, NOT_TEXT, OUTSIDE, is_asset, is_inside, resources_of
from aipr.routes import validate_route_branches, validate_route_reads
from aipr.structure import validate_structure
from aipr.text import decode_text, not_text_reason
from aipr.validator import (
    validate_aggregation_aggregate_fields,
    validate_aggregation_answer_fields,
    validate_aggregation_bars,
    validate_aggregation_decision_questions,
    validate_aggregation_plain_sources,
    validate_aggregation_scalar_fields,
    validate_aggregation_sources_read,
    validate_aggregations_present,
    validate_choice_comparisons,
    validate_collect,
    validate_comparison_labels,
    validate_confidence_checks,
    validate_config,
    validate_declared_types,
    validate_duplicate_producers,
    validate_loop_entry,
    validate_loop_flow,
    validate_loop_until,
    validate_no_cycle_without_loop,
    validate_question_labels,
    validate_reachable,
    validate_reads,
    validate_reads_available,
    validate_requires_declared,
    validate_reserved_keys,
    validate_safe_checks,
    validate_typed_reads,
    validate_unique_aggregations,
    validate_unique_names,
)

PROCEDURE_CHECKS: tuple[Callable[[Procedure], None], ...] = (
    validate_requires_declared,
    validate_unique_names,
    validate_loop_flow,
    validate_loop_entry,
    validate_no_cycle_without_loop,
    validate_question_labels,
    validate_route_branches,
    validate_reachable,
    validate_reserved_keys,
    validate_loop_until,
    validate_collect,
    validate_aggregations_present,
    validate_duplicate_producers,
    validate_declared_types,
    validate_reads,
    validate_typed_reads,
    validate_reads_available,
    validate_route_reads,
    validate_unique_aggregations,
    validate_aggregation_sources_read,
    validate_aggregation_scalar_fields,
    validate_aggregation_plain_sources,
    validate_aggregation_decision_questions,
    validate_aggregation_aggregate_fields,
    validate_aggregation_answer_fields,
    validate_aggregation_bars,
    validate_confidence_checks,
    validate_choice_comparisons,
    validate_comparison_labels,
)
"""The checks of a parsed procedure, in the order its diagnostics are reported."""


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ProcedureError(f"error missing_file: {path}") from error


def _read_source(path: Path, refuse: Callable[[int, str], ProcedureError]) -> str:
    """The text of procedure.aip or aipr.toml; `refuse` gets the line of a byte that is not text."""
    data = _read_bytes(path)
    try:
        return decode_text(data)
    except UnicodeDecodeError as error:
        line = decode_text(data[: error.start]).count("\n") + 1
        raise refuse(line, not_text_reason(data, error)) from error


def _read_resources(folder: Path, procedure: Procedure) -> dict[str, str]:
    """The prompt files and assets by path as written, each read once."""
    texts: dict[str, str] = {}
    for resource in resources_of(procedure):
        if resource.is_read_as_text and resource.path not in texts:
            try:
                texts[resource.path] = decode_text(_read_bytes(folder / resource.path))
            except UnicodeDecodeError as error:
                diagnostic = resource.diagnostic(NOT_TEXT, code="unsupported")
                raise ProcedureError(diagnostic) from error
    return texts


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
            if not (folder / check).is_file():
                raise ProcedureError(f"error missing_file: {check} is not in the procedure folder")


def load_folder(folder: Path) -> tuple[Procedure, Config]:
    """Parse and validate procedure.aip and the optional aipr.toml of a folder."""
    parsed = parse_procedure(_read_source(folder / "procedure.aip", syntax_error))
    validate_structure(parsed)
    _require_resources(folder, parsed)
    texts = _read_resources(folder, parsed)
    procedure = replace(parsed, steps=tuple(_attach_files(step, texts) for step in parsed.steps))
    for check in PROCEDURE_CHECKS:
        check(procedure)
    toml_path = folder / "aipr.toml"
    config = Config()
    if toml_path.is_file():
        config = parse_config(
            _read_source(toml_path, lambda _line, reason: config_syntax_error(reason))
        )
    validate_config(procedure, config)
    validate_safe_checks(config)
    _require_checks(folder, config)
    return procedure, config
