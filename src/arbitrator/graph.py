from __future__ import annotations

import asyncio
import operator
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, TypedDict

from .adjudicator import DeterministicAdjudicator
from .config import Settings
from .database import ArbitrationDatabase
from .models import ArbitrationRequest, ArbitrationResponse, Critique, Dimension, Verdict
from .providers import CriticProvider, provider_from_spec


class ArbitrationState(TypedDict, total=False):
    arbitration_id: str
    request: dict[str, Any]
    started_at: float
    critiques: Annotated[list[dict[str, Any]], operator.add]
    verdict: dict[str, Any]
    elapsed_ms: float
    response: dict[str, Any]


class ArbitrationGraph:
    def __init__(self, settings: Settings, database: ArbitrationDatabase | None = None):
        self.settings = settings
        settings.ensure_dirs()
        self.database = database or ArbitrationDatabase(settings.database_path)
        self.providers = {
            Dimension.FACTUAL_ACCURACY: provider_from_spec(settings.factual_model, settings),
            Dimension.LOGICAL_CONSISTENCY: provider_from_spec(settings.logic_model, settings),
            Dimension.COMPLETENESS: provider_from_spec(settings.completeness_model, settings),
        }
        self.adjudicator = DeterministicAdjudicator(settings)
        self._compiled = self._build_langgraph()

    def _build_langgraph(self):
        try:
            from langgraph.graph import END, START, StateGraph
        except ImportError:
            return None

        builder = StateGraph(ArbitrationState)
        builder.add_node("factual_critic", self._factual_node)
        builder.add_node("logic_critic", self._logic_node)
        builder.add_node("completeness_critic", self._completeness_node)
        builder.add_node("adjudicator", self._adjudicator_node)
        builder.add_node("persist", self._persist_node)
        builder.add_edge(START, "factual_critic")
        builder.add_edge(START, "logic_critic")
        builder.add_edge(START, "completeness_critic")
        builder.add_edge("factual_critic", "adjudicator")
        builder.add_edge("logic_critic", "adjudicator")
        builder.add_edge("completeness_critic", "adjudicator")
        builder.add_edge("adjudicator", "persist")
        builder.add_edge("persist", END)
        return builder.compile()

    async def _critic(self, state: ArbitrationState, dimension: Dimension) -> ArbitrationState:
        req = ArbitrationRequest.model_validate(state["request"])
        critique = await self.providers[dimension].critique(dimension, req.output, req.prompt, req.context)
        return {"critiques": [critique.model_dump(mode="json")]}

    async def _factual_node(self, state: ArbitrationState) -> ArbitrationState:
        return await self._critic(state, Dimension.FACTUAL_ACCURACY)

    async def _logic_node(self, state: ArbitrationState) -> ArbitrationState:
        return await self._critic(state, Dimension.LOGICAL_CONSISTENCY)

    async def _completeness_node(self, state: ArbitrationState) -> ArbitrationState:
        return await self._critic(state, Dimension.COMPLETENESS)

    async def _adjudicator_node(self, state: ArbitrationState) -> ArbitrationState:
        req = ArbitrationRequest.model_validate(state["request"])
        critiques = [Critique.model_validate(item) for item in state["critiques"]]
        verdict = self.adjudicator.decide(critiques, req.output)
        return {"verdict": verdict.model_dump(mode="json")}

    async def _persist_node(self, state: ArbitrationState) -> ArbitrationState:
        req = ArbitrationRequest.model_validate(state["request"])
        critiques = [Critique.model_validate(item) for item in state["critiques"]]
        verdict = Verdict.model_validate(state["verdict"])
        elapsed_ms = (time.perf_counter() - state["started_at"]) * 1000
        response = ArbitrationResponse(
            arbitration_id=state["arbitration_id"],
            created_at=datetime.now(timezone.utc),
            request=req,
            critiques=critiques,
            verdict=verdict,
            elapsed_ms=elapsed_ms,
        )
        self.database.save(response)
        trace_path = self.settings.trace_dir / f"{response.arbitration_id}.json"
        trace_path.write_text(response.model_dump_json(indent=2), encoding="utf-8")
        return {"elapsed_ms": elapsed_ms, "response": response.model_dump(mode="json")}

    async def _fallback_invoke(self, state: ArbitrationState) -> ArbitrationState:
        factual, logic, completeness = await asyncio.gather(
            self._factual_node(state),
            self._logic_node(state),
            self._completeness_node(state),
        )
        state["critiques"] = factual["critiques"] + logic["critiques"] + completeness["critiques"]
        state.update(await self._adjudicator_node(state))
        state.update(await self._persist_node(state))
        return state

    async def arbitrate(self, request: ArbitrationRequest) -> ArbitrationResponse:
        state: ArbitrationState = {
            "arbitration_id": str(uuid.uuid4()),
            "request": request.model_dump(mode="json"),
            "started_at": time.perf_counter(),
            "critiques": [],
        }
        final = await self._compiled.ainvoke(state) if self._compiled else await self._fallback_invoke(state)
        return ArbitrationResponse.model_validate(final["response"])
