"""The tables with a line per kind of step: a new kind fails here until each one has its own."""

from collections.abc import Mapping
from typing import get_args

import pytest

from aipr.execution.executors import build_registry, execute_end
from aipr.language.clauses import KIND_CLAUSES
from aipr.language.grammar import ALIASES, HEADER_WORDS, LOOP_WORDS, STEP_KINDS
from aipr.model import KINDS, KindName
from aipr.validation.structure import STEP_CHECKS


@pytest.mark.parametrize(
    "table",
    [
        pytest.param(KIND_CLAUSES, id="its clauses, in language/clauses.py"),
        pytest.param(STEP_CHECKS, id="its checks, in validation/structure.py"),
        pytest.param(
            build_registry(execute_end, execute_end, execute_end),
            id="its executor, in execution/executors.py",
        ),
    ],
)
def test_each_stage_knows_every_kind(table: Mapping[KindName, object]) -> None:
    assert set(table) == set(KINDS)


def test_the_type_of_the_names_lists_every_kind() -> None:
    assert set(get_args(KindName.__value__)) == set(KINDS)


def test_each_kind_has_a_keyword_of_its_own() -> None:
    assert len(STEP_KINDS) == len(KINDS)


@pytest.mark.parametrize("words", [ALIASES, LOOP_WORDS, HEADER_WORDS])
def test_the_keyword_of_a_kind_means_nothing_else(words: Mapping[str, str]) -> None:
    assert not set(STEP_KINDS) & set(words)
