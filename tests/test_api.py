from pathlib import Path
from fastapi.testclient import TestClient

import arbitrator.api as api_module
from arbitrator.config import Settings
from arbitrator.service import ArbitrationService


def test_api_arbitrate(tmp_path: Path):
    api_module.get_service.cache_clear()
    service = ArbitrationService(Settings(database_path=tmp_path/"db.sqlite", trace_dir=tmp_path/"traces"))
    api_module.get_service = lambda: service
    client = TestClient(api_module.app)
    response = client.post("/v1/arbitrate", json={"output": "The capital of Australia is Sydney."})
    assert response.status_code == 200
    assert response.json()["verdict"]["status"] == "reject"
