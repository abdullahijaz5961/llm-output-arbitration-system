from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query

from .config import Settings
from .models import (
    Analytics,
    ArbitrationRequest,
    ArbitrationResponse,
    BatchArbitrationRequest,
    BatchArbitrationResponse,
)
from .service import ArbitrationService


app = FastAPI(
    title="LLM Output Arbitration API",
    version="1.0.0",
    description="Three specialised critics and an adjudicator evaluate LLM-generated output.",
)


@lru_cache
def get_service() -> ArbitrationService:
    return ArbitrationService(Settings())


@app.get("/health")
async def health():
    return {"status": "ok", "service": "llm-output-arbitration"}


@app.post("/v1/arbitrate", response_model=ArbitrationResponse)
async def arbitrate(request: ArbitrationRequest):
    return await get_service().arbitrate(request)


@app.post("/v1/arbitrate/batch", response_model=BatchArbitrationResponse)
async def arbitrate_batch(request: BatchArbitrationRequest):
    return await get_service().batch(request)


@app.get("/v1/arbitrations/{arbitration_id}", response_model=ArbitrationResponse)
async def get_arbitration(arbitration_id: str):
    result = get_service().database.get(arbitration_id)
    if not result:
        raise HTTPException(status_code=404, detail="Arbitration not found")
    return result


@app.get("/v1/arbitrations", response_model=list[ArbitrationResponse])
async def list_arbitrations(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return get_service().database.list(limit, offset)


@app.get("/v1/analytics", response_model=Analytics)
async def analytics():
    return get_service().database.analytics()
