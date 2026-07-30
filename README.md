# Zomato AI Restaurant Recommendation System

AI-powered restaurant recommendation service that combines structured Zomato dataset filtering with **Groq** LLM ranking and explanations.

## Prerequisites

- Python 3.11+
- [Groq API key](https://console.groq.com)

## Quick Start

### 1. Clone and create a virtual environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

Edit `.env` and set your `GROQ_API_KEY`.

### 4. Verify setup (Phase 0)

```bash
pytest tests/test_config.py -v
python -c "from src.config import settings; print(settings.groq_model, settings.data_path)"
```

## Project Structure

```
├── docs/                  # Architecture, implementation plan, edge cases
├── data/
│   ├── raw/               # Cached Hugging Face downloads
│   └── processed/         # ETL output (restaurants.parquet)
├── src/
│   ├── config.py          # Application settings
│   ├── models/            # Domain models
│   ├── data/              # Ingestion & repository
│   ├── services/          # Filter, recommend, orchestrate
│   ├── llm/               # Groq client & prompts
│   └── api/               # FastAPI routes
├── prompts/               # Versioned LLM prompt templates
├── scripts/               # ETL and utility scripts
└── tests/                 # Test suite
```

## Development Phases

| Phase | Status | Description |
|---|---|---|
| 0 | Done | Project foundation |
| 1 | Pending | Data ingestion pipeline |
| 2 | Pending | Domain models & filter layer |
| 3 | Pending | Groq recommendation engine |
| 4 | Pending | API & orchestration |
| 5 | Pending | Streamlit UI |
| 6 | Pending | Testing & deployment |

See [`docs/Implementation-plan.md`](docs/Implementation-plan.md) for the full roadmap.

## Documentation

- [`docs/context.md`](docs/context.md) — Project context and requirements
- [`docs/architecture.md`](docs/architecture.md) — System architecture
- [`docs/edge-case.md`](docs/edge-case.md) — Corner scenarios and test matrix

## License

Educational / milestone project.
