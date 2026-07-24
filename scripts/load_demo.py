import asyncio
import json
from pathlib import Path

from arbitrator.models import ArbitrationRequest, BatchArbitrationRequest
from arbitrator.service import ArbitrationService

async def main():
    cases = json.loads((Path(__file__).resolve().parents[1] / "data" / "sample_cases.json").read_text())
    service = ArbitrationService()
    request = BatchArbitrationRequest(items=[ArbitrationRequest(**cases[i % len(cases)]) for i in range(40)], max_concurrency=8)
    result = await service.batch(request)
    print({"count": len(result.items), "elapsed_ms": round(result.elapsed_ms, 2), "status_counts": {status: sum(item.verdict.status.value == status for item in result.items) for status in ["clean", "review", "reject"]}})

if __name__ == "__main__": asyncio.run(main())
