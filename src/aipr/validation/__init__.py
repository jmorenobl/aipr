"""The checks of a parsed procedure, in the order their diagnostics are reported."""

from collections.abc import Callable

from aipr.model import Procedure
from aipr.routes import validate_route_branches, validate_route_reads
from aipr.validation.aggregations import (
    validate_aggregation_bars,
    validate_aggregation_plain_sources,
    validate_aggregation_source_paths,
    validate_aggregation_sources_read,
    validate_aggregations_present,
    validate_confidence_checks,
    validate_unique_aggregations,
)
from aipr.validation.config import validate_requires_declared
from aipr.validation.flow import (
    validate_loop_entry,
    validate_loop_flow,
    validate_no_cycle_without_loop,
    validate_reachable,
    validate_unique_names,
)
from aipr.validation.labels import (
    validate_choice_comparisons,
    validate_comparison_labels,
    validate_question_labels,
)
from aipr.validation.producers import validate_duplicate_producers
from aipr.validation.reads import (
    validate_collect,
    validate_declared_types,
    validate_reads,
    validate_reads_available,
    validate_reserved_keys,
    validate_typed_reads,
)
from aipr.validation.until import validate_loop_until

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
    validate_aggregation_source_paths,
    validate_aggregation_plain_sources,
    validate_aggregation_bars,
    validate_confidence_checks,
    validate_choice_comparisons,
    validate_comparison_labels,
)
"""The checks of a parsed procedure, in the order its diagnostics are reported."""
