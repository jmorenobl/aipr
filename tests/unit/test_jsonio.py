from aipr.jsonio import parse_agent_answer, parse_object


def test_object_inside_json_code_block_is_parsed() -> None:
    assert parse_object('```json\n{"a": 1}\n```') == {"a": 1}


def test_object_inside_plain_code_block_is_parsed() -> None:
    assert parse_object('Here:\n```\n{"a": 1}\n```\nDone') == {"a": 1}


def test_code_block_without_object_is_rejected() -> None:
    assert parse_object("```\n[1]\n```") is None


def test_code_block_inside_envelope_is_unwrapped() -> None:
    envelope = '{"type": "result", "result": "```json\\n{\\"tone\\": \\"angry\\"}\\n```"}'
    assert parse_agent_answer(envelope) == {"tone": "angry"}
