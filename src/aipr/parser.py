"""Parsing of procedure.aip and aipr.toml into the model; no I/O, text in, model out."""

import re
import shlex
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from aipr.errors import ProcedureError
from aipr.model import (
    CONTINUE_TARGET,
    Aggregation,
    Config,
    DecisionModelConfig,
    Field,
    Loop,
    Procedure,
    Question,
    Step,
    StepConfig,
)

KINDS = {
    "start": "start",
    "task_agent": "agent",
    "task": "agent",
    "execute": "script",
    "route": "route",
    "aggregate": "aggregate",
    "decide": "decide",
    "end": "end",
}
UNSUPPORTED = {"for", "loop"}
_NESTED = 2
"""How many loops are open when the innermost one is nested."""
_UNTYPED_PRODUCERS = {"aggregate": "aggregate", "decide": "decision"}
"""The step kinds whose Produce names a key without a type, and the type the key gets."""

_HEADER = re.compile(r"^procedure\s+(?P<name>\S+)", re.IGNORECASE)
_BLOCK = re.compile(
    r"^(?P<kind>\w+)(?:\s+(?:(?:on|with)\s+)?(?P<name>[^\s\"{]+))?"
    r'(?:\s+(?:"(?P<desc>[^"]*)"|(?P<ref>\w+)))?\s*\{$',
    re.IGNORECASE,
)
_VARIABLE = re.compile(
    r'^(?P<name>\w+)[ \t]*=[ \t]*(?:"""(?P<long>.*?)"""|"(?P<short>[^"\n]*)")[ \t]*$',
    re.MULTILINE | re.DOTALL,
)
_USE = re.compile(r"^use\s+(?P<paths>.+)$", re.IGNORECASE)
_USE_ITEM = re.compile(
    r'\s*(?P<path>[^\s,"]+)(?:\s+(?:"(?P<quoted>[^"]*)"|(?P<alias>[^\s,"]+)))?\s*(?:,|$)'
)
_PROMPT = re.compile(r"^prompt\s+(?P<path>\S+)$", re.IGNORECASE)
_READ = re.compile(r"^reads?\s+(?P<keys>.+)$", re.IGNORECASE)
_NEXT = re.compile(r"^next(?:_step)?\s+(?P<name>\S+)$", re.IGNORECASE)
_PRODUCE = re.compile(r"^(?:produces?|return|output)\s+(?P<field>.+)$", re.IGNORECASE)
_SCRIPT = re.compile(r"^run_script\s+(?P<path>\S+)$", re.IGNORECASE)
_CONTINUE = re.compile(r"^continue$", re.IGNORECASE)
_LOOP_HEADER = re.compile(
    r"^loop\s+(?P<name>\w+)\s+until\s+(?P<key>\w+(?:\.\w+)?)"
    r"(?:\s*(?P<op>==|!=)\s*(?P<value>\w+))?"
    r"(?:\s+(?:with|w/)\s+(?:probability_above|probability|prob)\s+(?P<bar>\d+(?:\.\d+)?))?"
    r"\s*,\s*at_most\s+(?P<limit>\d+)"
    r"(?:\s*,\s*else_(?P<else>fail|exit))?\s*\{$",
    re.IGNORECASE,
)
_LOOP_TIMES = re.compile(r"^loop\s+(?P<name>\w+)\s+(?P<count>\d+)\s+times\s*\{$", re.IGNORECASE)
_OVER_AS = r"\s+(?P<name>\w+)\s+over\s+(?P<list>\w+)\s+as\s+(?P<item>\w+)"
"""The part a fold and a For share: the loop's name, its list and its item."""
_LOOP_OVER = re.compile(
    rf"^loop{_OVER_AS}(?:\s*,\s*at_most\s+(?P<limit>\d+))?\s*\{{$", re.IGNORECASE
)
_LOOP_TIMES_ELSE = re.compile(
    r"^loop\s+\w+\s+\d+\s+times\s*,\s*else_(?:fail|exit)\s*\{$", re.IGNORECASE
)
_LOOP_WITHOUT_CAP = re.compile(
    r"^loop\s+\w+\s+until\s+\w+\s*(?:,\s*else_(?:fail|exit))?\s*\{$", re.IGNORECASE
)
_FOR_HEADER = re.compile(
    rf"^for(?:_each)?{_OVER_AS}(?P<options>(?:\s*,\s*[^,{{]+)*)\s*\{{$", re.IGNORECASE
)
_FOR_AT_MOST = re.compile(r"^at_most\s+(?P<limit>\d+)$", re.IGNORECASE)
_FOR_COLLECT = re.compile(r"^collect\s+(?P<key>\w+)\s+into\s+(?P<into>\w+)$", re.IGNORECASE)
_FOR_ELSE = re.compile(r"^else_(?:fail|exit)$", re.IGNORECASE)
_LOOP_LIKE = re.compile(r"^(?:loop|for(?:_each)?)\b.*\{$", re.IGNORECASE)
_AGGREGATIONS_OPEN = re.compile(r"^aggregations\s*\{$", re.IGNORECASE)
_AGGREGATION = re.compile(
    r"^(?P<name>\w+)\s*:\s*(?P<mode>all|any|none)\s+(?P<source>\w+(?:\.\w+)?)"
    r"(?:\s*(?P<op>==|!=)\s*(?P<value>\w+))?"
    r"(?:\s+(?:with|w/)\s+(?:probability_above|probability|prob)\s+(?P<bar>\d+(?:\.\d+)?))?$",
    re.IGNORECASE,
)
_QUESTIONS_OPEN = re.compile(r"^(?:answer_)?questions\s*\{$", re.IGNORECASE)
_QUESTION = re.compile(
    r"^(?P<name>\w+)\s*:\s*(?P<type>true_or_false|choice)\s*(?:\[(?P<labels>[^\]]*)\])?\s*"
    r'(?:"(?P<text>[^"]*)"|(?P<ref>\w+))?$',
    re.IGNORECASE,
)
_HISTORY = re.compile(r"^history\b", re.IGNORECASE)
_SCORE_QUESTION = re.compile(r"^\w+\s*:\s*score\b", re.IGNORECASE)
_CRITERION = re.compile(r'^(?P<label>\w+)\s*:\s*"(?P<text>[^"]*)"$')
_PRODUCED_KEY = re.compile(r"^\w+$")
_BRANCH = re.compile(r"^(?P<label>\w+)\s*->\s*(?P<target>\S+)$")
_CONFIDENCE = re.compile(
    r"^confidence_below\s+(?P<bar>\d+(?:\.\d+)?)\s*->\s*(?P<target>\S+)$", re.IGNORECASE
)
_CONFIDENCE_ANY = re.compile(r"^confidence_below\b", re.IGNORECASE)
_FIELD = re.compile(
    r"^(?P<name>\w+)\s*:\s*(?P<type>\w+)\s*(?:\[(?P<labels>[^\]]*)\])?"
    r'\s*(?:"(?P<desc>[^"]*)")?$'
)


@dataclass
class _Draft:
    """A step being read; turned into a frozen Step when its block closes."""

    kind: str
    name: str
    instruction: str
    reads: list[str] = field(default_factory=list)
    produces: list[Field] = field(default_factory=list)
    next_step: str = ""
    script: str = ""
    branches: list[tuple[str, str]] = field(default_factory=list)
    reads_line: int = 0
    uses: list[str] = field(default_factory=list)
    prompt_file: str = ""
    next_line: int = 0
    continues: bool = False
    continue_line: int = 0
    branch_lines: list[int] = field(default_factory=list)
    aggregations: list[Aggregation] = field(default_factory=list)
    in_aggregations: bool = False
    line: int = 0
    confidence_below: float | None = None
    confidence_target: str = ""
    confidence_line: int = 0
    questions: list[Question] = field(default_factory=list)
    in_questions: bool = False
    variables: dict[str, str] = field(default_factory=dict)
    references: list[tuple[str, str]] = field(default_factory=list)

    def freeze(self) -> Step:
        return Step(
            name=self.name,
            kind=self.kind,
            instruction=self.instruction,
            reads=tuple(self.reads),
            produces=tuple(self.produces),
            next_step=self.next_step,
            script=self.script,
            branches=tuple(self.branches),
            reads_line=self.reads_line,
            uses=tuple(self.uses),
            prompt_file=self.prompt_file,
            next_line=self.next_line,
            branch_lines=tuple(self.branch_lines),
            continues=self.continues,
            aggregations=tuple(self.aggregations),
            line=self.line,
            confidence_below=self.confidence_below,
            confidence_target=self.confidence_target,
            confidence_line=self.confidence_line,
            questions=tuple(self.questions),
            references=tuple(self.references),
        )


def _parse_field(text: str) -> Field:
    found = _FIELD.match(text)
    if found is None:
        raise ProcedureError(f"error unknown_key: {text}")
    labels = tuple(label.strip() for label in (found["labels"] or "").split(",") if label.strip())
    return Field(found["name"], found["type"].lower(), found["desc"] or "", labels)


def _on_read(draft: _Draft, found: re.Match[str]) -> None:
    draft.reads += [key.strip() for key in found["keys"].split(",")]


def _on_next(draft: _Draft, found: re.Match[str]) -> None:
    draft.next_step = found["name"]


def _on_produce(draft: _Draft, found: re.Match[str]) -> None:
    text = found["field"].strip()
    if draft.kind in _UNTYPED_PRODUCERS and _PRODUCED_KEY.match(text):
        draft.produces.append(Field(text, _UNTYPED_PRODUCERS[draft.kind]))
        return
    draft.produces.append(_parse_field(text))


def _on_input(draft: _Draft, found: re.Match[str]) -> None:
    draft.produces.append(_parse_field(found.string))


def _on_script(draft: _Draft, found: re.Match[str]) -> None:
    draft.script = found["path"]


def _on_use(draft: _Draft, found: re.Match[str]) -> None:
    """`Use a.md, b.md "text"`: items are comma-separated, a quoted text may hold commas."""
    for item in _USE_ITEM.finditer(found["paths"]):
        path = item["path"]
        draft.uses.append(path)
        if path.startswith("references/"):
            quoted = item["quoted"]
            described = quoted if quoted is not None else draft.variables.get(item["alias"] or "")
            draft.references.append((path, described or ""))


def _on_prompt(draft: _Draft, found: re.Match[str]) -> None:
    draft.prompt_file = found["path"]


def _on_continue(draft: _Draft, _found: re.Match[str]) -> None:
    draft.continues = True


def _on_branch(draft: _Draft, found: re.Match[str]) -> None:
    target = found["target"]
    if _CONTINUE.match(target):
        target = CONTINUE_TARGET
    draft.branches.append((found["label"], target))


def _on_confidence(draft: _Draft, found: re.Match[str]) -> None:
    draft.confidence_below = float(found["bar"])
    target = found["target"]
    draft.confidence_target = CONTINUE_TARGET if _CONTINUE.match(target) else target


_LINE_RULES: tuple[tuple[re.Pattern[str], Callable[[_Draft, re.Match[str]], None]], ...] = (
    (_SCRIPT, _on_script),
    (_CONFIDENCE, _on_confidence),
    (_CONTINUE, _on_continue),
    (_BRANCH, _on_branch),
    (_READ, _on_read),
    (_NEXT, _on_next),
    (_PRODUCE, _on_produce),
    (_USE, _on_use),
    (_PROMPT, _on_prompt),
    (_FIELD, _on_input),
)


def _apply_line(draft: _Draft, line: str) -> None:
    for pattern, handler in _LINE_RULES:
        found = pattern.match(line)
        if found:
            handler(draft, found)
            return
    raise ProcedureError(f"error unknown_key: {line}")


def _open_block(found: re.Match[str], variables: dict[str, str]) -> _Draft:
    keyword = found["kind"].lower()
    if keyword in UNSUPPORTED:
        raise ProcedureError(f"error unsupported: {found['kind']} is not supported")
    if keyword not in KINDS:
        raise ProcedureError(f"error unknown_key: {found['kind']}")
    name = found["name"] or keyword
    instruction = found["desc"] or variables.get(found["ref"] or "", "")
    return _Draft(KINDS[keyword], name, instruction, variables=variables)


def _split_variables(text: str) -> tuple[str, dict[str, str]]:
    """Take `name = "text"` definitions out of the text, keeping the line count."""
    variables: dict[str, str] = {}

    def take(found: re.Match[str]) -> str:
        value = found["long"] if found["long"] is not None else found["short"]
        variables[found["name"]] = value
        return "\n" * found[0].count("\n")

    return _VARIABLE.sub(take, text), variables


def _check_aggregate_produce(draft: _Draft, number: int, line: str) -> None:
    """An Aggregate's or a Decide's Produce names a key and gives it no type."""
    produced = _PRODUCE.match(line)
    if (
        draft.kind in _UNTYPED_PRODUCERS
        and produced
        and not _PRODUCED_KEY.match(produced["field"].strip())
    ):
        label = draft.kind.capitalize()
        raise ProcedureError(
            f"procedure.aip:{number}: error syntax_error: "
            f"the Produce of {label} {draft.name} takes a key without a type"
        )


def _check_confidence_line(draft: _Draft, number: int, line: str) -> None:
    """A Confidence_Below line needs a bar and a `-> target`; remember where it is."""
    if not _CONFIDENCE_ANY.match(line):
        return
    if not _CONFIDENCE.match(line):
        raise ProcedureError(
            f"procedure.aip:{number}: error syntax_error: "
            "Confidence_Below needs a bar and a target: Confidence_Below <n> -> <step>"
        )
    draft.confidence_line = number


def _apply_numbered_line(draft: _Draft, number: int, line: str) -> None:
    if _BLOCK.match(line) or _LOOP_LIKE.match(line):
        raise _unclosed(draft, number)
    _check_aggregate_produce(draft, number, line)
    _check_confidence_line(draft, number, line)
    branch_count = len(draft.branches)
    _apply_line(draft, line)
    if len(draft.branches) > branch_count:
        draft.branch_lines.append(number)
    if _PRODUCE.match(line) and draft.produces:
        draft.produces[-1] = replace(draft.produces[-1], line=number)
    if _READ.match(line):
        draft.reads_line = number
    if _NEXT.match(line):
        draft.next_line = number
    if _CONTINUE.match(line):
        draft.continue_line = number


@dataclass
class _Loop:
    """A Loop block being read: it is not a step, only a name for its first step."""

    name: str
    until: str
    at_most: int
    else_exit: bool
    first: int = 0
    exit: str = ""
    exit_line: int = 0
    header_line: int = 0
    form: str = "until"
    items: str = ""
    item: str = ""
    collect: str = ""
    into: str = ""
    until_operator: str = ""
    until_value: str = ""
    until_bar: str = ""


def _times_header(found: re.Match[str], number: int) -> _Loop:
    count = int(found["count"])
    if count == 0:
        raise ProcedureError(
            f"procedure.aip:{number}: error missing_cap: a Loop needs at least one pass"
        )
    return _Loop(found["name"], "", count, False, header_line=number, form="times")


def _over_header(found: re.Match[str], number: int) -> _Loop:
    if found["limit"] is None:
        raise ProcedureError(
            f"procedure.aip:{number}: error missing_cap: a Loop needs At_Most to bound it"
        )
    return _Loop(
        found["name"],
        "",
        int(found["limit"]),
        False,
        header_line=number,
        form="over",
        items=found["list"],
        item=found["item"],
    )


def _for_header(found: re.Match[str], number: int) -> _Loop:
    """A For header: At_Most and Collect in any order, no Else_Fail or Else_Exit."""
    limit = 0
    collect = into = ""
    for option in (part.strip() for part in found["options"].split(",")[1:]):
        if _FOR_ELSE.match(option):
            raise ProcedureError(
                f"procedure.aip:{number}: error syntax_error: Else_Fail and Else_Exit "
                "only belong to Loop Until"
            )
        if at_most := _FOR_AT_MOST.match(option):
            limit = int(at_most["limit"])
        elif collected := _FOR_COLLECT.match(option):
            collect, into = collected["key"], collected["into"]
        else:
            raise ProcedureError(f"error unsupported: For option {option} is not supported")
    if limit == 0:
        raise ProcedureError(
            f"procedure.aip:{number}: error missing_cap: a For needs At_Most to bound it"
        )
    return _Loop(
        found["name"],
        "",
        limit,
        False,
        header_line=number,
        form="for",
        items=found["list"],
        item=found["item"],
        collect=collect,
        into=into,
    )


def _refused_header(number: int, line: str) -> ProcedureError:
    """The diagnostic for a Loop header no form accepts."""
    if _LOOP_TIMES_ELSE.match(line):
        return ProcedureError(
            f"procedure.aip:{number}: error syntax_error: Else_Fail and Else_Exit "
            "only belong to Loop Until"
        )
    if _LOOP_WITHOUT_CAP.match(line):
        return ProcedureError(
            f"procedure.aip:{number}: error missing_cap: a Loop needs At_Most to bound it"
        )
    return ProcedureError(f"error unsupported: {line.rstrip(' {')} is not supported")


def _in_aggregations(draft: _Draft, number: int, line: str) -> bool:
    """Consume the lines of an `Aggregations { … }` block; False for any other line."""
    if not draft.in_aggregations:
        if _AGGREGATIONS_OPEN.match(line):
            draft.in_aggregations = True
            return True
        return False
    if line == "}":
        draft.in_aggregations = False
        return True
    found = _AGGREGATION.match(line)
    if found is None:
        raise ProcedureError(f"procedure.aip:{number}: error unknown_key: {line}")
    bar = found["bar"]
    draft.aggregations.append(
        Aggregation(
            name=found["name"],
            mode=found["mode"].lower(),
            source=found["source"],
            operator=found["op"] or "",
            value=found["value"] or "",
            bar=float(bar) if bar is not None else None,
            line=number,
        )
    )
    return True


def _add_question(
    draft: _Draft, number: int, found: re.Match[str], variables: dict[str, str]
) -> None:
    labels = tuple(label.strip() for label in (found["labels"] or "").split(",") if label.strip())
    text = found["text"] if found["text"] is not None else variables.get(found["ref"] or "", "")
    draft.questions.append(
        Question(found["name"], found["type"].lower(), labels, text, line=number)
    )


def _add_criterion(draft: _Draft, number: int, found: re.Match[str]) -> None:
    if not draft.questions:
        raise ProcedureError(f"procedure.aip:{number}: error unknown_key: {found.string}")
    last = draft.questions[-1]
    criteria = (*last.criteria, (found["label"], found["text"]))
    draft.questions[-1] = replace(
        last, criteria=criteria, criteria_lines=(*last.criteria_lines, number)
    )


def _in_questions(draft: _Draft, number: int, line: str, variables: dict[str, str]) -> bool:
    """Consume the lines of an `Answer_Questions { … }` block; False for any other line."""
    if not draft.in_questions:
        if _QUESTIONS_OPEN.match(line):
            draft.in_questions = True
            return True
        return False
    if line == "}":
        draft.in_questions = False
    elif _SCORE_QUESTION.match(line):
        raise ProcedureError(
            f"procedure.aip:{number}: error unsupported: score questions are not supported"
        )
    elif found := _QUESTION.match(line):
        _add_question(draft, number, found, variables)
    elif found := _CRITERION.match(line):
        _add_criterion(draft, number, found)
    else:
        raise ProcedureError(f"procedure.aip:{number}: error unknown_key: {line}")
    return True


_HEADER_WORDS = {
    "requires": "Requires",
    "use_when": "Use_When",
    "trigger_when": "Use_When",
    "do_not_use_when": "Do_Not_Use_When",
    "avoid": "Avoid",
    "anti_pattern": "Avoid",
}
_HEADER_LINE = re.compile(
    r"^(?P<word>requires|use_when|trigger_when|do_not_use_when|avoid|anti_pattern)"
    r"(?:\s+(?!->|:)|$)",
    re.IGNORECASE,
)


def _refuse_header_line(number: int, line: str) -> None:
    """Header lines written after the first step are a syntax_error."""
    found = _HEADER_LINE.match(line)
    if found:
        word = _HEADER_WORDS[found["word"].lower()]
        raise ProcedureError(
            f"procedure.aip:{number}: error syntax_error: '{word}' belongs in the header, "
            "before the first step: the header is the lines under 'Procedure <name>', "
            "and it ends at the first step, loop or named string"
        )


class _Reader:
    """Reads the blocks of a procedure line by line."""

    def __init__(self, variables: dict[str, str]) -> None:
        self.variables = variables
        self.steps: list[Step] = []
        self.draft: _Draft | None = None
        self.open_loops: list[_Loop] = []
        self.loops: list[Loop] = []

    @property
    def loop(self) -> _Loop | None:
        """The innermost loop being read, if any."""
        return self.open_loops[-1] if self.open_loops else None

    def feed(self, number: int, line: str) -> None:
        if self.draft is not None:
            self._in_step(self.draft, number, line)
        elif self.loop is not None and self._feed_loop_line(self.loop, number, line):
            return
        elif _LOOP_LIKE.match(line):
            self._open_loop(number, line)
        elif found := _BLOCK.match(line):
            self._open_step(number, found)
        elif self.steps or self.loop:
            _refuse_header_line(number, line)
            raise ProcedureError(f"procedure.aip:{number}: error unknown_key: {line}")

    def _feed_loop_line(self, loop: _Loop, number: int, line: str) -> bool:
        """Consume a closing brace or exit line of the innermost loop; False for any other line."""
        if line == "}":
            self._close_loop(loop)
        elif found := _NEXT.match(line):
            loop.exit = found["name"]
            loop.exit_line = number
        elif _CONTINUE.match(line):
            self._exit_by_continue(loop, number)
        else:
            return False
        return True

    def _exit_by_continue(self, loop: _Loop, number: int) -> None:
        """A nested loop may end by Continue, which ends the pass of the loop around it."""
        if len(self.open_loops) < _NESTED:
            raise ProcedureError(
                f"procedure.aip:{number}: error continue_outside_loop: "
                f"Continue ends Loop {loop.name}, which is not inside another loop"
            )
        loop.exit = CONTINUE_TARGET
        loop.exit_line = number

    def _open_step(self, number: int, found: re.Match[str]) -> None:
        self.draft = _open_block(found, self.variables)
        self.draft.line = number
        if self.loop is not None and self.draft.kind == "end":
            raise ProcedureError(
                f"procedure.aip:{number}: error end_in_loop: "
                f"End {self.draft.name} is inside Loop {self.loop.name}"
            )

    def _in_step(self, draft: _Draft, number: int, line: str) -> None:
        if draft.kind == "aggregate" and _in_aggregations(draft, number, line):
            return
        if draft.kind == "decide" and _in_questions(draft, number, line, self.variables):
            return
        if draft.kind == "decide" and _HISTORY.match(line):
            raise ProcedureError(
                f"procedure.aip:{number}: error unsupported: History is not supported"
            )
        if line != "}":
            _refuse_header_line(number, line)
            _apply_numbered_line(draft, number, line)
            return
        if self.loop is None:
            self._refuse_continue(draft)
        self.steps.append(draft.freeze())
        self.draft = None

    @staticmethod
    def _refuse_continue(draft: _Draft) -> None:
        lines = [draft.continue_line] if draft.continues else []
        lines += [
            line
            for (_, target), line in zip(draft.branches, draft.branch_lines, strict=False)
            if target == CONTINUE_TARGET
        ]
        if lines:
            raise ProcedureError(
                f"procedure.aip:{min(lines)}: error continue_outside_loop: "
                f"Continue in step {draft.name} is outside a Loop body"
            )

    def _loop_header(self, number: int, line: str) -> _Loop:
        if found := _FOR_HEADER.match(line):
            return _for_header(found, number)
        if found := _LOOP_HEADER.match(line):
            return _Loop(
                found["name"],
                found["key"],
                int(found["limit"]),
                (found["else"] or "").lower() == "exit",
                header_line=number,
                until_operator=found["op"] or "",
                until_value=found["value"] or "",
                until_bar=found["bar"] or "",
            )
        if found := _LOOP_TIMES.match(line):
            return _times_header(found, number)
        if found := _LOOP_OVER.match(line):
            return _over_header(found, number)
        raise _refused_header(number, line)

    def _open_loop(self, number: int, line: str) -> None:
        loop = self._loop_header(number, line)
        loop.first = len(self.steps)
        self.open_loops.append(loop)

    def _close_loop(self, loop: _Loop) -> None:
        body = self.steps[loop.first :]
        if not body:
            raise ProcedureError(
                f"procedure.aip:{loop.header_line}: error empty_loop: Loop {loop.name} has no steps"
            )
        if not loop.exit:
            raise ProcedureError(
                f"procedure.aip:{loop.header_line}: error missing_loop_exit: "
                f"Loop {loop.name} needs a closing Next_Step"
            )
        self.steps[loop.first :] = [
            step if step.loop else replace(step, loop=loop.name) for step in body
        ]
        self.loops.append(
            Loop(
                loop.name,
                loop.until,
                loop.at_most,
                loop.else_exit,
                tuple(step.name for step in body),
                loop.exit,
                loop.exit_line,
                loop.header_line,
                loop.form,
                loop.items,
                loop.item,
                loop.collect,
                loop.into,
                loop.until_operator,
                loop.until_value,
                loop.until_bar,
            )
        )
        self.open_loops.pop()

    def finish(self, last_line: int) -> tuple[list[Step], list[Loop]]:
        if self.draft is not None:
            raise _unclosed(self.draft, last_line)
        if self.loop is not None:
            raise ProcedureError(
                f"procedure.aip:{last_line}: error unclosed_step: {self.loop.name}"
            )
        return self.steps, self.loops


def _read_steps(
    lines: list[tuple[int, str]], variables: dict[str, str]
) -> tuple[list[Step], list[Loop]]:
    reader = _Reader(variables)
    for number, line in lines:
        reader.feed(number, line)
    return reader.finish(lines[-1][0])


def _unclosed(draft: _Draft, number: int) -> ProcedureError:
    return ProcedureError(f"procedure.aip:{number}: error unclosed_step: {draft.name}")


def _check_graph(steps: list[Step], loops: list[Loop]) -> None:
    known = {step.name for step in steps} | {loop.name for loop in loops} | {"end"}
    if not any(step.kind == "end" for step in steps):
        raise ProcedureError("error missing_end: the procedure has no End")
    for step in steps:
        _check_step_targets(step, known)
    for loop in loops:
        if loop.exit not in known and loop.exit != CONTINUE_TARGET:
            raise ProcedureError(f"error unknown_step: {loop.exit}")


def _check_step_targets(step: Step, known: set[str]) -> None:
    if step.next_step and step.next_step not in known:
        raise ProcedureError(
            f"procedure.aip:{step.next_line}: error unknown_step: {step.next_step}"
        )
    targets = [target for _label, target in step.branches]
    if step.confidence_target:
        targets.append(step.confidence_target)
    for target in targets:
        if target not in known and target != CONTINUE_TARGET:
            raise ProcedureError(f"error unknown_step: {target}")


_REQUIRES_LINE = re.compile(r"^requires(?:\s+(?P<rest>.*))?$", re.IGNORECASE)
_NAME_WORD = re.compile(r"^[A-Za-z][\w.]*$")
_VERSION_WORD = re.compile(r"^\d+(?:\.\d+)*$")


def _requires_error(number: int, message: str) -> ProcedureError:
    return ProcedureError(f"procedure.aip:{number}: error syntax_error: {message}")


def _bad_character(number: int, word: str) -> ProcedureError | None:
    bad = next((c for c in word if not (c.isalnum() or c in "._")), None)
    return None if bad is None else _requires_error(number, f"unexpected character '{bad}'")


def _parse_requires(number: int, rest: str) -> tuple[str, str]:
    words = rest.split()
    if not words:
        raise _requires_error(
            number, "expected an interpreter after 'Requires', such as 'python 3.10'"
        )
    interpreter = words[0]
    if (error := _bad_character(number, interpreter)) is not None:
        raise error
    if not _NAME_WORD.match(interpreter):
        raise _requires_error(
            number, "expected an interpreter after 'Requires', such as 'python 3.10'"
        )
    prefix = f"expected a version after 'Requires {interpreter.lower()}'"
    if not words[1:]:
        raise _requires_error(number, prefix)
    version = words[1]
    if (error := _bad_character(number, version)) is not None:
        raise error
    if not _VERSION_WORD.match(version):
        raise _requires_error(number, f"{prefix}, got '{version}'")
    if extra := words[2:]:
        raise _requires_error(
            number, f"unexpected '{extra[0]}' after 'Requires {interpreter.lower()} {version}'"
        )
    return interpreter.lower(), version


def _header_requires(lines: list[tuple[int, str]]) -> tuple[tuple[str, str], ...]:
    """The Requires lines between the Procedure line and the first step or loop."""
    found: list[tuple[str, str]] = []
    for number, line in lines:
        if _LOOP_LIKE.match(line) or _BLOCK.match(line):
            break
        required = _REQUIRES_LINE.match(line)
        if required:
            interpreter, version = _parse_requires(number, required["rest"] or "")
            if interpreter != "python":
                raise ProcedureError(
                    f"procedure.aip:{number}: error unsupported: Requires {interpreter} "
                    f"{version}: aipr runs python scripts only; write Requires python <version>"
                )
            found.append((interpreter, version))
    return tuple(found)


def parse_procedure(text: str) -> Procedure:
    """Parse procedure.aip; raises ProcedureError with an AIP diagnostic code."""
    body, variables = _split_variables(text)
    lines = [(number, line.strip()) for number, line in enumerate(body.splitlines(), 1)]
    lines = [(number, line) for number, line in lines if line and not line.startswith("#")]
    header = next((found for _, line in lines if (found := _HEADER.match(line))), None)
    if header is None:
        raise ProcedureError("error syntax_error: no Procedure header")
    requires = _header_requires(lines)
    steps, loops = _read_steps(lines, variables)
    _check_graph(steps, loops)
    return Procedure(header["name"], tuple(steps), tuple(loops), requires)


def parse_config(text: str) -> Config:
    """Parse aipr.toml into per-step gate configuration."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ProcedureError(f"aipr.toml: error syntax_error: {error}") from error
    steps = data.get("steps", {})
    if not isinstance(steps, dict) or not all(isinstance(table, dict) for table in steps.values()):
        raise ProcedureError(
            "aipr.toml: error invalid_config: steps must be a table of step tables"
        )
    return Config(
        tuple((name, _step_config(table)) for name, table in steps.items()),
        _decision_model(data.get("decision_model")),
    )


def _decision_model(model: object) -> DecisionModelConfig | None:
    if model is None:
        return None
    if (
        isinstance(model, dict)
        and set(model) == {"url", "model"}
        and isinstance(model["url"], str)
        and isinstance(model["model"], str)
        and model["url"]
        and model["model"]
    ):
        return DecisionModelConfig(model["url"], model["model"])
    raise ProcedureError(
        "aipr.toml: error invalid_config: decision_model must be a table with url and model strings"
    )


def _judge_command(table: dict[str, object]) -> str | None:
    judge = table.get("judge")
    if judge is None:
        return None
    if not isinstance(judge, str):
        raise ProcedureError("aipr.toml: error invalid_config: judge must be a command string")
    try:
        shlex.split(judge)
    except ValueError as error:
        raise ProcedureError(
            f"aipr.toml: error invalid_config: judge is not a valid command: {error}"
        ) from error
    return judge


def _step_config(table: dict[str, object]) -> StepConfig:
    checks = table.get("checks", [])
    attempts = table.get("max_attempts")
    if not isinstance(checks, list) or not all(isinstance(item, str) for item in checks):
        raise ProcedureError("aipr.toml: error invalid_config: checks must be a list of paths")
    judge = _judge_command(table)
    criteria = table.get("criteria", "")
    return StepConfig(
        checks=tuple(str(item) for item in checks),
        max_attempts=attempts if isinstance(attempts, int) else None,
        judge=judge,
        criteria=criteria if isinstance(criteria, str) else "",
    )
