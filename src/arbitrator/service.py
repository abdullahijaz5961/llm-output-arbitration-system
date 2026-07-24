from __future__ import annotations

import asyncio
import time
import uuid

from .config import Settings
from .database import ArbitrationDatabase
from .graph import ArbitrationGraph
from .models import (
    ArbitrationRequest,
    ArbitrationResponse,
    BatchArbitrationRequest,
    BatchArbitrationResponse,
)


class ArbitrationService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.settings.ensure_dirs()
        self.database = ArbitrationDatabase(self.settings.database_path)
        self.graph = ArbitrationGraph(self.settings, self.database)

    async def arbitrate(self, request: ArbitrationRequest) -> ArbitrationResponse:
        return await self.graph.arbitrate(request)

    async def batch(self, request: BatchArbitrationRequest) -> BatchArbitrationResponse:
        started = time.perf_counter()
        semaphore = asyncio.Semaphore(request.max_concurrency)

        async def run(item: ArbitrationRequest):
            async with semaphore:
                return await self.arbitrate(item)

        items = await asyncio.gather(*(run(item) for item in request.items))
        return BatchArbitrationResponse(
            batch_id=str(uuid.uuid4()),
            items=list(items),
            elapsed_ms=(time.perf_counter() - started) * 1000,
        )
