from aipr.jsonio import as_number, as_probability, parse_agent_answer, parse_object


def test_object_inside_json_code_block_is_parsed() -> None:
    assert parse_object('```json\n{"a": 1}\n```') == {"a": 1}


def test_object_inside_plain_code_block_is_parsed() -> None:
    assert parse_object('Here:\n```\n{"a": 1}\n```\nDone') == {"a": 1}


def test_code_block_without_object_is_rejected() -> None:
    assert parse_object("```\n[1]\n```") is None


def test_code_block_inside_envelope_is_unwrapped() -> None:
    envelope = '{"type": "result", "result": "```json\\n{\\"tone\\": \\"angry\\"}\\n```"}'
    assert parse_agent_answer(envelope) == {"tone": "angry"}


def test_an_integer_too_large_for_a_float_is_not_a_number() -> None:
    assert as_number(10**400) is None


def test_a_number_from_zero_to_one_is_a_probability() -> None:
    assert [as_probability(value) for value in (0, 0.5, 1)] == [0.0, 0.5, 1.0]


def test_a_number_outside_zero_to_one_or_not_finite_is_not_a_probability() -> None:
    assert [as_probability(value) for value in (-0.1, 1.1, float("nan"), True)] == [None] * 4
