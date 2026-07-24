from __future__ import annotations

import os
from pathlib import Path
from pydantic import BaseModel, Field


class Settings(BaseModel):
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8200"))
    database_path: Path = Field(default_factory=lambda: Path(os.getenv("DATABASE_PATH", "data/arbitrations.db")))
    trace_dir: Path = Field(default_factory=lambda: Path(os.getenv("TRACE_DIR", "data/traces")))
    factual_model: str = os.getenv("FACTUAL_MODEL", "mock/factual")
    logic_model: str = os.getenv("LOGIC_MODEL", "mock/logic")
    completeness_model: str = os.getenv("COMPLETENESS_MODEL", "mock/completeness")
    adjudicator_model: str = os.getenv("ADJUDICATOR_MODEL", "deterministic")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    anthropic_api_key: str | None = os.getenv("ANTHROPIC_API_KEY")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    request_timeout_seconds: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "120"))
    max_concurrency: int = int(os.getenv("MAX_CONCURRENCY", "6"))
    reject_score: float = float(os.getenv("REJECT_SCORE", "45"))
    review_score: float = float(os.getenv("REVIEW_SCORE", "75"))
    minimum_confidence: float = float(os.getenv("MINIMUM_CONFIDENCE", "0.55"))

    def ensure_dirs(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.trace_dir.mkdir(parents=True, exist_ok=True)
