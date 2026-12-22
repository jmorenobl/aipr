"""Acceptance tests of features/api.feature: aipr.api called in-process with in-memory ports."""

import json
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenario, then, when

from aipr import api

FEATURE = "../../features/api.feature"

JSON_SCALAR = r'true|false|null|-?\d+(?:\.\d+)?|"[^"]*"'
ERROR_TYPES: dict[str, type[Exception]] = {"RuntimeError": RuntimeError}


@scenario(FEATURE, "A run returns its result and keeps the run id it was given")
def test_api_001() -> None: ...


@scenario(FEATURE, "A run that fails is a result with its code and its step, not an exception")
def test_api_002() -> None: ...


@scenario(FEATURE, "A loop that fails names the loop, not a step")
def test_api_003() -> None: ...


@scenario(FEATURE, "Inputs that do not fit Start are refused before the run starts")
def test_api_004() -> None: ...


@scenario(FEATURE, "A run id that is not a plain name is refused")
def test_api_005() -> None: ...


@scenario(FEATURE, "Fewer than one attempt is refused")
def test_api_006() -> None: ...


@scenario(FEATURE, "A configured judge that the caller cannot build is refused, never skipped")
def test_api_007() -> None: ...


@scenario(FEATURE, "A Decide step without a decision port is refused")
def test_api_008() -> None: ...


@scenario(FEATURE, "A folder that is not valid raises ProcedureError with its diagnostics as data")
def test_api_009() -> None: ...


@scenario(FEATURE, "A valid folder is loaded with its name, its version and its warnings")
def test_api_010() -> None: ...


@scenario(FEATURE, "Two runs at the same time in two threads do not mix their states")
def test_api_011() -> None: ...


@scenario(FEATURE, "The agent and the judge are told which step asks and which attempt it is")
def test_api_012() -> None: ...


@scenario(FEATURE, "Inside a loop the agent is told the pass")
def test_api_013() -> None: ...


@scenario(
    FEATURE, "An agent that cannot open files gets the references by their path in the procedure"
)
def test_api_014() -> None: ...


@scenario(FEATURE, "The run file says the version of its format")
def test_api_015() -> None: ...


@scenario(FEATURE, "A run file that cannot be saved raises StoreError and stops the run")
def test_api_016() -> None: ...


@scenario(FEATURE, "An unexpected error of a port comes out as it is and the last save stands")
def test_api_017() -> None: ...


@scenario(FEATURE, "The inputs Start declares are data the caller can check before a run")
def test_api_018() -> None: ...


# ---------------------------------------------------------------- the library and its ports


@dataclass
class Library:
    """What the in-memory ports of a scenario hold, and what the last call came to."""

    root: Path
    capsys: pytest.CaptureFixture[str]
    answers: dict[str, list[str]] = field(default_factory=dict)
    asked: list[api.AgentRequest] = field(default_factory=list)
    saved: dict[str, api.JsonObject] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
    first_questions: set[str] = field(default_factory=set)
    judge_reason: str | None = None
    store_fails_at: str | None = None
    raises_at: tuple[str, str] | None = None
    barrier: threading.Barrier | None = None
    result: api.RunResult | None = None
    error: Exception | None = None
    loaded: api.LoadedProcedure | None = None
    thread_errors: dict[str, Exception] = field(default_factory=dict)


class LibraryAgent:
    """Answers each step from the table, in order, and repeats the last answer."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        library = self.library
        with library.lock:
            index = sum(
                1
                for earlier in library.asked
                if (earlier.run_id, earlier.step, earlier.role)
                == (request.run_id, request.step, "agent")
            )
            library.asked.append(request)
            first = request.run_id not in library.first_questions
            library.first_questions.add(request.run_id)
        if first and library.barrier is not None:
            library.barrier.wait()
        if library.raises_at is not None and library.raises_at[0] == request.step:
            raise RuntimeError(library.raises_at[1])
        answers = library.answers.get(request.step)
        assert answers, f"the library agent has no answer for step {request.step}"
        return api.AgentReply(text=answers[min(index, len(answers) - 1)])


class LibraryJudge:
    """Rejects the first answer it is asked about, with its reason, and accepts the rest."""

    def __init__(self, library: Library, reason: str) -> None:
        self.library = library
        self.reason = reason

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        with self.library.lock:
            first = all(earlier.role != "judge" for earlier in self.library.asked)
            self.library.asked.append(request)
        verdict = (
            {"pass": False, "reason": self.reason} if first else {"pass": True, "reason": "ok"}
        )
        return api.AgentReply(text=json.dumps(verdict))


class LibraryStore:
    """Keeps a copy of every record saved, never the record the runner goes on changing."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def save(self, run_id: str, record: api.JsonObject) -> None:
        copy = json.loads(json.dumps(record))
        if (
            self.library.store_fails_at is not None
            and _last_step(copy) == self.library.store_fails_at
        ):
            raise api.StoreError(f"cannot save run {run_id}")
        with self.library.lock:
            self.library.saved[run_id] = copy


class LibraryScripts:
    def run(
        self, script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        raise AssertionError(f"the scenario says nothing about script {script}")

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 1, 2, tzinfo=UTC)

    def monotonic(self) -> float:
        return 0.0


def _last_step(record: api.JsonObject) -> object:
    trace = record.get("trace")
    if isinstance(trace, list) and trace and isinstance(trace[-1], dict):
        return trace[-1].get("step")
    return None


@pytest.fixture
def library(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Library:
    return Library(root=tmp_path, capsys=capsys)


def _ports(library: Library, *, judges: bool = True) -> api.RunPorts:
    judge = LibraryJudge(library, library.judge_reason) if library.judge_reason else None
    return api.RunPorts(
        agent=LibraryAgent(library),
        scripts=LibraryScripts(),
        store=LibraryStore(library),
        clock=FixedClock(),
        decisions=None,
        judge_for=(lambda _text: judge) if judges and judge is not None else None,
    )


def _run(
    library: Library,
    name: str,
    run_id: str,
    inputs: str,
    *,
    judges: bool = True,
    max_attempts: int = 3,
    reference_root: str | None = None,
) -> None:
    given_inputs = json.loads(inputs)
    ports = _ports(library, judges=judges)
    options = api.RunOptions(
        run_id=run_id, max_attempts=max_attempts, reference_root=reference_root
    )
    try:
        library.result = api.run(api.load(library.root / name), given_inputs, ports, options)
    except NotImplementedError:
        raise
    except Exception as error:
        library.error = error


# ---------------------------------------------------------------- Given


def _answers_by_step(table: list[list[str]]) -> dict[str, list[str]]:
    header, *rows = table
    answers: dict[str, list[str]] = {}
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        answers.setdefault(cells["step"], []).append(cells["answer"])
    return answers


@given("a library agent that gives these answers:")
def _library_agent(library: Library, datatable: list[list[str]]) -> None:
    library.answers = _answers_by_step(datatable)


@given(
    parsers.re(
        r'^a library judge that rejects the first answer with "(?P<reason>[^"]+)" '
        r"and accepts the next$"
    )
)
def _library_judge(library: Library, reason: str) -> None:
    library.judge_reason = reason


@given(parsers.re(r'^the library store fails when step "(?P<step>[^"]+)" is saved$'))
def _library_store_fails(library: Library, step: str) -> None:
    library.store_fails_at = step


@given(
    parsers.re(
        r'^the library agent raises RuntimeError "(?P<text>[^"]+)" at step "(?P<step>[^"]+)"$'
    )
)
def _library_agent_raises(library: Library, text: str, step: str) -> None:
    library.raises_at = (step, text)


# ---------------------------------------------------------------- When


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_plain(library: Library, name: str, run_id: str, docstring: str) -> None:
    _run(library, name, run_id, docstring)


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, with at most (?P<attempts>\d+) attempts, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_with_attempts(
    library: Library, name: str, attempts: str, run_id: str, docstring: str
) -> None:
    _run(library, name, run_id, docstring, max_attempts=int(attempts))


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, without judges, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_without_judges(library: Library, name: str, run_id: str, docstring: str) -> None:
    _run(library, name, run_id, docstring, judges=False)


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, without decisions, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_without_decisions(library: Library, name: str, run_id: str, docstring: str) -> None:
    _run(library, name, run_id, docstring)


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, with an empty reference root, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_with_empty_reference_root(
    library: Library, name: str, run_id: str, docstring: str
) -> None:
    _run(library, name, run_id, docstring, reference_root="")


@when(parsers.re(r'^I load "(?P<name>[^"]+)" through the library$'))
def _load(library: Library, name: str) -> None:
    try:
        library.loaded = api.load(library.root / name)
    except NotImplementedError:
        raise
    except Exception as error:
        library.error = error


def _run_in_thread(
    library: Library,
    loaded: api.LoadedProcedure,
    ports: api.RunPorts,
    cells: dict[str, str],
) -> None:
    run_id = cells["run"]
    inputs: api.JsonObject = {key: value for key, value in cells.items() if key != "run"}
    try:
        api.run(loaded, inputs, ports, api.RunOptions(run_id=run_id))
    except Exception as error:
        with library.lock:
            library.thread_errors[run_id] = error


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library in two threads with inputs:$',
    )
)
def _run_in_two_threads(library: Library, name: str, datatable: list[list[str]]) -> None:
    header, *rows = datatable
    try:
        loaded = api.load(library.root / name)
    except NotImplementedError:
        raise
    except Exception as error:
        library.error = error
        return
    library.barrier = threading.Barrier(2, timeout=5)
    ports = _ports(library)
    threads = [
        threading.Thread(
            target=_run_in_thread,
            args=(library, loaded, ports, dict(zip(header, row, strict=True))),
        )
        for row in rows
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=8)
    for error in library.thread_errors.values():
        if isinstance(error, NotImplementedError):
            raise error


# ---------------------------------------------------------------- Then: the result


def _clean(library: Library) -> None:
    assert library.error is None, f"the call raised {library.error!r}"
    assert not library.thread_errors, f"a thread raised {library.thread_errors!r}"


def _result_of(library: Library) -> api.RunResult:
    _clean(library)
    assert library.result is not None, "the run returned no result"
    return library.result


def _failure_of(library: Library) -> api.RunFailure:
    failure = _result_of(library).failure
    assert failure is not None, "the run did not fail"
    return failure


@then(
    parsers.re(
        r'^the library result has status "(?P<status>[a-z]+)" and run id "(?P<run_id>[^"]+)"$'
    )
)
def _result_status(library: Library, status: str, run_id: str) -> None:
    result = _result_of(library)
    assert (result.status, result.run_id) == (status, run_id)


@then(parsers.re(r'^the library result holds "(?P<key>[^"]+)" with "(?P<value>[^"]+)"$'))
def _result_holds(library: Library, key: str, value: str) -> None:
    held = _result_of(library).result
    assert held is not None, "the run has no result"
    assert held.get(key) == value, held


@then(parsers.re(r'^the library failure has code "(?P<code>[a-z_]+)" and step "(?P<step>[^"]+)"$'))
def _failure_at_step(library: Library, code: str, step: str) -> None:
    failure = _failure_of(library)
    assert (failure.code, failure.step, failure.loop) == (code, step, None)


@then(parsers.re(r'^the library failure has code "(?P<code>[a-z_]+)" and loop "(?P<loop>[^"]+)"$'))
def _failure_at_loop(library: Library, code: str, loop: str) -> None:
    failure = _failure_of(library)
    assert (failure.code, failure.step, failure.loop) == (code, None, loop)


@then("nothing was printed")
def _nothing_printed(library: Library) -> None:
    captured = library.capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


# ---------------------------------------------------------------- Then: errors


def _error_type(kind: str) -> type[Exception]:
    found = ERROR_TYPES.get(kind) or getattr(api, kind, None)
    assert isinstance(found, type), f"{kind} is not an error type of aipr.api"
    assert issubclass(found, Exception), f"{kind} is not an error type of aipr.api"
    return found


def _raised(library: Library, kind: str) -> Exception:
    assert library.error is not None, f"nothing was raised, the result is {library.result!r}"
    assert isinstance(library.error, _error_type(kind)), repr(library.error)
    return library.error


@then(parsers.re(r'^the library raises (?P<kind>[A-Za-z]+) containing "(?P<text>[^"]+)"$'))
def _raises_containing(library: Library, kind: str, text: str) -> None:
    assert text in str(_raised(library, kind))


@then(parsers.re(r"^the library raises (?P<kind>[A-Za-z]+)$"))
def _raises(library: Library, kind: str) -> None:
    _raised(library, kind)


def _described(items: object) -> list[tuple[object, ...]]:
    """What a diagnostic says, as a tuple, however the code spells it."""
    assert isinstance(items, tuple | list), repr(items)
    return [
        tuple(getattr(item, name, None) for name in ("severity", "code", "file", "line", "message"))
        for item in items
    ]


def _expected_diagnostics(table: list[list[str]]) -> list[tuple[object, ...]]:
    header, *rows = table
    expected: list[tuple[object, ...]] = []
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        line = int(cells["line"]) if cells["line"] else None
        expected.append(
            (cells["severity"], cells["code"], cells["file"] or None, line, cells["message"])
        )
    return expected


@then("the library raises ProcedureError with these diagnostics:")
def _raises_with_diagnostics(library: Library, datatable: list[list[str]]) -> None:
    error = _raised(library, "ProcedureError")
    assert isinstance(error, api.ProcedureError)
    assert _described(error.diagnostics) == _expected_diagnostics(datatable)


# ---------------------------------------------------------------- Then: what the ports saw


def _asked(library: Library) -> list[api.AgentRequest]:
    with library.lock:
        return list(library.asked)


def _agent_requests(library: Library, step: str) -> list[api.AgentRequest]:
    return [r for r in _asked(library) if r.step == step and r.role == "agent"]


def _first_agent_request(library: Library, step: str) -> api.AgentRequest:
    _clean(library)
    requests = _agent_requests(library, step)
    assert requests, f"the agent was never asked about step {step}"
    return requests[0]


@then("the library agent was not called")
def _agent_not_called(library: Library) -> None:
    assert _asked(library) == []


@then("the library store holds no run")
def _store_holds_no_run(library: Library) -> None:
    assert library.saved == {}


@then(parsers.re(r"^the library agent was asked (?P<count>\d+) times?$"))
def _agent_asked_times(library: Library, count: str) -> None:
    assert len([r for r in _asked(library) if r.role == "agent"]) == int(count)


@then("the library agent and judge were asked, in order:")
def _asked_in_order(library: Library, datatable: list[list[str]]) -> None:
    _clean(library)
    header, *rows = datatable
    expected = [
        (cells["run"], cells["step"], int(cells["attempt"]), cells["role"])
        for cells in (dict(zip(header, row, strict=True)) for row in rows)
    ]
    assert [(r.run_id, r.step, r.attempt, r.role) for r in _asked(library)] == expected


@then(
    parsers.re(r'^the requests of step "(?P<step>[^"]+)" had these passes, in order:$'),
)
def _requests_had_passes(library: Library, step: str, datatable: list[list[str]]) -> None:
    _clean(library)
    _header, *rows = datatable
    expected = [row[0] for row in rows]
    actual = [
        ", ".join(f"{each.loop} {each.number}" for each in request.passes)
        for request in _agent_requests(library, step)
    ]
    assert actual == expected


@then(
    parsers.re(r'^the request of step "(?P<step>[^"]+)" has the reference "(?P<path>[^"]+)"$'),
)
def _request_has_reference(library: Library, step: str, path: str) -> None:
    request = _first_agent_request(library, step)
    assert path in [reference.path for reference in request.references]


@then(parsers.re(r'^the prompt of step "(?P<step>[^"]+)" has the line:$'))
def _prompt_has_line(library: Library, step: str, docstring: str) -> None:
    request = _first_agent_request(library, step)
    assert docstring in request.prompt.splitlines(), request.prompt


# ---------------------------------------------------------------- Then: the run file


def _run_file(library: Library, run_id: str) -> api.JsonObject:
    assert not library.thread_errors, f"a thread raised {library.thread_errors!r}"
    with library.lock:
        record = library.saved.get(run_id)
    assert record is not None, f"no run file was saved for {run_id}"
    return record


def _same(actual: object, expected: object) -> bool:
    return type(actual) is type(expected) and actual == expected


@then(parsers.re(r'^the run file of "(?P<run_id>[^"]+)" has status "(?P<status>[a-z]+)"$'))
def _run_file_status(library: Library, run_id: str, status: str) -> None:
    assert _run_file(library, run_id).get("status") == status


@then(
    parsers.re(
        r'^the state in the run file of "(?P<run_id>[^"]+)" holds "(?P<key>[^"]+)" '
        r'with "(?P<value>[^"]+)"$'
    )
)
def _run_file_state(library: Library, run_id: str, key: str, value: str) -> None:
    state = _run_file(library, run_id).get("state")
    assert isinstance(state, dict), state
    assert state.get(key) == value, state


@then(
    parsers.re(
        r'^the run file of "(?P<run_id>[^"]+)" has "(?P<key>[^"]+)" with (?P<value>'
        + JSON_SCALAR
        + r")$"
    )
)
def _run_file_has(library: Library, run_id: str, key: str, value: str) -> None:
    held = _run_file(library, run_id)
    assert key in held, held
    assert _same(held[key], json.loads(value)), held[key]


@then(parsers.re(r'^the steps in the run file of "(?P<run_id>[^"]+)" are "(?P<steps>[^"]+)"$'))
def _run_file_steps(library: Library, run_id: str, steps: str) -> None:
    trace = _run_file(library, run_id).get("trace")
    assert isinstance(trace, list), trace
    names = [entry.get("step") for entry in trace if isinstance(entry, dict)]
    assert names == steps.split(", ")


# ---------------------------------------------------------------- Then: the loaded procedure


def _loaded(library: Library) -> api.LoadedProcedure:
    _clean(library)
    assert library.loaded is not None, "nothing was loaded"
    return library.loaded


@then(
    parsers.re(
        r'^the loaded procedure is named "(?P<name>[^"]+)" and has a bundle id and no config id$'
    )
)
def _loaded_identity(library: Library, name: str) -> None:
    loaded = _loaded(library)
    assert loaded.name == name
    assert loaded.bundle_id
    assert loaded.config_id is None


@then("the loaded procedure has these diagnostics:")
def _loaded_diagnostics(library: Library, datatable: list[list[str]]) -> None:
    loaded = _loaded(library)
    assert _described(loaded.warnings) == _expected_diagnostics(datatable)


@then("the loaded procedure declares these inputs, in order:")
def _loaded_inputs(library: Library, datatable: list[list[str]]) -> None:
    loaded = _loaded(library)
    header, *rows = datatable
    expected: list[tuple[object, ...]] = []
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        labels = tuple(cells["labels"].split(", ")) if cells["labels"] else ()
        expected.append((cells["name"], cells["type"], labels, cells["description"]))
    declared = loaded.inputs
    assert isinstance(declared, tuple | list), repr(declared)
    actual = [
        tuple(getattr(item, name, None) for name in ("name", "type", "labels", "description"))
        for item in declared
    ]
    assert actual == expected
