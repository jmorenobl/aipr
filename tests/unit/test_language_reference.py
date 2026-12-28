"""The reference aipr make hands its agent teaches only what aipr validates."""

import re
from pathlib import Path

import pytest

from aipr.authoring.folder import read_in_temp_dir
from aipr.authoring.language_reference import (
    EXAMPLES,
    LANGUAGE_REFERENCE,
    SORT_SCRIPT,
    TWEET_SCRIPT,
)
from aipr.authoring.prompt import build_prompt
from aipr.language.clauses import KIND_CLAUSES, STEP_ORDER
from aipr.language.grammar import STEP_KINDS
from aipr.loading.loader import load_folder
from aipr.model import JsonObject
from aipr.views.graph import graph_data

NAMED_FILE = re.compile(r"(?:assets|references|scripts)/\w+\.\w+")
TAKES_LINE = re.compile(r"^- (\w+) takes ([^.:]*)", re.MULTILINE)


def _load(folder: Path) -> JsonObject:
    procedure, config = load_folder(folder)
    return graph_data(procedure, config)


@pytest.mark.parametrize("example", EXAMPLES)
def test_example_validates(example: str) -> None:
    files = dict.fromkeys(NAMED_FILE.findall(example), "")
    found = read_in_temp_dir({**files, "procedure.aip": example}, _load)
    assert isinstance(found, dict)


@pytest.mark.parametrize("example", EXAMPLES)
def test_example_is_shown_as_it_is_between_blank_lines(example: str) -> None:
    assert f"\n\n{example}\n\n" in LANGUAGE_REFERENCE


def test_reference_has_no_procedure_beyond_the_examples() -> None:
    assert len(re.findall(r'Procedure \w+ "', LANGUAGE_REFERENCE)) == len(EXAMPLES)


def test_reference_ends_with_the_script_of_the_loop_example() -> None:
    assert LANGUAGE_REFERENCE.endswith(TWEET_SCRIPT)


def test_loop_section_follows_the_script_of_the_second_example() -> None:
    assert f"{SORT_SCRIPT}\n\nLoops. A step that must run again" in LANGUAGE_REFERENCE


def test_reference_gives_the_order_of_a_step() -> None:
    assert STEP_ORDER in LANGUAGE_REFERENCE


def test_reference_says_what_each_of_its_kinds_takes() -> None:
    kinds = [kind for kind, _ in TAKES_LINE.findall(LANGUAGE_REFERENCE)]
    assert kinds == ["Start", "Task_Agent", "Execute", "Route", "End"]


@pytest.mark.parametrize(("kind", "taken"), TAKES_LINE.findall(LANGUAGE_REFERENCE))
def test_clauses_named_for_a_kind_are_clauses_it_takes(kind: str, taken: str) -> None:
    named = re.findall(r"\b[A-Z]\w+", taken)
    shown = {clause.shown for clause in KIND_CLAUSES[STEP_KINDS[kind.lower()]].values()}
    assert named
    assert set(named) <= shown


@pytest.mark.parametrize("feedback", [None, "missing_end"])
def test_prompt_carries_the_reference_apart_from_the_answer_line(feedback: str | None) -> None:
    prompt = build_prompt("Greet", [], feedback)
    assert f"{LANGUAGE_REFERENCE}\n\nAnswer with one JSON object" in prompt
