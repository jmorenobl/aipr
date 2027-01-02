"""The immutable model of a procedure and of its aipr-only configuration."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from aipr.errors import folder_diagnostic

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
type JsonObject = dict[str, JsonValue]


@dataclass(frozen=True)
class PauseAnswers:
    """The answers of whoever drives a run to one of its pauses."""

    pause_id: int
    answers: JsonObject
    answered_by: str | None = None


ANSWER_TYPES = ("true_or_false", "choice", "score")
"""The types whose values are answer objects."""
LIST_TYPES = frozenset({"list", "array"})
"""The types whose values are lists."""
LABELED_TYPES = ("choice", "score")
"""The answer types whose values are one of a list of labels."""

CONTINUE_TARGET = "Continue"
"""The branch target that ends a loop pass; it is not the name of any step."""

type KindName = Literal["start", "agent", "script", "route", "decide", "aggregate", "end"]


@dataclass(frozen=True)
class StepKind:
    """What the rest of aipr asks of a kind of step, so that it need not list them by name."""

    keyword: str
    """Its canonical keyword, whatever alias the file used."""
    group_type: str = ""
    """The type of the one key that groups its answers; empty when it types its own keys."""


KINDS: Mapping[KindName, StepKind] = {
    "start": StepKind("Start"),
    "agent": StepKind("Task_Agent"),
    "script": StepKind("Execute"),
    "route": StepKind("Route"),
    "decide": StepKind("Decide", group_type="decision"),
    "aggregate": StepKind("Aggregate", group_type="aggregate"),
    "end": StepKind("End"),
}
"""Every kind of step, and where a new one starts.

tests/unit/test_step_kinds.py names the tables that lack it. What only one kind does stays a
comparison with that kind, where it is done.
"""


@dataclass(frozen=True)
class Field:
    """A named, typed value a step produces (or the Start step receives)."""

    name: str
    type: str
    description: str = ""
    labels: tuple[str, ...] = ()
    line: int = 0
    """The line of the clause that declares it."""
    name_line: int = field(default=0, compare=False)
    """The line of the name itself, which a list wrapped after a comma leaves below `line`."""


@dataclass(frozen=True)
class Aggregation:
    """One line of an Aggregate's Aggregations block: a mode over a source's answers."""

    name: str
    mode: str
    """`all`, `any` or `none`."""
    source: str
    operator: str = ""
    """`==`, `!=` or empty for no comparison."""
    value: str = ""
    bar: float | None = None
    """The `With Probability_Above` threshold, if any."""
    line: int = 0


def loop_word(form: str) -> str:
    """`For` or `Loop`: the keyword that opens a loop of this form."""
    return "For" if form == "for" else "Loop"


def bar_number(written: str) -> float | None:
    """A `With Probability_Above` bar as written, as a number; None when there is none."""
    return float(written) if written else None


@dataclass(frozen=True)
class Question:
    """One question of a Decide: a typed answer, the instruction and a criterion per label."""

    name: str
    type: str
    """`true_or_false` or `choice`."""
    labels: tuple[str, ...] = ()
    instruction: str = ""
    criteria: tuple[tuple[str, str], ...] = ()
    line: int = 0
    criteria_lines: tuple[int, ...] = ()
    """The line of each criterion, in the order of `criteria`."""

    @property
    def answer_labels(self) -> tuple[str, ...]:
        """The values the answer can take."""
        return ("true", "false") if self.type == "true_or_false" else self.labels


@dataclass(frozen=True)
class Step:
    """One node of the state machine."""

    name: str
    kind: KindName
    description: str = ""
    """The string of the step's header, a named string resolved; empty without one."""
    instruction: str = ""
    """What the step is told to do: its description, or the text of its Prompt file once loaded."""
    reads: tuple[str, ...] = ()
    produces: tuple[Field, ...] = ()
    next_step: str = ""
    script: str = ""
    branches: tuple[tuple[str, str], ...] = ()
    reads_line: int = 0
    uses: tuple[str, ...] = ()
    prompt_file: str = ""
    assets: tuple[tuple[str, str], ...] = ()
    next_line: int = 0
    continues: bool = False
    """True for a step that ends a pass with Continue, back to the loop head."""
    loop: str = ""
    """The name of the Loop whose body holds this step, empty outside loops."""
    branch_lines: tuple[int, ...] = ()
    aggregations: tuple[Aggregation, ...] = ()
    line: int = 0
    """The line of the step's header in procedure.aip."""
    confidence_below: float | None = None
    """A Route's Confidence_Below bar, if it has one."""
    confidence_target: str = ""
    confidence_line: int = 0
    questions: tuple[Question, ...] = ()
    """A Decide's questions, in order."""
    references: tuple[tuple[str, str], ...] = ()
    """Each `Use` item under references/ with its description, in the order written."""
    history: bool = False
    """Whether a Decide sends the run so far to the decision model."""
    script_line: int = 0
    prompt_line: int = 0
    uses_lines: tuple[int, ...] = ()
    """The line of the Use clause of each item, in the order of `uses`."""
    command: tuple[str, ...] = ()
    """The words of an Execute's Command, as written; empty without one."""
    command_line: int = 0
    typed_reads: tuple[Field, ...] = ()
    """The reads that write a type, each under its path and the line of its Read."""

    @property
    def keyword(self) -> str:
        """The canonical keyword that opens a step of this kind."""
        return KINDS[self.kind].keyword

    @property
    def arguments(self) -> tuple[str, ...]:
        """What the script of an Execute is given, as written after its path in the Command."""
        return self.command[2:]

    @property
    def groups_answers(self) -> bool:
        """Whether its answers are the fields of its one key, which it declares without a type."""
        return bool(KINDS[self.kind].group_type)

    @property
    def jumps(self) -> tuple[tuple[str, int], ...]:
        """Every (target, line) this step can go to, the Confidence_Below one included."""
        jumps = [(self.next_step, self.next_line)]
        jumps += [
            (target, line)
            for (_, target), line in zip(self.branches, self.branch_lines, strict=False)
        ]
        jumps.append((self.confidence_target, self.confidence_line))
        return tuple((target, line) for target, line in jumps if target)

    @property
    def targets(self) -> tuple[str, ...]:
        """Every step name this step can go to, the Confidence_Below one included."""
        names = (self.next_step, *(target for _, target in self.branches), self.confidence_target)
        return tuple(name for name in names if name)

    @property
    def ends_pass(self) -> bool:
        """Whether some way out of this step ends the pass of its loop (Continue)."""
        return self.continues or CONTINUE_TARGET in self.targets


@dataclass(frozen=True)
class LoopPass:
    """Which pass of which Loop a body step is running in."""

    loop: str
    number: int
    at_most: int
    word: str = "Loop"
    """`Loop`, or `For` when the passes are independent and none follows another."""
    enclosing: tuple["LoopPass", ...] = ()
    """The passes of the loops around this one, outermost first."""

    @property
    def nest(self) -> tuple["LoopPass", ...]:
        """Every pass under way, outermost first and this one last."""
        return (*self.enclosing, self)


@dataclass(frozen=True)
class StepContext:
    """What the runner hands an executor besides the step and the state."""

    loop_pass: LoopPass | None = None
    history: tuple[JsonObject, ...] | None = None
    """The run so far; only set for a step that asks for it."""
    run_id: str = ""


@dataclass(frozen=True)
class Loop:
    """A Loop block: not a step, it owns the steps of its body."""

    name: str
    until: str
    at_most: int
    else_exit: bool
    steps: tuple[str, ...]
    exit: str
    exit_line: int
    line: int
    form: str = "until"
    """`until`, `times` or `over`; for `times`, `at_most` is the number of passes."""
    items: str = ""
    """For `over`, the key of the list the loop folds over."""
    item: str = ""
    """For `over` and `for`, the name each pass gives to its element."""
    collect: str = ""
    """For `for`, the key whose value each pass hands over; empty without Collect."""
    into: str = ""
    """For `for`, the list that gathers the collected values, in input order."""
    until_operator: str = ""
    until_value: str = ""
    until_bar: str = ""
    """The bar of an Until as written, empty without one."""
    parent: str = ""
    """The loop whose body holds this one, by name; empty for a loop at the top level."""

    @property
    def word(self) -> str:
        """`For` or `Loop`: the keyword that messages and labels name this loop by."""
        return loop_word(self.form)

    @property
    def until_condition(self) -> str:
        """The canonical form of the Until condition."""
        text = self.until
        if self.until_operator:
            text += f" {self.until_operator} {self.until_value}"
        if self.until_bar:
            text += f" With Probability_Above {self.until_bar}"
        return text

    @property
    def until_check(self) -> Aggregation:
        """The Until condition as the check that resolves the watched answer."""
        return Aggregation(
            name=self.name,
            mode="all",
            source=self.until,
            operator=self.until_operator,
            value=self.until_value,
            bar=bar_number(self.until_bar),
            line=self.line,
        )

    @property
    def until_key(self) -> str:
        """The key an Until watches: `summary` for `summary.all_pass`."""
        return self.until.partition(".")[0]

    @property
    def until_aggregation(self) -> str:
        """The aggregation an Until watches, empty when it watches a plain key."""
        return self.until.partition(".")[2]


@dataclass(frozen=True)
class Procedure:
    """A procedure whose execution begins at `steps[0]`.

    The parser puts the top-level Start first, wherever it is written; the other steps keep
    the order of the file.
    """

    name: str
    steps: tuple[Step, ...]
    loops: tuple[Loop, ...] = ()
    requires: tuple[tuple[str, str], ...] = ()
    """The header's Requires lines, each an (interpreter, version) pair."""
    unused_strings: tuple[tuple[str, int], ...] = ()
    """The named strings nothing uses, each a (name, line of definition) pair, in file order."""

    def step(self, name: str) -> Step:
        for candidate in self.steps:
            if candidate.name == name:
                return candidate
        raise folder_diagnostic(f"unknown_step: {name}")

    def find_loop(self, name: str) -> Loop | None:
        """The Loop node called `name`, if there is one."""
        return next((loop for loop in self.loops if loop.name == name), None)

    def parent_loop(self, loop: Loop) -> Loop | None:
        """The innermost loop whose body holds `loop`, if it is nested."""
        return self.find_loop(loop.parent) if loop.parent else None

    def holds(self, loop: Loop, other: Loop) -> bool:
        """Whether `other` sits in the body of `loop`, at any depth."""
        around = self.parent_loop(other)
        while around is not None:
            if around.name == loop.name:
                return True
            around = self.parent_loop(around)
        return False

    def first_element(self, loop: Loop) -> str:
        """Where a pass starts: a nested loop when it opens the body, else the first step."""
        if not loop.steps:
            return ""
        opening = (
            other.name
            for other in self.loops
            if other.parent == loop.name and other.steps and other.steps[0] == loop.steps[0]
        )
        return next(opening, loop.steps[0])

    def exit_targets(self, loop: Loop) -> tuple[str, ...]:
        """Where a loop's exit goes; for Continue, the loop around it and then that loop's exit."""
        if loop.exit != CONTINUE_TARGET:
            return (loop.exit,)
        parent = self.parent_loop(loop)
        if parent is None:
            return ()
        return (parent.steps[0], *self.exit_targets(parent))


@dataclass(frozen=True)
class StepConfig:
    """The gates aipr.toml attaches to one Task_Agent step."""

    checks: tuple[str, ...] = ()
    max_attempts: int | None = None
    judge: str | None = None
    criteria: str = ""
    pause: bool = False
    """Whether the run stops at this step for whoever drives it to answer."""


@dataclass(frozen=True)
class DecisionModel:
    """Where the decision model of a Decide listens and what it is called."""

    url: str
    model: str


@dataclass(frozen=True)
class Config:
    """The whole aipr.toml."""

    steps: tuple[tuple[str, StepConfig], ...] = ()
    decision_model: DecisionModel | None = None

    def for_step(self, name: str) -> StepConfig:
        return dict(self.steps).get(name, StepConfig())
