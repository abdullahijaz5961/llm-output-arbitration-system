# Architecture

The arbitration workflow uses a parallel fan-out/fan-in graph. Three critics independently write structured Pydantic critiques to shared graph state. The adjudicator waits for all three branches, merges overlapping findings, calculates agreement and confidence, and persists a single verdict.

```mermaid
flowchart LR
  A[LLM output] --> B[LangGraph START]
  B --> C[Factual accuracy critic]
  B --> D[Logical consistency critic]
  B --> E[Completeness critic]
  C --> F[Adjudicator]
  D --> F
  E --> F
  F --> G[Confidence-scored verdict]
  G --> H[(SQLite audit trail)]
  G --> I[Verdict explorer]
```

Critic outputs are merged with an `Annotated[list, operator.add]` reducer so parallel branches cannot overwrite one another. The default deterministic providers make the full pipeline runnable without paid APIs. Instructor-backed OpenAI and Anthropic providers and an Ollama JSON-schema provider can be selected independently for each critic.
