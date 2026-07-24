from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class Dimension(StrEnum):
    FACTUAL_ACCURACY = "accuracy"
    LOGICAL_CONSISTENCY = "logic"
    COMPLETENESS = "completeness"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class VerdictStatus(StrEnum):
    CLEAN = "clean"
    REVIEW = "review"
    REJECT = "reject"


class Issue(BaseModel):
    quote: str = Field(description="Exact or near-exact excerpt from the assessed output")
    problem: str
    severity: Severity
    recommendation: str
    evidence: list[str] = Field(default_factory=list)


class Critique(BaseModel):
    dimension: Dimension
    score: int = Field(ge=1, le=5)
    issues: list[Issue] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    rationale: str
    provider: str = "unknown"
    model: str = "unknown"
    latency_ms: float = 0


class MergedIssue(BaseModel):
    quote: str
    problem: str
    severity: Severity
    recommendation: str
    dimensions: list[Dimension]
    critic_confidence: float = Field(ge=0, le=1)
    evidence: list[str] = Field(default_factory=list)


class Verdict(BaseModel):
    status: VerdictStatus
    overall_score: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    agreement_score: float = Field(ge=0, le=1)
    summary: str
    issues: list[MergedIssue] = Field(default_factory=list)
    validated_claims: list[str] = Field(default_factory=list)
    actionable_callouts: list[str] = Field(default_factory=list)


class ArbitrationRequest(BaseModel):
    output: str = Field(min_length=1, max_length=50000)
    prompt: str | None = Field(default=None, max_length=20000)
    context: str | None = Field(default=None, max_length=50000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ArbitrationResponse(BaseModel):
    arbitration_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request: ArbitrationRequest
    critiques: list[Critique]
    verdict: Verdict
    elapsed_ms: float


class BatchArbitrationRequest(BaseModel):
    items: list[ArbitrationRequest] = Field(min_length=1, max_length=100)
    max_concurrency: int = Field(default=4, ge=1, le=20)


class BatchArbitrationResponse(BaseModel):
    batch_id: str
    items: list[ArbitrationResponse]
    elapsed_ms: float


class Analytics(BaseModel):
    total_arbitrations: int = 0
    average_overall_score: float = 0
    average_confidence: float = 0
    clean_rate: float = 0
    review_rate: float = 0
    reject_rate: float = 0
    critic_issue_counts: dict[str, int] = Field(default_factory=dict)
    critic_average_scores: dict[str, float] = Field(default_factory=dict)
    severity_counts: dict[str, int] = Field(default_factory=dict)
    issue_type_counts: dict[str, int] = Field(default_factory=dict)
    agreement_rate: float = 0
    overruling_rate: dict[str, float] = Field(default_factory=dict)
