import pytest

from arbitrator.models import Dimension
from arbitrator.providers import MockCriticProvider


@pytest.mark.asyncio
async def test_factual_critic_detects_planted_error():
    critic = MockCriticProvider()
    result = await critic.critique(Dimension.FACTUAL_ACCURACY, "The capital of Australia is Sydney.", None, None)
    assert result.score <= 3
    assert any(issue.severity.value == "critical" for issue in result.issues)


@pytest.mark.asyncio
async def test_logic_critic_detects_invalid_inference():
    critic = MockCriticProvider()
    result = await critic.critique(Dimension.LOGICAL_CONSISTENCY, "All cats are animals. Some animals are dogs. Therefore all cats are dogs.", None, None)
    assert result.issues


@pytest.mark.asyncio
async def test_completeness_critic_uses_prompt_parts():
    critic = MockCriticProvider()
    result = await critic.critique(Dimension.COMPLETENESS, "REST uses endpoints.", "Compare REST and GraphQL and recommend one.", None)
    assert result.score < 5
