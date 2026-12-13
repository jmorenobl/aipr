from aipr.graph import render_mermaid_graph, render_text_graph
from aipr.parser import parse_procedure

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


def test_parser_reads_the_script_path() -> None:
    assert parse_procedure(TRIAGE).step("escalate").script == "scripts/escalate.py"
