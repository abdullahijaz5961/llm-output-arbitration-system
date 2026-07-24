import pytest

from arbitrator.config import Settings
from arbitrator.models import ArbitrationRequest
from arbitrator.service import ArbitrationService


@pytest.mark.asyncio
async def test_end_to_end_arbitration_persists(tmp_path):
    settings = Settings(database_path=tmp_path/"arbitrations.db", trace_dir=tmp_path/"traces")
    service = ArbitrationService(settings)
    result = await service.arbitrate(ArbitrationRequest(prompt="What is the capital of Australia?", output="The capital of Australia is Sydney."))
    assert result.verdict.status.value == "reject"
    assert len(result.critiques) == 3
    loaded = service.database.get(result.arbitration_id)
    assert loaded is not None
