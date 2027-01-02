from aipr.language.parser import parse_procedure
from aipr.model import Config, JsonObject, Procedure, Step, StepConfig
from aipr.views.graph import graph_data, render_mermaid_graph, render_text_graph

TRIAGE = """Procedure triage "Escalate."

Start "Input." {
  message: string "A message."
  Next_Step classify
}

Task_Agent classify "Classify {message}." {
  Read message
  Produce tone: choice [angry, calm] "The tone."
  Next_Step by_tone
}

Route On by_tone "Branch." {
  Read tone
  angry -> escalate
  calm -> end
}

Execute escalate "Ticket." {
  Read message
  Run_Script scripts/escalate.py
  Produce ticket_id: integer "The ticket."
  Next_Step end
}

End "Done." {
  Read ticket_id
}
"""


def test_graph_names_agent_step_with_its_next_step() -> None:
    assert "classify [agent] -> by_tone" in render_text_graph(parse_procedure(TRIAGE)).splitlines()


def test_graph_lists_every_branch_of_a_route() -> None:
    lines = render_text_graph(parse_procedure(TRIAGE)).splitlines()
    assert "by_tone [route] angry -> escalate, calm -> end" in lines


def test_graph_names_script_step_kind() -> None:
    assert "escalate [script] -> end" in render_text_graph(parse_procedure(TRIAGE)).splitlines()


def test_graph_shows_a_step_without_flow_bare() -> None:
    assert "end [end]" in render_text_graph(parse_procedure(TRIAGE)).splitlines()


def test_mermaid_starts_with_flowchart_header() -> None:
    assert render_mermaid_graph(parse_procedure(TRIAGE)).startswith("flowchart TD")


def test_mermaid_draws_plain_edge() -> None:
    assert "    classify --> by_tone" in render_mermaid_graph(parse_procedure(TRIAGE)).splitlines()


def test_mermaid_labels_branch_edges() -> None:
    lines = render_mermaid_graph(parse_procedure(TRIAGE)).splitlines()
    assert "    by_tone -->|angry| escalate" in lines


def test_mermaid_draws_the_end_as_a_node_named_end() -> None:
    lines = render_mermaid_graph(parse_procedure(TRIAGE)).splitlines()
    assert "    escalate --> End" in lines
    assert "    by_tone -->|calm| End" in lines
    assert "    End([end])" in lines


def test_mermaid_never_uses_the_end_id() -> None:
    assert "--> end" not in render_mermaid_graph(parse_procedure(TRIAGE))


def _loop_procedure(header: str) -> str:
    return f"""Procedure p "Loops."

Start "Input." {{
  draft: string "The draft."
  items: list "The items."
  Next_Step lp
}}

Loop lp {header} {{
  Task_Agent body "Work." {{
    Read draft
    Produce draft: string "The draft."
    Continue
  }}

  Next_Step end
}}

End "Done." {{
  Read draft
}}
"""


def test_text_graph_writes_a_times_loop_before_its_first_step() -> None:
    lines = render_text_graph(parse_procedure(_loop_procedure("3 Times"))).splitlines()
    assert lines[1:3] == ["lp [loop] 3 Times -> body, exit -> end", "body [agent] -> lp"]


def test_text_graph_labels_an_until_loop_with_else_exit() -> None:
    source = _loop_procedure("Until draft, At_Most 2, Else_Exit")
    text = render_text_graph(parse_procedure(source))
    assert "lp [loop] Until draft, At_Most 2, Else_Exit -> body, exit -> end" in text


def test_text_graph_labels_an_over_loop() -> None:
    text = render_text_graph(parse_procedure(_loop_procedure("Over items As item, At_Most 4")))
    assert "lp [loop] Over items As item, At_Most 4 -> body, exit -> end" in text


def test_mermaid_draws_an_exit_to_end_from_a_loop() -> None:
    lines = render_mermaid_graph(parse_procedure(_loop_procedure("3 Times"))).splitlines()
    assert "    lp -->|exit| End" in lines
    assert "    End([end])" in lines


NESTED = """Procedure nest "Nested."

Start "Input." {
  topic: string "The topic."
  Next_Step outer
}

Loop outer 2 Times {
  Loop inner 2 Times {
    Task_Agent work "Work." {
      Read topic
      Produce draft: string "The draft."
      Continue
    }

    Continue
  }

  Next_Step end
}

End "Done." {
  Read topic
}
"""


def test_text_graph_points_a_nested_continue_exit_at_the_outer_loop() -> None:
    lines = render_text_graph(parse_procedure(NESTED)).splitlines()
    assert "inner [loop] 2 Times -> work, exit -> outer" in lines


def test_text_graph_writes_the_outer_loop_first_and_points_it_at_the_inner_loop() -> None:
    lines = render_text_graph(parse_procedure(NESTED)).splitlines()
    assert lines.index("outer [loop] 2 Times -> inner, exit -> end") < lines.index(
        "inner [loop] 2 Times -> work, exit -> outer"
    )


def test_mermaid_points_the_outer_loop_head_at_the_inner_loop() -> None:
    lines = render_mermaid_graph(parse_procedure(NESTED)).splitlines()
    assert "    outer --> inner" in lines


def test_mermaid_points_a_nested_continue_exit_at_the_outer_loop() -> None:
    lines = render_mermaid_graph(parse_procedure(NESTED)).splitlines()
    assert "    inner -->|exit| outer" in lines


def test_mermaid_declares_the_inner_subgraph_inside_the_outer_one() -> None:
    lines = [line.strip() for line in render_mermaid_graph(parse_procedure(NESTED)).splitlines()]
    start = lines.index('subgraph Loop_outer ["Loop outer"]')
    assert lines[start : start + 7] == [
        'subgraph Loop_outer ["Loop outer"]',
        'outer{{"2 Times"}}',
        'subgraph Loop_inner ["Loop inner"]',
        'inner{{"2 Times"}}',
        "work",
        "end",
        "end",
    ]


def test_parser_reads_the_script_path() -> None:
    assert parse_procedure(TRIAGE).step("escalate").script == "scripts/escalate.py"


def test_graph_data_names_the_procedure_and_its_format_version() -> None:
    data = graph_data(parse_procedure(TRIAGE), Config())
    assert (data["format_version"], data["name"]) == (1, "triage")


def _node(step: str, config: Config) -> JsonObject:
    nodes = graph_data(parse_procedure(TRIAGE), config)["nodes"]
    assert isinstance(nodes, list)
    return next(each for each in nodes if isinstance(each, dict) and each["id"] == step)


def test_graph_data_gives_an_agent_step_only_the_type_gate_without_config() -> None:
    node = _node("classify", Config())
    assert (node["gates"], node["checks"], node["judge"]) == (["type"], [], None)


def test_graph_data_lists_checks_and_judge_gates_in_the_order_they_run() -> None:
    settings = StepConfig(checks=("scripts/c.py",), judge="judge-model", criteria="Polite.")
    node = _node("classify", Config(steps=(("classify", settings),)))
    assert node["gates"] == ["type", "check", "judge"]
    assert (node["checks"], node["judge"], node["criteria"]) == (
        ["scripts/c.py"],
        "judge-model",
        "Polite.",
    )


def test_graph_data_says_that_an_agent_step_pauses_only_when_the_config_does() -> None:
    paused = Config(steps=(("classify", StepConfig(pause=True)),))
    assert (_node("classify", Config())["pause"], _node("classify", paused)["pause"]) == (
        False,
        True,
    )


def test_graph_data_gives_an_agent_step_the_references_it_uses_and_not_its_assets() -> None:
    step = Step(
        name="answer",
        kind="agent",
        uses=("references/faq.md", "assets/tone.md"),
        assets=(("tone", "Calm."),),
        references=(("references/faq.md", "Questions answered before."),),
    )
    nodes = graph_data(Procedure(name="p", steps=(step,)), Config())["nodes"]
    assert isinstance(nodes, list)
    assert isinstance(nodes[0], dict)
    assert nodes[0]["references"] == ["references/faq.md"]


def test_graph_data_gives_a_script_step_its_script_and_no_gates() -> None:
    node = _node("escalate", Config())
    assert (node["script"], node["arguments"]) == ("scripts/escalate.py", [])
    assert "gates" not in node


def test_graph_data_labels_a_branch_edge_with_its_answer() -> None:
    edges = graph_data(parse_procedure(TRIAGE), Config())["edges"]
    assert {"from": "by_tone", "to": "end", "kind": "branch", "label": "calm"} in edges


def test_graph_data_points_a_nested_continue_exit_at_the_parent_loop() -> None:
    edges = graph_data(parse_procedure(NESTED), Config())["edges"]
    assert {"from": "inner", "to": "outer", "kind": "exit", "label": None} in edges


def test_graph_data_names_the_parent_of_a_nested_loop() -> None:
    loops = graph_data(parse_procedure(NESTED), Config())["loops"]
    inner = {"id": "inner", "form": "times", "label": "2 Times", "at_most": 2, "parent": "outer"}
    inner |= dict.fromkeys(("until", "items", "item", "collect", "into"))
    assert inner in loops


def test_graph_data_lists_an_outer_loop_first_when_the_file_is_one_line() -> None:
    loops = graph_data(parse_procedure(" ".join(NESTED.split())), Config())["loops"]
    assert isinstance(loops, list)
    assert [loop["id"] for loop in loops if isinstance(loop, dict)] == ["outer", "inner"]
