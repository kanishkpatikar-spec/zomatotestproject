# Architecture: AI-Powered Restaurant Recommendation System

> Derived from [`context.md`](../context.md) and the Zomato use-case problem statement.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architecture Principles](#2-architecture-principles)
3. [High-Level System Architecture](#3-high-level-system-architecture)
4. [Component Design](#4-component-design)
5. [Data Architecture](#5-data-architecture)
6. [LLM Integration Architecture](#6-llm-integration-architecture)
7. [API Design](#7-api-design)
8. [Data Models](#8-data-models)
9. [Request Lifecycle](#9-request-lifecycle)
10. [Technology Stack](#10-technology-stack)
11. [Project Structure](#11-project-structure)
12. [Deployment Architecture](#12-deployment-architecture)
13. [Non-Functional Requirements](#13-non-functional-requirements)
14. [Error Handling & Resilience](#14-error-handling--resilience)
15. [Security & Configuration](#15-security--configuration)
16. [Testing Strategy](#16-testing-strategy)
17. [Future Extensions](#17-future-extensions)

---

## 1. Executive Summary

This system is a **hybrid recommendation engine** that combines:

- **Deterministic filtering** over a real Zomato restaurant dataset (~51,717 records, ~574 MB from Hugging Face)
- **Probabilistic reasoning** via **Groq** (hosted LLM inference) for ranking, explanation, and optional summarization

The architecture is deliberately split into two stages — **retrieve** (structured, fast, auditable) and **reason** (LLM, personalized, natural language) — so recommendations stay **grounded in real data** while still feeling human and contextual.

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐     ┌──────────────┐
│  User Input │ ──▶ │  Filter Layer    │ ──▶ │  LLM Engine     │ ──▶ │  UI Output   │
│  (prefs)    │     │  (structured DB) │     │  (rank + explain)│     │  (top picks) │
└─────────────┘     └──────────────────┘     └─────────────────┘     └──────────────┘
                              ▲
                              │
                     ┌────────┴────────┐
                     │ Data Ingestion  │
                     │ (Hugging Face)  │
                     └─────────────────┘
```

---

## 2. Architecture Principles

| Principle | Rationale |
|---|---|
| **Grounded recommendations** | Only restaurants present in the dataset may be recommended; the LLM ranks and explains, it does not invent venues. |
| **Separation of retrieval and reasoning** | Hard constraints (location, min rating, budget band) are enforced programmatically before the LLM sees any data. |
| **Structured-in, structured-out** | The LLM receives JSON candidate lists and returns JSON rankings; natural-language explanations are a field within that schema. |
| **Prompt as configuration** | Prompt templates are versioned and externalized so ranking behavior can be tuned without code changes. |
| **Progressive disclosure** | Filter aggressively first, then send a bounded candidate set to the LLM (token/cost control). |
| **Observable pipeline** | Each stage logs inputs, counts, and latency for debugging bad recommendations. |

---

## 3. High-Level System Architecture

### 3.1 Logical Layers

```mermaid
flowchart TB
    subgraph Presentation["Presentation Layer"]
        UI[Web UI / CLI]
    end

    subgraph Application["Application Layer"]
        API[REST API / Route Handler]
        VAL[Preference Validator]
        ORCH[Recommendation Orchestrator]
    end

    subgraph Domain["Domain Layer"]
        FILTER[Filter & Rank Pre-processor]
        PROMPT[Prompt Builder]
        PARSER[LLM Response Parser]
    end

    subgraph Infrastructure["Infrastructure Layer"]
        REPO[Restaurant Repository]
        LLM[Groq Client]
        CACHE[Optional Cache]
    end

    subgraph Data["Data Layer"]
        HF[(Hugging Face Dataset)]
        PROC[(Processed Store\nParquet / SQLite / In-Memory)]
    end

    UI --> API
    API --> VAL --> ORCH
    ORCH --> FILTER --> REPO
    ORCH --> PROMPT --> LLM --> PARSER
    PARSER --> ORCH
    ORCH --> API --> UI
    REPO --> PROC
    HF -->|ETL on startup or batch| PROC
    ORCH -.-> CACHE
```

### 3.2 Layer Responsibilities

| Layer | Responsibility |
|---|---|
| **Presentation** | Collect user preferences; render recommendation cards with name, cuisine, rating, cost, and AI explanation. |
| **Application** | HTTP routing, validation, orchestration, error translation. |
| **Domain** | Business rules: budget mapping, cuisine matching, candidate cap, prompt construction, response normalization. |
| **Infrastructure** | Dataset access, Groq API calls, caching, logging. |
| **Data** | Source dataset ingestion, cleaned tabular store. |

---

## 4. Component Design

### 4.1 Data Ingestion Pipeline

**Purpose:** Load, clean, normalize, and persist restaurant records from Hugging Face.

```mermaid
flowchart LR
    A[Download Dataset] --> B[Schema Discovery]
    B --> C[Field Mapping]
    C --> D[Data Cleaning]
    D --> E[Normalization]
    E --> F[Persist Processed Data]
    F --> G[Build Indexes]
```

#### Responsibilities

| Step | Action |
|---|---|
| **Download** | Fetch `ManikaSaini/zomato-restaurant-recommendation` via `datasets` library or cached local copy. |
| **Schema discovery** | Inspect columns; map to canonical internal schema (see [§8](#8-data-models)). |
| **Cleaning** | Drop/fix null ratings, normalize location strings, parse cost fields, deduplicate by name+location. |
| **Normalization** | Standardize cuisine tags (lowercase, split multi-cuisine), map cost to budget bands (`low` / `medium` / `high`). |
| **Persistence** | Save as Parquet or load into SQLite for fast filtering; keep in-memory index for small deployments. |
| **Indexing** | Pre-compute lookup keys: `location`, `cuisine`, `budget_band`, `rating`. |

#### Trigger Modes

- **Startup load (MVP):** ETL runs once on application boot; acceptable for ~52k rows.
- **Batch pre-processing (recommended):** Separate script produces `data/processed/restaurants.parquet`; app loads pre-built file.
- **Lazy cache:** Download on first run, cache to disk for subsequent runs.

---

### 4.2 User Input / Preference Capture

**Purpose:** Collect and validate constraints before any filtering or LLM call.

#### Input Fields (from context)

| Field | Type | Validation |
|---|---|---|
| `location` | string | Required; fuzzy-matched against known cities in dataset |
| `budget` | enum: `low`, `medium`, `high` | Required; maps to numeric cost ranges |
| `cuisine` | string | Optional; normalized against known cuisine vocabulary |
| `min_rating` | float (0–5) | Optional; default `0` |
| `additional_preferences` | string (free text) | Optional; passed to LLM only, not used for hard filtering |

#### Budget Band Mapping (configurable)

| Band | Example Cost Range (INR for two) |
|---|---|
| `low` | ₹0 – ₹500 |
| `medium` | ₹501 – ₹1500 |
| `high` | ₹1501+ |

> Exact thresholds should be calibrated against the actual cost distribution in the dataset during ETL.

---

### 4.3 Integration Layer (Filter & Prompt Preparation)

**Purpose:** Bridge structured data and the LLM — narrow candidates, format context.

```mermaid
flowchart TD
    P[User Preferences] --> F1[Filter by Location]
    F1 --> F2[Filter by Min Rating]
    F2 --> F3[Filter by Budget Band]
    F3 --> F4[Filter by Cuisine]
    F4 --> S[Sort by Rating / Popularity]
    S --> C[Cap Candidates e.g. top 20]
    C --> J[Serialize to JSON Context]
    J --> PB[Prompt Builder]
```

#### Filter Logic (deterministic)

```python
# Pseudocode
candidates = all_restaurants
candidates = candidates.where(location matches user.location)
candidates = candidates.where(rating >= user.min_rating)
candidates = candidates.where(budget_band == user.budget)
if user.cuisine:
    candidates = candidates.where(cuisine contains user.cuisine)
candidates = candidates.sort_by(rating, desc).take(MAX_CANDIDATES)
```

#### Design Decisions

- **Hard filters first:** Location, rating, budget, and cuisine shrink the search space before LLM invocation.
- **Candidate cap:** Send at most 15–25 restaurants to the LLM to control token usage and latency.
- **Fallback widening:** If fewer than 3 candidates remain, progressively relax soft constraints (e.g., adjacent budget band) and flag this in the response metadata.

---

### 4.4 Recommendation Engine (LLM)

**Purpose:** Rank filtered candidates, generate per-restaurant explanations, optionally summarize.

See [§6 LLM Integration Architecture](#6-llm-integration-architecture) for full detail.

**Outputs per recommendation:**

- Rank order (1 = best)
- `explanation` — why it fits user preferences
- Optional `highlights` — e.g., "great for families", "quick service"
- Optional `summary` — overall narrative across top picks

---

### 4.5 Output Display Layer

**Purpose:** Present results in a scannable, user-friendly format.

#### Recommendation Card Schema (UI)

```
┌─────────────────────────────────────────────┐
│  #1  Spice Garden                    ★ 4.6  │
│  Italian · Connaught Place, Delhi           │
│  ₹₹ · Medium budget                         │
│                                             │
│  "Perfect match for your Italian craving    │
│   in Delhi with consistently high ratings   │
│   and mid-range pricing ideal for dinner."  │
└─────────────────────────────────────────────┘
```

#### UI Modes

| Mode | Use Case |
|---|---|
| **Web app (Streamlit / React)** | Primary interactive experience |
| **CLI** | Development, demos, automated testing |
| **API-only** | Integration with other clients |

---

## 5. Data Architecture

### 5.1 Source Dataset

| Attribute | Value |
|---|---|
| Provider | Hugging Face |
| Dataset ID | `ManikaSaini/zomato-restaurant-recommendation` |
| Approx. rows | 51,717 |
| Approx. size | 574 MB |
| URL | https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation |

### 5.2 Canonical Internal Schema

After ETL, each restaurant record is normalized to:

| Field | Type | Description |
|---|---|---|
| `id` | string | Stable unique identifier (generated or from source) |
| `name` | string | Restaurant name |
| `location` | string | City / locality |
| `cuisines` | list[string] | One or more cuisine tags |
| `rating` | float | Aggregate rating (0–5) |
| `cost_for_two` | int | Estimated cost for two people (INR) |
| `budget_band` | enum | `low` \| `medium` \| `high` |
| `address` | string | Optional full address |
| `votes` | int | Optional review count / popularity signal |
| `online_order` | bool | Optional delivery availability |
| `book_table` | bool | Optional table booking |
| `raw` | object | Optional original row for audit |

### 5.3 Storage Options

| Option | Pros | Cons | Best For |
|---|---|---|---|
| **In-memory DataFrame** | Simplest; fast filters | Re-loads on restart | MVP, local dev |
| **Parquet file** | Compact, fast column reads | No ad-hoc SQL | Single-node deploy |
| **SQLite** | Queryable, portable | Slower at very large scale | Structured queries, filters |
| **PostgreSQL** | Production-grade | Operational overhead | Multi-user production |

**Recommendation for Milestone I:** Parquet on disk + in-memory DataFrame at runtime.

### 5.4 Data Flow Diagram

```mermaid
sequenceDiagram
    participant HF as Hugging Face
    participant ETL as Ingestion Pipeline
    participant Store as Processed Store
    participant Repo as Restaurant Repository
    participant Orch as Orchestrator

    HF->>ETL: Raw dataset (51k rows)
    ETL->>ETL: Clean, normalize, index
    ETL->>Store: Write restaurants.parquet
    Store->>Repo: Load on startup
    Orch->>Repo: Query by preferences
    Repo-->>Orch: Candidate list (JSON)
```

---

## 6. LLM Integration Architecture

This project uses **[Groq](https://groq.com/)** as its LLM provider. Groq exposes an OpenAI-compatible chat completions API with very low-latency inference, which suits the ranking-and-explanation workload without slowing the user-facing flow.

| Attribute | Value |
|---|---|
| **Provider** | Groq |
| **Python SDK** | `groq` |
| **API base URL** | `https://api.groq.com/openai/v1` |
| **Default model** | `llama-3.3-70b-versatile` |
| **Auth** | `GROQ_API_KEY` environment variable |

### 6.1 Design Pattern: Constrained Generation

The LLM operates as a **re-ranker and explainer**, not a search engine.

```
Input:  User preferences + bounded candidate JSON (≤25 items)
Output: Strict JSON with ranked IDs + explanations
Rule:   LLM may ONLY reference restaurant IDs present in the input
```

This prevents hallucinated restaurants — a core success criterion from `context.md`.

### 6.2 Prompt Structure

```
┌──────────────────────────────────────────┐
│ SYSTEM PROMPT                            │
│ - Role: restaurant recommendation expert │
│ - Rules: only use provided candidates    │
│ - Output: JSON schema (strict)           │
├──────────────────────────────────────────┤
│ USER PREFERENCES (structured)            │
│ - location, budget, cuisine, min_rating  │
│ - additional_preferences (free text)     │
├──────────────────────────────────────────┤
│ CANDIDATE RESTAURANTS (JSON array)       │
│ - id, name, cuisine, rating, cost, ...   │
├──────────────────────────────────────────┤
│ TASK                                     │
│ - Rank top N (e.g., 5)                   │
│ - Explain each pick                      │
│ - Optional: one-paragraph summary        │
└──────────────────────────────────────────┘
```

### 6.3 Expected LLM Response Schema

```json
{
  "summary": "Here are five highly-rated Italian spots in Delhi within your budget...",
  "recommendations": [
    {
      "restaurant_id": "abc123",
      "rank": 1,
      "explanation": "Matches your Italian preference with a 4.6 rating and mid-range pricing.",
      "highlights": ["family-friendly", "popular"]
    }
  ]
}
```

### 6.4 Anti-Hallucination Safeguards

| Safeguard | Implementation |
|---|---|
| **ID whitelist** | Post-parse validation: every `restaurant_id` must exist in the candidate set |
| **Structured output** | Request JSON output via Groq chat completions (`response_format: { "type": "json_object" }`) and validate against the expected schema |
| **Retry on invalid** | Re-prompt once with explicit correction if parsing or validation fails |
| **Deterministic fallback** | If LLM fails, return top-N by rating with template explanations |
| **No free-form restaurant names in output** | Merge LLM ranks with repository records for display fields |

### 6.5 Groq Client

```mermaid
classDiagram
    class LLMClient {
        <<interface>>
        +complete(prompt, schema) Response
    }
    class GroqClient {
        -api_key: str
        -model: str
        +complete(prompt, schema) Response
    }
    class MockLLMClient {
        +complete(prompt, schema) Response
    }

    LLMClient <|-- GroqClient
    LLMClient <|-- MockLLMClient
```

`GroqClient` wraps the official `groq` SDK and is the production implementation. A thin `LLMClient` interface keeps orchestration logic provider-agnostic; `MockLLMClient` is used in tests so CI never calls the Groq API.

#### Groq API Call (pseudocode)

```python
from groq import Groq

client = Groq(api_key=settings.groq_api_key)
response = client.chat.completions.create(
    model=settings.groq_model,  # e.g. "llama-3.3-70b-versatile"
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
    response_format={"type": "json_object"},
    temperature=0.3,
)
content = response.choices[0].message.content
```

#### Model Selection

| Model | Use Case |
|---|---|
| `llama-3.3-70b-versatile` | **Default** — best quality for ranking and explanations |
| `llama-3.1-8b-instant` | Faster, lower-cost fallback for simpler queries |

---

## 7. API Design

### 7.1 Endpoints

#### `POST /api/recommendations`

Generate personalized restaurant recommendations.

**Request body:**

```json
{
  "location": "Delhi",
  "budget": "medium",
  "cuisine": "Italian",
  "min_rating": 4.0,
  "additional_preferences": "family-friendly, quick service",
  "top_n": 5
}
```

**Response body:**

```json
{
  "query": {
    "location": "Delhi",
    "budget": "medium",
    "cuisine": "Italian",
    "min_rating": 4.0,
    "additional_preferences": "family-friendly, quick service"
  },
  "summary": "AI-generated overview of the shortlist.",
  "recommendations": [
    {
      "rank": 1,
      "restaurant": {
        "id": "abc123",
        "name": "Spice Garden",
        "cuisines": ["Italian", "Continental"],
        "location": "Delhi",
        "rating": 4.6,
        "cost_for_two": 1200,
        "budget_band": "medium"
      },
      "explanation": "Why this restaurant fits the user's preferences.",
      "highlights": ["family-friendly"]
    }
  ],
  "meta": {
    "candidates_considered": 18,
    "filters_relaxed": false,
    "llm_provider": "groq",
    "llm_model": "llama-3.3-70b-versatile",
    "latency_ms": 2340
  }
}
```

#### `GET /api/health`

Returns service status and dataset load state.

#### `GET /api/locations` (optional)

Returns distinct locations from the dataset for UI autocomplete.

#### `GET /api/cuisines` (optional)

Returns distinct cuisines for UI dropdowns.

### 7.2 Error Responses

| HTTP Code | Condition |
|---|---|
| `400` | Invalid or missing required preferences |
| `404` | No restaurants match after filtering (suggest relaxing constraints) |
| `502` | Groq API error (timeout, rate limit, or upstream failure) |
| `503` | Dataset not loaded |

---

## 8. Data Models

### 8.1 UserPreferences

```python
@dataclass
class UserPreferences:
    location: str
    budget: Literal["low", "medium", "high"]
    cuisine: str | None = None
    min_rating: float = 0.0
    additional_preferences: str | None = None
    top_n: int = 5
```

### 8.2 Restaurant

```python
@dataclass
class Restaurant:
    id: str
    name: str
    location: str
    cuisines: list[str]
    rating: float
    cost_for_two: int
    budget_band: str
    address: str | None = None
    votes: int | None = None
```

### 8.3 Recommendation

```python
@dataclass
class Recommendation:
    rank: int
    restaurant: Restaurant
    explanation: str
    highlights: list[str] = field(default_factory=list)
```

### 8.4 RecommendationResponse

```python
@dataclass
class RecommendationResponse:
    query: UserPreferences
    summary: str | None
    recommendations: list[Recommendation]
    meta: dict
```

---

## 9. Request Lifecycle

```mermaid
sequenceDiagram
    actor User
    participant UI as Presentation Layer
    participant API as API Handler
    participant Orch as Orchestrator
    participant Repo as Restaurant Repository
    participant LLM as Groq Client

    User->>UI: Enter preferences
    UI->>API: POST /api/recommendations
    API->>API: Validate input
    API->>Orch: recommend(preferences)

    Orch->>Repo: filter(preferences)
    Repo-->>Orch: candidates (≤25)

    alt No candidates
        Orch-->>API: 404 / relax filters
    end

    Orch->>Orch: Build prompt
    Orch->>LLM: complete(prompt, schema)
    LLM-->>Orch: ranked JSON

    Orch->>Orch: Validate IDs, merge with repo data
    Orch-->>API: RecommendationResponse
    API-->>UI: JSON response
    UI-->>User: Render recommendation cards
```

### Latency Budget (target)

| Stage | Target |
|---|---|
| Input validation | < 10 ms |
| Structured filtering | < 100 ms |
| Groq LLM call | 0.5–2 s (Groq low-latency inference) |
| Response assembly | < 50 ms |
| **Total** | **< 3 s P95** |

---

## 10. Technology Stack

### 10.1 Recommended Stack (Milestone I)

| Concern | Technology | Rationale |
|---|---|---|
| Language | Python 3.11+ | Rich ML/data ecosystem, Hugging Face `datasets` support |
| Data loading | `datasets`, `pandas` | Native Hugging Face integration |
| API framework | FastAPI | Lightweight, typed, auto OpenAPI docs |
| UI | Streamlit | Rapid prototyping for preference forms and result cards |
| LLM | **Groq** (`groq` SDK, `llama-3.3-70b-versatile`) | Fast inference; OpenAI-compatible API; API key via `GROQ_API_KEY` |
| Storage | Parquet + in-memory | Simple, fast for 52k rows |
| Config | `pydantic-settings` + `.env` | Typed configuration, secrets isolation |
| Testing | `pytest` | Unit + integration tests with mock LLM |

### 10.2 Alternative Stacks

| Profile | Stack |
|---|---|
| **Full-stack web** | React frontend + FastAPI backend |
| **Notebook demo** | Jupyter + Gradio |
| **Serverless** | AWS Lambda + S3 (pre-processed Parquet) + Groq API |

---

## 11. Project Structure

```
zomato-milestone-i/
├── context.md
├── docs/
│   ├── architecture.md          # this document
│   └── problemstatement.txt
├── data/
│   ├── raw/                       # optional cached HF download
│   └── processed/
│       └── restaurants.parquet    # ETL output
├── src/
│   ├── __init__.py
│   ├── main.py                    # app entrypoint (FastAPI / Streamlit)
│   ├── config.py                  # settings, env vars
│   ├── models/
│   │   ├── preferences.py
│   │   ├── restaurant.py
│   │   └── recommendation.py
│   ├── data/
│   │   ├── ingestion.py           # HF download + ETL
│   │   ├── repository.py          # filter queries
│   │   └── normalization.py       # cuisine, budget, location
│   ├── services/
│   │   ├── orchestrator.py        # end-to-end recommend()
│   │   ├── filter_service.py
│   │   └── recommendation_service.py
│   ├── llm/
│   │   ├── client.py              # GroqClient + LLMClient interface
│   │   ├── prompts.py             # template definitions
│   │   └── parser.py              # JSON parse + validate
│   └── api/
│       ├── routes.py
│       └── schemas.py             # request/response DTOs
├── prompts/
│   └── recommendation_v1.txt      # versioned prompt template
├── scripts/
│   └── run_etl.py                 # one-off data preprocessing
├── tests/
│   ├── test_filter_service.py
│   ├── test_llm_parser.py
│   └── test_orchestrator.py
├── .env.example
├── requirements.txt
└── README.md
```

---

## 12. Deployment Architecture

### 12.1 Local Development

```mermaid
flowchart LR
    DEV[Developer Machine]
    subgraph Local
        APP[FastAPI + Streamlit]
        PARQUET[(restaurants.parquet)]
        ENV[.env with API keys]
    end
    GROQ_API[Groq API]

    DEV --> APP
    APP --> PARQUET
    APP --> ENV
    APP --> GROQ_API
```

### 12.2 Production (single-container)

```mermaid
flowchart LR
    USER[User Browser] --> LB[Reverse Proxy / CDN]
    LB --> APP[App Container]
    APP --> PARQUET[(Volume: processed data)]
    APP --> GROQ[Groq API]
```

#### Deployment Checklist

- [ ] Pre-run ETL; bake `restaurants.parquet` into image or mount volume
- [ ] Set `GROQ_API_KEY` via secrets manager (never commit)
- [ ] Expose `/api/health` for readiness probes
- [ ] Set request timeout above Groq latency ceiling (e.g., 15 s)
- [ ] Enable structured logging (JSON) per pipeline stage

---

## 13. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Correctness** | 100% of displayed restaurants exist in the dataset |
| **Performance** | Filter 52k rows in < 100 ms in-memory |
| **Scalability** | Stateless API; horizontal scale behind load balancer |
| **Cost** | Cap LLM input to ≤25 candidates per request |
| **Maintainability** | Modular services; prompt templates externalized |
| **Usability** | Results show name, cuisine, rating, cost, explanation |
| **Reliability** | Graceful fallback when Groq API is unavailable |

---

## 14. Error Handling & Resilience

```mermaid
flowchart TD
    A[Recommendation Request] --> B{Valid input?}
    B -- No --> E400[400 Bad Request]
    B -- Yes --> C{Candidates found?}
    C -- No --> R[Try relaxed filters]
    R --> C2{Candidates now?}
    C2 -- No --> E404[404 No matches + suggestions]
    C2 -- Yes --> D
    C -- Yes --> D[Call LLM]
    D --> F{Valid JSON + IDs?}
    F -- No --> G[Retry once]
    G --> H{Valid now?}
    H -- No --> I[Fallback: rating-based rank + templates]
    H -- Yes --> J[Return response]
    F -- Yes --> J
    I --> J
```

| Failure | Behavior |
|---|---|
| Groq API timeout | Retry once; then fallback ranking |
| Invalid LLM JSON | Re-prompt with schema reminder; then fallback |
| Hallucinated restaurant ID | Strip invalid entries; backfill from next valid rank |
| Empty filter results | Widen budget band or drop cuisine filter; inform user in `meta` |
| Dataset not loaded | `503` with clear message |

---

## 15. Security & Configuration

### 15.1 Secrets

| Secret | Storage |
|---|---|
| `GROQ_API_KEY` | Environment variable / secrets manager |
| Hugging Face token (if needed) | Environment variable |

### 15.2 Configuration Variables

```env
# .env.example
GROQ_API_KEY=gsk_...
GROQ_MODEL=llama-3.3-70b-versatile
DATA_PATH=data/processed/restaurants.parquet
MAX_CANDIDATES=20
TOP_N_DEFAULT=5
LOG_LEVEL=INFO
```

### 15.3 Input Sanitization

- Trim and length-limit `additional_preferences` (e.g., 500 chars)
- Reject unknown `budget` enum values
- Clamp `min_rating` to [0, 5]
- Clamp `top_n` to [1, 10]

---

## 16. Testing Strategy

| Test Type | Scope | Approach |
|---|---|---|
| **Unit** | Filter logic, normalization, budget mapping | Pure functions with fixture data |
| **Unit** | LLM response parser | Sample JSON fixtures, malformed inputs |
| **Integration** | Orchestrator | Mock LLM client; verify end-to-end shape |
| **Contract** | API routes | `httpx` TestClient; validate response schema |
| **Data** | ETL | Assert row count, no null ratings in output |
| **E2E** | UI flow | Submit prefs → receive ≥1 recommendation |

### Mock LLM for CI

`MockLLMClient` returns deterministic ranked JSON so tests never call external APIs in CI.

---

## 17. Future Extensions

| Extension | Description |
|---|---|
| **Semantic search** | Embed `additional_preferences` with vector search before LLM |
| **User sessions** | Persist history; refine recommendations over multiple turns |
| **Feedback loop** | Thumbs up/down on explanations to tune prompts |
| **Multi-city trip** | Support multiple locations in one query |
| **Real-time data** | Swap static Parquet for a live Zomato API (if available) |
| **Observability** | Trace each request through filter → prompt → LLM → parse stages |
| **A/B prompt testing** | Compare `recommendation_v1` vs `v2` prompt effectiveness |

---

## Appendix A: Mapping to Context Workflow

| Context Workflow Step | Architecture Component |
|---|---|
| 1. Data Ingestion | `src/data/ingestion.py`, `scripts/run_etl.py` |
| 2. User Input | Presentation layer + `UserPreferences` model + API validation |
| 3. Integration Layer | `filter_service.py` + `prompts.py` |
| 4. Recommendation Engine | `llm/client.py` + `recommendation_service.py` |
| 5. Output Display | Streamlit/React UI + `RecommendationResponse` schema |

## Appendix B: Success Criteria Traceability

| Success Criterion (from context.md) | Architectural Guarantee |
|---|---|
| Grounded in real data | ID whitelist validation; repo merge for display fields |
| Preferences influence results | Hard filters + preference block in prompt |
| Readable LLM output | Structured JSON → templated UI cards |
| User-friendly display | Recommendation card with all required fields |

---

*Document version: 1.0 — aligned with `context.md`*
