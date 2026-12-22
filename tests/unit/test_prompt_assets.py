from aipr.execution.agent_step import build_prompt
from aipr.model import Step


def _agent_step(instruction: str) -> Step:
    return Step(
        name="reply",
        kind="agent",
        instruction=instruction,
        assets=(("policy", "Refund in 5 days."),),
    )


def test_prompt_substitutes_asset_content_by_name() -> None:
    prompt = build_prompt(_agent_step("Policy: {assets[policy]}"), {}, None)

    assert "Policy: Refund in 5 days." in prompt


def test_prompt_keeps_an_unknown_asset_reference() -> None:
    prompt = build_prompt(_agent_step("Policy: {assets[other]}"), {}, None)

    assert "Policy: {assets[other]}" in prompt
