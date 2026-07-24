<div align="center">

# LLM Output Arbitration

### Multi-Agent Quality Control for AI-Generated Responses

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Fan--out%20Workflow-111827?style=for-the-badge)](ARCHITECTURE.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi&logoColor=white)](http://localhost:8200/docs)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](docker-compose.yml)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

</div>

---

## Overview

This system accepts an LLM-generated output and sends it to three independent critics:

- **Factual Accuracy Critic** — checks factual claims, unsupported numbers, and internal factual contradictions.
- **Logical Consistency Critic** — checks premise support, contradictions, circular reasoning, and invalid inference.
- **Completeness Critic** — checks whether every part of the original request is addressed.

A LangGraph adjudicator merges their structured critiques into one verdict with an overall score, agreement score, confidence, actionable corrections, and inline issue evidence.

## Core features

| Feature | Description |
|---|---|
| Parallel critic graph | LangGraph fan-out to three specialised critic nodes |
| Structured output | Pydantic schemas with Instructor provider integration |
| Multi-provider execution | OpenAI, Anthropic, Ollama, or offline deterministic critics |
| Adjudication | Weighted scores, issue merging, critic agreement, and confidence |
| API | Single, batch, history, and analytics endpoints |
| Audit trail | SQLite metadata plus complete JSON trace files |
| Verdict explorer | Streamlit annotations, critic comparison, batch table, and analytics |
| Local execution | Fully usable without a paid API |
| Containerisation | API, dashboard, and optional Ollama services |

## Architecture

```mermaid
flowchart LR
  A[Prompt + output + context] --> B[LangGraph]
  B --> C[Accuracy critic]
  B --> D[Logic critic]
  B --> E[Completeness critic]
  C --> F[Adjudicator]
  D --> F
  E --> F
  F --> G[Verdict + evidence]
  G --> H[(SQLite + JSON traces)]
  G --> I[FastAPI]
  I --> J[Streamlit explorer]
```

## Project structure

```text
llm-output-arbitration-system/
├── dashboard/               # interactive verdict explorer
├── data/                    # sample cases and runtime audit data
├── scripts/                 # load demonstration
├── src/arbitrator/          # critics, graph, adjudicator, API and database
├── tests/                   # unit and end-to-end tests
├── Dockerfile
├── docker-compose.yml
├── ARCHITECTURE.md
├── GITHUB_SETUP.md
└── pyproject.toml
```

## Run on Windows

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,dashboard]"
Copy-Item .env.example .env
pytest -q
arbitrator serve
```

Open the API documentation:

```text
http://localhost:8200/docs
```

In another PowerShell window:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run dashboard/app.py
```

Open:

```text
http://localhost:8501
```

## Run the four demonstration cases

```powershell
arbitrator demo
```

The cases cover a planted factual error, an invalid logical conclusion, an incomplete response, and a clean response.

Seed analytics with repeated runs:

```powershell
arbitrator seed-demo --count 40
```

## API

### Single arbitration

```http
POST /v1/arbitrate
```

```json
{
  "prompt": "What is the capital of Australia?",
  "output": "The capital of Australia is Sydney.",
  "context": null
}
```

### Batch arbitration

```http
POST /v1/arbitrate/batch
```

### Retrieve a verdict

```http
GET /v1/arbitrations/{arbitration_id}
```

### History and analytics

```http
GET /v1/arbitrations
GET /v1/analytics
```

## Configure real models

Each critic can use a different provider. Update `.env`:

```env
FACTUAL_MODEL=openai/gpt-4.1-mini
LOGIC_MODEL=anthropic/claude-sonnet-4-5
COMPLETENESS_MODEL=ollama/qwen2.5:1.5b

OPENAI_API_KEY=your_key
ANTHROPIC_API_KEY=your_key
OLLAMA_BASE_URL=http://localhost:11434
```

Instructor enforces the Pydantic critique schema for OpenAI and Anthropic. Ollama receives the same schema through its JSON-schema response format.

## Docker

Start the API and dashboard in offline mode:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Start the optional local Ollama service as well:

```powershell
docker compose --profile local-llm up --build
```

After the model is pulled, set:

```env
COMPLETENESS_MODEL=ollama/qwen2.5:1.5b
OLLAMA_BASE_URL=http://ollama:11434
```

## Analytics

The system tracks:

- issue counts and average scores per critic;
- severity distribution;
- overall score and confidence;
- critic agreement;
- clean, review, and reject rates;
- frequently recurring issue descriptions.

## Security and limitations

- Do not send confidential content to cloud providers without approval.
- Offline mock critics are deterministic demonstrations, not external fact-checking systems.
- Factual verification quality depends on supplied context or the selected provider's capabilities.
- A `clean` verdict means no critic found a material issue; it is not an absolute guarantee of truth.
- Request sizes and batch concurrency are bounded by Pydantic validation.

## License

[MIT](LICENSE)
