"""Loading and validating a procedure folder (reads files, nothing else)."""

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from aipr.errors import ProcedureError
from aipr.model import Config, Procedure, Step
from aipr.parser import parse_config, parse_procedure
from aipr.resources import ABSENT, NOT_TEXT, OUTSIDE, is_asset, is_inside, resources_of
from aipr.routes import validate_route_branches, validate_route_reads
from aipr.structure import validate_structure
from aipr.validator import (
    validate_aggregation_bars,
    validate_aggregation_decision_questions,
    validate_aggregation_plain_sources,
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


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise ProcedureError(f"error missing_file: {path}") from error


def _read_resources(folder: Path, procedure: Procedure) -> dict[str, str]:
    """The prompt files and assets by path as written, each read once."""
    texts: dict[str, str] = {}
    for resource in resources_of(procedure):
        if resource.is_read_as_text and resource.path not in texts:
            try:
                texts[resource.path] = _read_text(folder / resource.path)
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
    parsed = parse_procedure(_read_text(folder / "procedure.aip"))
    validate_structure(parsed)
    _require_resources(folder, parsed)
    texts = _read_resources(folder, parsed)
    procedure = replace(parsed, steps=tuple(_attach_files(step, texts) for step in parsed.steps))
    validate_requires_declared(procedure)
    validate_unique_names(procedure)
    validate_loop_flow(procedure)
    validate_loop_entry(procedure)
    validate_no_cycle_without_loop(procedure)
    validate_question_labels(procedure)
    validate_route_branches(procedure)
    validate_reachable(procedure)
    validate_reserved_keys(procedure)
    validate_loop_until(procedure)
    validate_collect(procedure)
    validate_aggregations_present(procedure)
    validate_duplicate_producers(procedure)
    validate_declared_types(procedure)
    validate_reads(procedure)
    validate_typed_reads(procedure)
    validate_reads_available(procedure)
    validate_route_reads(procedure)
    validate_unique_aggregations(procedure)
    validate_aggregation_sources_read(procedure)
    validate_aggregation_plain_sources(procedure)
    validate_aggregation_decision_questions(procedure)
    validate_aggregation_bars(procedure)
    validate_confidence_checks(procedure)
    validate_choice_comparisons(procedure)
    validate_comparison_labels(procedure)
    toml_path = folder / "aipr.toml"
    config = parse_config(_read_text(toml_path)) if toml_path.is_file() else Config()
    validate_config(procedure, config)
    validate_safe_checks(config)
    _require_checks(folder, config)
    return procedure, config
