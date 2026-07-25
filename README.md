<div align="center">

# ⚖️ LLM Output Arbitration System

### Multi-Critic Evaluation and Confidence-Scored Verdicts

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Service-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-1C3C3C?style=for-the-badge)](https://www.langchain.com/langgraph)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-F7DF1E?style=for-the-badge)](LICENSE)

**A structured evaluation system that combines independent critics into an evidence-backed final verdict.**

</div>

---

## Overview

The LLM Output Arbitration System evaluates generated answers through multiple independent specialist critics.

Factual accuracy, logical consistency, and completeness are analysed in parallel. Their findings are passed to an adjudicator that merges duplicate issues, weighs severity, measures agreement, and produces a final verdict with confidence and actionable corrections.

The system provides both individual and batch arbitration, persistent audit history, analytics, and an interactive verdict explorer.

## Arbitration Workflow

```mermaid
flowchart LR
    I[Prompt, Output, and Context] --> F[Factual Accuracy Critic]
    I --> L[Logical Consistency Critic]
    I --> C[Completeness Critic]

    F --> A[Adjudicator]
    L --> A
    C --> A

    A --> M[Issue Merging]
    M --> S[Severity Weighting]
    S --> V[Final Verdict]
    V --> DB[(Audit History)]
    DB --> D[Analytics and Verdict Explorer]
```

## Core Capabilities

| Capability | Description |
|---|---|
| Independent critics | Separate evaluation of factual accuracy, logic, and completeness |
| Parallel execution | Runs critic analysis concurrently |
| Structured findings | Returns evidence, severity, explanation, and correction |
| Issue merging | Consolidates overlapping findings from multiple critics |
| Weighted adjudication | Combines critic scores using configurable importance |
| Agreement scoring | Measures consistency between specialist conclusions |
| Confidence scoring | Estimates reliability of the final decision |
| Verdict classification | Produces `CLEAN`, `REVIEW`, or `REJECT` |
| Batch arbitration | Evaluates multiple outputs through one request |
| Audit history | Stores complete critic findings and adjudication results |
| Analytics | Tracks issue categories, severities, verdict rates, and critic behaviour |
| Interactive explorer | Presents critic evidence and final decisions side by side |

## Verdict Model

| Verdict | Meaning |
|---|---|
| `CLEAN` | No material issue was identified |
| `REVIEW` | The answer contains issues requiring human inspection |
| `REJECT` | The answer contains serious factual, logical, or completeness failures |

## Critic Responsibilities

### Factual Accuracy

- checks claims against provided context;
- identifies unsupported or incorrect statements;
- provides evidence and suggested corrections.

### Logical Consistency

- identifies contradictions;
- evaluates whether conclusions follow from premises;
- detects invalid reasoning or incompatible claims.

### Completeness

- checks whether all parts of the request were addressed;
- identifies missing constraints, sections, or required details;
- distinguishes concise answers from incomplete ones.

## Engineering Highlights

- LangGraph fan-out and fan-in orchestration
- Pydantic structured-output contracts
- Concurrent critic execution
- Provider-independent critic interface
- Instructor-compatible integrations
- Ollama structured JSON-schema support
- Deterministic offline critics
- SQLite audit storage
- JSON trace archives
- FastAPI single and batch endpoints
- Streamlit verdict explorer
- Critic and severity analytics

## Technology Stack

| Layer | Technology |
|---|---|
| API | FastAPI |
| Orchestration | LangGraph |
| Validation | Pydantic |
| Structured generation | Instructor and JSON schema |
| Storage | SQLite and JSON |
| Providers | OpenAI, Anthropic, Ollama, and offline critics |
| Dashboard | Streamlit |
| Deployment | Docker Compose |
| Testing | Pytest |

## Design Principles

1. A single evaluator should not determine the final decision.
2. Critics should remain independent and specialised.
3. Every issue should include evidence and a correction.
4. Disagreement between critics should reduce confidence.
5. Arbitration decisions must remain auditable.

## Security

- Prompts, outputs, and context may contain sensitive information.
- Provider credentials are loaded from environment variables.
- Stored arbitration traces should be access-controlled.
- Sensitive inputs should be redacted before external model evaluation.

## License

This project is licensed under the [MIT License](LICENSE).

<div align="center">

**LLM Output Arbitration — structured review for outputs that require more than a single score.**

</div>
