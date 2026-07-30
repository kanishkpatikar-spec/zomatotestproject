# Implementation Plan: AI-Powered Restaurant Recommendation System

> Phasewise build plan derived from [`context.md`](./context.md) and [`architecture.md`](./architecture.md).

---

## Table of Contents

1. [Overview](#1-overview)
2. [Phase Summary](#2-phase-summary)
3. [Dependency Graph](#3-dependency-graph)
4. [Phase 0 — Project Foundation](#phase-0--project-foundation)
5. [Phase 1 — Data Ingestion Pipeline](#phase-1--data-ingestion-pipeline)
6. [Phase 2 — Domain Models & Filter Layer](#phase-2--domain-models--filter-layer)
7. [Phase 3 — Groq Recommendation Engine](#phase-3--groq-recommendation-engine)
8. [Phase 4 — API & Orchestration](#phase-4--api--orchestration)
9. [Phase 5 — Frontend Setup & Design System](#phase-5--frontend-setup--design-system)
10. [Phase 6 — Frontend Features & Integration](#phase-6--frontend-features--integration)
11. [Phase 7 — Testing, Hardening & Deployment](#phase-7--testing-hardening--deployment)
12. [Milestone Deliverables](#milestone-deliverables)
13. [Success Criteria Checklist](#success-criteria-checklist)
14. [Risk Register](#risk-register)

---

## 1. Overview

### Goal

Deliver a working Zomato-inspired restaurant recommendation application that:

1. Ingests the Hugging Face Zomato dataset (~51,717 restaurants)
2. Accepts user preferences (location, budget, cuisine, rating, extras)
3. Filters candidates deterministically, then ranks and explains them via **Groq**
4. Displays top recommendations with name, cuisine, rating, cost, and AI explanation

### Implementation Strategy

Build bottom-up in seven phases after an initial foundation phase:

| Strategy | Detail |
|---|---|
| **Data first** | ETL and repository must work before any LLM integration |
| **Filter before reason** | Hard constraints in code; Groq only sees a bounded candidate set |
| **API before UI** | Validate the full pipeline via `POST /api/recommendations` before the frontend |
| **Mock in CI** | `MockLLMClient` from Phase 3 onward so tests never depend on Groq |
| **Incremental demo** | Each phase produces a runnable artifact or verifiable output |

### Technology Stack (fixed for Milestone I)

| Layer | Choice |
|---|---|
| Language (backend) | Python 3.11+ |
| Data | `datasets`, `pandas`, Parquet |
| API | FastAPI |
| Frontend | Next.js (React) |
| Styling | CSS Modules / Vanilla CSS |
| LLM | Groq (`llama-3.3-70b-versatile`) |
| Config | `pydantic-settings`, `.env` |
| Tests | `pytest`, `httpx` |

---

## 2. Phase Summary

| Phase | Name | Primary Output | Est. Duration |
|---|---|---|---|
| **0** | Project Foundation | Repo scaffold, config, dependencies | 0.5–1 day |
| **1** | Data Ingestion Pipeline | `restaurants.parquet`, ETL script | 1–2 days |
| **2** | Domain Models & Filter Layer | Repository + filter service + unit tests | 1–2 days |
| **3** | Groq Recommendation Engine | Prompt, Groq client, parser, fallback | 1–2 days |
| **4** | API & Orchestration | FastAPI endpoints, orchestrator | 1 day |
| **5** | Frontend Setup & Design System | Next.js scaffold, layout, design tokens, reusable components | 1–2 days |
| **6** | Frontend Features & Integration | Preference form, recommendation cards, API integration, polish | 2–3 days |
| **7** | Testing, Hardening & Deployment | Full test suite, README, deploy-ready app | 1–2 days |

**Total estimated effort:** 8.5–14 days (single developer)

---

## 3. Dependency Graph

```mermaid
flowchart LR
    P0[Phase 0\nFoundation] --> P1[Phase 1\nData Ingestion]
    P1 --> P2[Phase 2\nFilter Layer]
    P2 --> P3[Phase 3\nGroq Engine]
    P3 --> P4[Phase 4\nAPI]
    P4 --> P5[Phase 5\nFrontend Setup]
    P5 --> P6[Phase 6\nFrontend Features]
    P4 --> P7[Phase 7\nTesting & Deploy]
    P6 --> P7
```

| Phase | Blocked By | Unblocks |
|---|---|---|
| 0 | — | 1, 2 (partial) |
| 1 | 0 | 2 |
| 2 | 1 | 3, 4 (partial) |
| 3 | 2 | 4 |
| 4 | 3 | 5, 7 |
| 5 | 4 | 6 |
| 6 | 5 | 7 |
| 7 | 4, 6 | Final delivery |

---

## Phase 0 — Project Foundation

### Goal

Establish project structure, dependencies, configuration, and development conventions so all later phases share a consistent base.

### Prerequisites

- Python 3.11+ installed
- Git repository initialized
- Groq API key obtained ([console.groq.com](https://console.groq.com))

### Tasks

- [ ] **0.1** Create directory structure per `architecture.md` §11
- [ ] **0.2** Add `requirements.txt` with pinned core dependencies:
  - `fastapi`, `uvicorn`, `streamlit`
  - `datasets`, `pandas`, `pyarrow`
  - `groq`, `pydantic`, `pydantic-settings`, `python-dotenv`
  - `pytest`, `httpx` (dev)
- [ ] **0.3** Create `.env.example` with `GROQ_API_KEY`, `GROQ_MODEL`, `DATA_PATH`, `MAX_CANDIDATES`, `TOP_N_DEFAULT`
- [ ] **0.4** Implement `src/config.py` using `pydantic-settings`
- [ ] **0.5** Add `.gitignore` (`.env`, `data/raw/`, `__pycache__/`, `.venv/`)
- [ ] **0.6** Create empty package stubs: `src/models/`, `src/data/`, `src/services/`, `src/llm/`, `src/api/`
- [ ] **0.7** Add `README.md` skeleton with setup instructions

### Files to Create

```
src/config.py
requirements.txt
.env.example
.gitignore
README.md
src/__init__.py
data/raw/.gitkeep
data/processed/.gitkeep
```

### Acceptance Criteria

- [ ] `pip install -r requirements.txt` succeeds in a fresh virtual environment
- [ ] `src/config.py` loads settings from `.env` without errors
- [ ] Project structure matches `architecture.md` §11

### Maps To

| Source | Section |
|---|---|
| context.md | Key Technical Components (scaffold) |
| architecture.md | §10 Technology Stack, §11 Project Structure, §15 Configuration |

---

## Phase 1 — Data Ingestion Pipeline

### Goal

Download the Hugging Face Zomato dataset, clean and normalize it, and persist a processed Parquet file the application can load at runtime.

**Context workflow step:** 1. Data Ingestion

### Prerequisites

- Phase 0 complete
- Network access to Hugging Face

### Tasks

- [ ] **1.1** Implement `scripts/run_etl.py` as the standalone ETL entrypoint
- [ ] **1.2** Implement `src/data/ingestion.py`:
  - Load `ManikaSaini/zomato-restaurant-recommendation` via `datasets`
  - Inspect raw schema and document field mapping
- [ ] **1.3** Implement `src/data/normalization.py`:
  - Normalize location strings (trim, title-case cities)
  - Parse `cost_for_two` to integer INR
  - Split multi-cuisine strings into `list[str]`
  - Map cost to `budget_band` (`low` / `medium` / `high`) — calibrate thresholds from data distribution
  - Generate stable `id` per record (hash or index-based)
- [ ] **1.4** Data cleaning rules:
  - Drop rows with null or invalid ratings
  - Deduplicate by `name` + `location`
  - Handle missing optional fields gracefully
- [ ] **1.5** Write output to `data/processed/restaurants.parquet`
- [ ] **1.6** Log ETL stats: row count in/out, null counts, budget band distribution
- [ ] **1.7** Add `tests/test_etl.py` — assert output row count > 0, required columns present, no null ratings

### Files to Create / Modify

```
scripts/run_etl.py
src/data/ingestion.py
src/data/normalization.py
tests/test_etl.py
data/processed/restaurants.parquet   (generated)
```

### Acceptance Criteria

- [ ] `python scripts/run_etl.py` completes without error
- [ ] Parquet contains canonical schema: `id`, `name`, `location`, `cuisines`, `rating`, `cost_for_two`, `budget_band`
- [ ] Row count is close to source (~51k after cleaning)
- [ ] ETL is re-runnable (idempotent overwrite of Parquet)
- [ ] Budget bands are populated for all records

### Validation Commands

```bash
python scripts/run_etl.py
python -c "import pandas as pd; df=pd.read_parquet('data/processed/restaurants.parquet'); print(df.shape, df.columns.tolist())"
pytest tests/test_etl.py -v
```

### Maps To

| Source | Section |
|---|---|
| context.md | §1 Data Ingestion, Data Source |
| architecture.md | §4.1 Data Ingestion, §5 Data Architecture |

### Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Dataset schema differs from assumptions | Inspect columns in 1.2 before writing mapping logic |
| Large download (574 MB) | Cache to `data/raw/`; document one-time download in README |
| Cost field format inconsistent | Add robust parsing with fallback in normalization |

---

## Phase 2 — Domain Models & Filter Layer

### Goal

Define typed data models, load processed data into a repository, and implement deterministic filtering that narrows restaurants before any Groq call.

**Context workflow steps:** 2. User Input (models), 3. Integration Layer (filtering)

### Prerequisites

- Phase 1 complete (`restaurants.parquet` exists)

### Tasks

- [ ] **2.1** Implement domain models in `src/models/`:
  - `preferences.py` → `UserPreferences`
  - `restaurant.py` → `Restaurant`
  - `recommendation.py` → `Recommendation`, `RecommendationResponse`
- [ ] **2.2** Implement `src/data/repository.py`:
  - Load Parquet into in-memory DataFrame on init
  - Expose `get_all()`, `get_by_id()`, `get_locations()`, `get_cuisines()`
- [ ] **2.3** Implement `src/services/filter_service.py`:
  - Filter by location (case-insensitive, partial match)
  - Filter by `min_rating`
  - Filter by `budget_band`
  - Filter by cuisine (optional, substring match in cuisine list)
  - Sort by rating (desc), then votes if available
  - Cap results at `MAX_CANDIDATES` (default 20)
- [ ] **2.4** Implement filter relaxation fallback:
  - If < 3 candidates, widen budget band or drop cuisine filter
  - Set `filters_relaxed: true` in metadata
- [ ] **2.5** Add preference validation helpers (location non-empty, budget enum, rating clamped 0–5)
- [ ] **2.6** Unit tests in `tests/test_filter_service.py`:
  - Known location returns expected count
  - Budget + rating filters work together
  - Candidate cap enforced
  - Relaxation triggers when results are sparse

### Files to Create / Modify

```
src/models/preferences.py
src/models/restaurant.py
src/models/recommendation.py
src/data/repository.py
src/services/filter_service.py
tests/test_filter_service.py
```

### Acceptance Criteria

- [ ] Repository loads Parquet in < 2 s
- [ ] Filter on `location="Bangalore"`, `budget="medium"`, `min_rating=4.0` returns ≤ `MAX_CANDIDATES` results
- [ ] All returned restaurants satisfy hard constraints (before relaxation)
- [ ] Filter stage completes in < 100 ms (in-memory)
- [ ] Unit tests pass

### Validation Commands

```bash
pytest tests/test_filter_service.py -v
python -c "
from src.data.repository import RestaurantRepository
from src.services.filter_service import FilterService
from src.models.preferences import UserPreferences
repo = RestaurantRepository('data/processed/restaurants.parquet')
fs = FilterService(repo)
prefs = UserPreferences(location='Bangalore', budget='medium', min_rating=4.0)
print(len(fs.filter(prefs)))
"
```

### Maps To

| Source | Section |
|---|---|
| context.md | §2 User Input, §3 Integration Layer |
| architecture.md | §4.2 User Input, §4.3 Integration Layer, §8 Data Models |

---

## Phase 3 — Groq Recommendation Engine

### Goal

Integrate Groq to rank filtered candidates, generate explanations and an optional summary, with anti-hallucination safeguards and a deterministic fallback.

**Context workflow step:** 4. Recommendation Engine

### Prerequisites

- Phase 2 complete (filter service returns candidates)
- `GROQ_API_KEY` set in `.env`

### Tasks

- [ ] **3.1** Create `prompts/recommendation_v1.txt` — versioned system + user prompt template
- [ ] **3.2** Implement `src/llm/prompts.py`:
  - Load template from file
  - Inject `UserPreferences` and candidate JSON
- [ ] **3.3** Implement `src/llm/client.py`:
  - `LLMClient` abstract interface
  - `GroqClient` using `groq` SDK with `response_format: json_object`
  - `MockLLMClient` returning fixed JSON for tests
- [ ] **3.4** Implement `src/llm/parser.py`:
  - Parse Groq JSON response
  - Validate `restaurant_id` against candidate whitelist
  - Strip hallucinated IDs; backfill from next valid rank
- [ ] **3.5** Implement `src/services/recommendation_service.py`:
  - Build prompt → call Groq → parse → merge with repository records
  - Retry once on invalid JSON
  - Fallback: rating-based rank + template explanations if Groq fails
- [ ] **3.6** Unit tests:
  - `tests/test_llm_parser.py` — valid JSON, malformed JSON, hallucinated IDs
  - `tests/test_recommendation_service.py` — mock Groq, verify response shape

### Prompt Checklist (`recommendation_v1.txt`)

- [ ] System role: restaurant recommendation expert
- [ ] Rule: only use provided candidate IDs
- [ ] Output schema documented in prompt
- [ ] Task: rank top N, explain each, optional summary
- [ ] Include `additional_preferences` when provided

### Expected Groq Response Shape

```json
{
  "summary": "...",
  "recommendations": [
    {
      "restaurant_id": "...",
      "rank": 1,
      "explanation": "...",
      "highlights": ["..."]
    }
  ]
}
```

### Files to Create / Modify

```
prompts/recommendation_v1.txt
src/llm/client.py
src/llm/prompts.py
src/llm/parser.py
src/services/recommendation_service.py
tests/test_llm_parser.py
tests/test_recommendation_service.py
```

### Acceptance Criteria

- [ ] Groq call returns valid JSON for a real filter result set
- [ ] 100% of `restaurant_id` values in output exist in the input candidate set
- [ ] Each recommendation includes `explanation` (non-empty string)
- [ ] Fallback path works when `MockLLMClient` simulates failure
- [ ] Groq call latency < 3 s for ≤ 20 candidates
- [ ] Unit tests pass without calling live Groq API

### Validation Commands

```bash
pytest tests/test_llm_parser.py tests/test_recommendation_service.py -v
# Manual smoke test (requires GROQ_API_KEY):
python -c "
from src.config import settings
from src.data.repository import RestaurantRepository
from src.services.filter_service import FilterService
from src.services.recommendation_service import RecommendationService
from src.llm.client import GroqClient
from src.models.preferences import UserPreferences
repo = RestaurantRepository(settings.data_path)
fs = FilterService(repo)
prefs = UserPreferences(location='Delhi', budget='medium', cuisine='North Indian', top_n=3)
candidates = fs.filter(prefs)
svc = RecommendationService(GroqClient())
result = svc.recommend(prefs, candidates)
print(result.summary)
for r in result.recommendations:
    print(r.rank, r.restaurant.name, r.explanation[:80])
"
```

### Maps To

| Source | Section |
|---|---|
| context.md | §4 Recommendation Engine |
| architecture.md | §6 LLM Integration (Groq), §14 Error Handling |

### Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Groq rate limits | Retry once; fallback to rating-based rank |
| Invalid JSON from model | Parser validation + re-prompt + fallback |
| Hallucinated restaurant names | ID whitelist; display fields from repository only |

---

## Phase 4 — API & Orchestration

### Goal

Wire all services into a single orchestrated flow and expose it via FastAPI endpoints.

**Context workflow steps:** 3. Integration Layer (orchestration), partial 5. Output Display (JSON)

### Prerequisites

- Phases 2 and 3 complete

### Tasks

- [ ] **4.1** Implement `src/services/orchestrator.py`:
  - `recommend(preferences) → RecommendationResponse`
  - Pipeline: validate → filter → Groq → merge → attach `meta` (latency, model, candidate count)
- [ ] **4.2** Implement `src/api/schemas.py` — Pydantic request/response DTOs
- [ ] **4.3** Implement `src/api/routes.py`:
  - `POST /api/recommendations`
  - `GET /api/health`
  - `GET /api/locations` (optional)
  - `GET /api/cuisines` (optional)
- [ ] **4.4** Implement `src/main.py` — FastAPI app factory, startup hook to load repository
- [ ] **4.5** Error handling per `architecture.md` §7.2:
  - `400` invalid input
  - `404` no matches
  - `502` Groq failure (after fallback exhausted)
  - `503` dataset not loaded
- [ ] **4.6** Add structured logging per pipeline stage (filter count, Groq latency)
- [ ] **4.7** Contract tests in `tests/test_api.py` using `httpx.AsyncClient` + `MockLLMClient`

### Files to Create / Modify

```
src/services/orchestrator.py
src/api/schemas.py
src/api/routes.py
src/main.py
tests/test_api.py
tests/test_orchestrator.py
```

### Acceptance Criteria

- [ ] `uvicorn src.main:app --reload` starts without error
- [ ] `GET /api/health` returns dataset loaded status
- [ ] `POST /api/recommendations` with valid body returns ranked results with all required fields
- [ ] Response `meta` includes `llm_provider`, `llm_model`, `candidates_considered`, `latency_ms`
- [ ] Invalid budget returns `400`
- [ ] Contract tests pass with mock LLM

### Validation Commands

```bash
uvicorn src.main:app --reload
# In another terminal:
curl http://localhost:8000/api/health
curl -X POST http://localhost:8000/api/recommendations \
  -H "Content-Type: application/json" \
  -d '{"location":"Bangalore","budget":"medium","cuisine":"Chinese","min_rating":4.0,"top_n":5}'
pytest tests/test_api.py tests/test_orchestrator.py -v
```

### Maps To

| Source | Section |
|---|---|
| context.md | §3 Integration Layer |
| architecture.md | §7 API Design, §9 Request Lifecycle |

---

## Phase 5 — Frontend Setup & Design System

### Goal

Scaffold a Next.js frontend application with a premium design system, reusable component library, and responsive layout shell. This phase establishes the visual foundation before wiring up API integration.

**Context workflow step:** 5. Output Display (foundation)

### Prerequisites

- Phase 4 complete (API endpoints available)
- Node.js 18+ and npm installed

### Tasks

- [ ] **5.1** Initialize Next.js project in `frontend/`:
  - `npx -y create-next-app@latest ./frontend` with App Router, CSS Modules, no Tailwind
  - Configure `next.config.js` with API proxy rewrites to `http://localhost:8000`
- [ ] **5.2** Establish design system in `frontend/src/styles/`:
  - `globals.css` — CSS custom properties: color palette, typography scale, spacing, shadows, border radii
  - Dark-mode-first color scheme with a vibrant Zomato-inspired accent palette
  - Google Fonts integration (e.g., Inter or Outfit for body, Playfair Display for headings)
- [ ] **5.3** Create core layout components:
  - `Header` — app logo/title, navigation, dark/light toggle
  - `Footer` — credits, version
  - `Layout` wrapper with responsive container
- [ ] **5.4** Create reusable UI primitives (in `frontend/src/components/ui/`):
  - `Button` — primary, secondary, ghost variants with hover/active states
  - `Input`, `Select`, `Slider`, `Textarea` — styled form controls
  - `Card` — glassmorphism card with subtle border glow
  - `Badge` — for cuisine tags and highlight chips
  - `StarRating` — visual star display component
  - `Spinner` / `Skeleton` — loading states
  - `Alert` — error/warning/info banner
- [ ] **5.5** Add micro-animations and transitions:
  - Page fade-in on mount
  - Card stagger animation on results load
  - Button press / hover effects
  - Smooth skeleton-to-content transitions
- [ ] **5.6** Create API client utility (`frontend/src/lib/api.ts`):
  - Typed fetch wrapper for all backend endpoints
  - Error handling with typed error responses
  - Base URL configuration

### Files to Create

```
frontend/
├── package.json
├── next.config.js
├── src/
│   ├── app/
│   │   ├── layout.js          # Root layout with fonts, metadata
│   │   ├── page.js            # Home / landing placeholder
│   │   └── globals.css        # Design tokens & global styles
│   ├── components/
│   │   ├── layout/
│   │   │   ├── Header.js
│   │   │   ├── Header.module.css
│   │   │   ├── Footer.js
│   │   │   └── Footer.module.css
│   │   └── ui/
│   │       ├── Button.js
│   │       ├── Card.js
│   │       ├── StarRating.js
│   │       ├── Badge.js
│   │       ├── Spinner.js
│   │       └── *.module.css
│   ├── lib/
│   │   └── api.js             # Typed API client
│   └── styles/
│       └── variables.css      # Design token overrides
```

### Acceptance Criteria

- [ ] `npm run dev` starts the Next.js dev server without errors
- [ ] Layout shell renders with header, content area, footer
- [ ] Design tokens are consistent across all components
- [ ] All components render correctly in both dark and light mode
- [ ] Page transitions and micro-animations are smooth (60 fps)
- [ ] API client can successfully call `GET /api/health`

### Validation Commands

```bash
cd frontend && npm install && npm run dev
# Open http://localhost:3000 — verify layout shell renders
```

### Maps To

| Source | Section |
|---|---|
| context.md | §5 Output Display (foundation) |
| architecture.md | §4.5 Output Display Layer |

### Design Principles

| Principle | Implementation |
|---|---|
| **Dark-mode first** | Rich dark backgrounds with vibrant accent colors |
| **Glassmorphism** | Frosted-glass cards with subtle backdrop-blur |
| **Micro-animations** | Staggered card reveals, hover lifts, button feedback |
| **Typography** | Modern Google Font pairing; clear visual hierarchy |
| **Responsive** | Mobile-first grid; comfortable on 320px–1440px+ |

---

## Phase 6 — Frontend Features & Integration

### Goal

Build the complete user-facing experience: preference form, recommendation results page with rich cards, API integration, loading/error states, and final visual polish.

**Context workflow steps:** 2. User Input (form), 5. Output Display (cards)

### Prerequisites

- Phase 5 complete (design system and layout ready)
- Phase 4 complete (API endpoints running)

### Tasks

- [ ] **6.1** Build the preference form page (`/` or `/recommend`):
  - Location — searchable dropdown populated from `GET /api/locations`
  - Budget — stylish segmented control (low / medium / high)
  - Cuisine — optional searchable dropdown from `GET /api/cuisines`
  - Minimum rating — interactive star slider (0–5)
  - Additional preferences — textarea with character counter (max 500)
  - Top N — slider or stepper (1–10)
  - Submit button with loading state
- [ ] **6.2** Build the recommendations results section:
  - AI summary banner — styled paragraph above the card grid
  - Recommendation cards in responsive grid (1-col mobile, 2-col tablet, 3-col desktop):
    - Rank badge (gold/silver/bronze for top 3)
    - Restaurant name (prominent heading)
    - Cuisine tags as `Badge` components
    - `StarRating` component with numeric rating
    - Cost for two display (₹ formatted)
    - Budget band indicator
    - AI explanation paragraph
    - Highlight chips
  - Metadata footer showing: candidates considered, latency, LLM model used
- [ ] **6.3** Implement API integration:
  - Wire form submission to `POST /api/recommendations`
  - Populate location/cuisine dropdowns from helper endpoints
  - Handle all response codes (200, 404, 422, 502, 503)
- [ ] **6.4** Loading and error states:
  - Skeleton card grid while recommendations load
  - Animated spinner overlay during API call
  - User-friendly error messages for each failure mode:
    - 404 → "No matches found. Try broadening your search."
    - 502 → "AI service temporarily unavailable. Please retry."
    - 503 → "Dataset not loaded. Please contact support."
    - Network error → "Connection failed. Check your internet."
  - Empty state illustration when no search has been performed
- [ ] **6.5** Filters-relaxed notification:
  - Show a subtle info banner when `meta.filters_relaxed` is true
  - Display relaxation details (e.g., "Budget widened to include adjacent bands")
- [ ] **6.6** Visual polish and responsiveness:
  - Test and refine on mobile / tablet / desktop breakpoints
  - Ensure smooth card stagger animation on new results
  - Add scroll-to-results after form submission
  - Accessible focus states and keyboard navigation
- [ ] **6.7** SEO and metadata:
  - Page title and meta description
  - Open Graph tags for social sharing
  - Semantic HTML structure (single `<h1>`, proper heading hierarchy)
- [ ] **6.8** Update README with frontend setup and run instructions

### Files to Create / Modify

```
frontend/src/
├── app/
│   ├── page.js                    # Main page with form + results
│   ├── page.module.css
│   └── layout.js                  # Updated with metadata
├── components/
│   ├── recommendation/
│   │   ├── PreferenceForm.js
│   │   ├── PreferenceForm.module.css
│   │   ├── RecommendationCard.js
│   │   ├── RecommendationCard.module.css
│   │   ├── ResultsGrid.js
│   │   ├── ResultsGrid.module.css
│   │   ├── SummaryBanner.js
│   │   └── MetadataFooter.js
│   └── ui/
│       ├── SearchableSelect.js
│       ├── RatingSlider.js
│       └── SegmentedControl.js
├── hooks/
│   ├── useRecommendations.js      # API call hook with loading/error
│   └── useLocationsAndCuisines.js # Data fetching for dropdowns
README.md
```

### Acceptance Criteria

- [ ] User can fill in preferences and receive recommendations in the browser
- [ ] Each card displays: rank, name, cuisines, star rating, cost, budget band, explanation, highlights
- [ ] AI summary renders above the card grid
- [ ] Empty results show a helpful message suggesting filter relaxation
- [ ] Loading skeleton appears during API calls
- [ ] Error states display user-friendly messages (not raw JSON/stack traces)
- [ ] `meta.filters_relaxed` triggers an info banner when true
- [ ] Layout is responsive from 320px to 1440px+
- [ ] Page loads in < 3 s; recommendation round-trip < 5 s total
- [ ] Works correctly with both dark and light mode

### Validation Commands

```bash
# Terminal 1: Start the backend
uvicorn src.main:app --reload --port 8000

# Terminal 2: Start the frontend
cd frontend && npm run dev
# Open http://localhost:3000 — complete a full recommendation flow
```

### Maps To

| Source | Section |
|---|---|
| context.md | §2 User Input, §5 Output Display, Expected User Experience |
| architecture.md | §4.5 Output Display Layer |

### Risks & Mitigations

| Risk | Mitigation |
|---|---|
| CORS issues between Next.js dev server and FastAPI | Next.js API rewrites in `next.config.js`; FastAPI CORS middleware already in place |
| Slow location/cuisine dropdown with large datasets | Cache API responses; debounce search input |
| Inconsistent styling across browsers | CSS reset in `globals.css`; test on Chrome, Firefox, Safari |

---

## Phase 7 — Testing, Hardening & Deployment

### Goal

Complete test coverage, harden error paths, finalize documentation, and prepare the app for demo or deployment.

### Prerequisites

- Phases 4 and 6 complete

### Tasks

- [ ] **7.1** Complete test suite per `architecture.md` §16:
  - Unit: filter, normalization, parser
  - Integration: orchestrator with `MockLLMClient`
  - Contract: API routes
  - Data: ETL output quality
- [ ] **7.2** Input sanitization (architecture.md §15.3):
  - Trim and limit `additional_preferences` to 500 chars
  - Clamp `min_rating` and `top_n`
- [ ] **7.3** Verify all error paths:
  - Groq timeout → retry → fallback
  - Empty filter → relaxation → 404 if still empty
  - Dataset missing → 503
- [ ] **7.4** Add `meta.filters_relaxed` to response when relaxation applied
- [ ] **7.5** Finalize `README.md`:
  - Prerequisites (Python 3.11+, Node.js 18+)
  - ETL instructions
  - Environment setup (`GROQ_API_KEY`)
  - Run backend API (`uvicorn`)
  - Run frontend (`npm run dev`)
  - Run tests
- [ ] **7.6** Deployment prep (local / single-container):
  - Document pre-built Parquet requirement
  - Health check endpoint for readiness
  - Request timeout configuration
  - Next.js production build (`npm run build && npm start`)
- [ ] **7.7** Manual E2E test checklist (see below)
- [ ] **7.8** Optional: Docker Compose for backend + frontend

### E2E Manual Test Checklist

- [ ] Run ETL → Parquet exists
- [ ] Start API → health check passes
- [ ] Start frontend → page loads
- [ ] Submit Delhi + medium + Italian + rating 4.0 → ≥ 1 recommendation
- [ ] All restaurant names exist in dataset (spot-check 3)
- [ ] Explanations are readable and reference user preferences
- [ ] Full UI flow works end-to-end (form → results → error states)
- [ ] Disconnect Groq key → fallback recommendations still returned
- [ ] Responsive layout works on mobile, tablet, desktop

### Files to Create / Modify

```
tests/  (complete coverage)
README.md
docker-compose.yml  (optional)
Dockerfile          (optional)
```

### Acceptance Criteria

- [ ] `pytest` full suite passes
- [ ] All four success criteria from `context.md` verified (see §13 below)
- [ ] README enables a new developer to run the app end-to-end
- [ ] No secrets committed to repository

### Validation Commands

```bash
pytest -v
uvicorn src.main:app --host 0.0.0.0 --port 8000
cd frontend && npm run build && npm start
```

### Maps To

| Source | Section |
|---|---|
| context.md | Success Criteria |
| architecture.md | §12 Deployment, §13 NFRs, §14 Error Handling, §16 Testing |

---

## Milestone Deliverables

| Milestone | End of Phase | Demo-able Artifact |
|---|---|---|
| **M0 — Scaffold** | Phase 0 | Installable project with config |
| **M1 — Data Ready** | Phase 1 | `restaurants.parquet` + ETL script |
| **M2 — Smart Filter** | Phase 2 | Filter CLI / unit tests passing |
| **M3 — AI Ranking** | Phase 3 | Groq-powered rank + explain (CLI) |
| **M4 — API Live** | Phase 4 | `POST /api/recommendations` via curl |
| **M5 — Frontend Shell** | Phase 5 | Next.js app with design system and component library |
| **M6 — Full App** | Phase 6 | Complete frontend with form, cards, API integration |
| **M7 — Production-Ready** | Phase 7 | Tested, documented, deployable |

---

## Success Criteria Checklist

Final verification against `context.md` success criteria:

| # | Criterion | Verification | Phase |
|---|---|---|---|
| 1 | Recommendations grounded in real dataset records | ID whitelist in parser; display fields from repository | 3, 7 |
| 2 | User preferences meaningfully influence results | Hard filters + preferences in Groq prompt | 2, 3 |
| 3 | LLM output readable, explanatory, actionable | Explanation field on every card; summary paragraph | 3, 6 |
| 4 | Results displayed in clear, user-friendly format | Next.js cards with name, cuisine, rating, cost, explanation | 6 |

---

## Risk Register

| ID | Risk | Impact | Likelihood | Mitigation | Phase |
|---|---|---|---|---|---|
| R1 | Hugging Face dataset schema mismatch | High | Medium | Inspect schema early in Phase 1 | 1 |
| R2 | Groq API rate limits / downtime | Medium | Medium | Retry + rating fallback | 3, 6 |
| R3 | LLM hallucinates restaurant IDs | High | Low | ID whitelist validation | 3 |
| R4 | Overly strict filters → zero results | Medium | High | Filter relaxation + user messaging | 2 |
| R5 | Large dataset slow to load | Low | Low | Parquet + in-memory; pre-processed file | 1, 2 |
| R6 | Cost field parsing inconsistencies | Medium | Medium | Robust normalization + ETL tests | 1 |
| R7 | Groq JSON parsing failures | Medium | Medium | Re-prompt + schema reminder + fallback | 3 |

---

## Appendix A: Context Workflow → Phase Mapping

| Context Workflow Step | Implementation Phase(s) |
|---|---|
| 1. Data Ingestion | Phase 1 |
| 2. User Input | Phase 2 (models), Phase 6 (frontend form) |
| 3. Integration Layer | Phase 2 (filter), Phase 3 (prompt), Phase 4 (orchestrator) |
| 4. Recommendation Engine | Phase 3 |
| 5. Output Display | Phase 4 (JSON API), Phase 5 (design system), Phase 6 (UI cards) |

## Appendix B: Architecture Component → Phase Mapping

| Architecture Component | Phase |
|---|---|
| `scripts/run_etl.py`, `src/data/ingestion.py` | 1 |
| `src/data/repository.py`, `src/services/filter_service.py` | 2 |
| `src/llm/client.py`, `prompts/recommendation_v1.txt` | 3 |
| `src/services/orchestrator.py`, `src/api/routes.py` | 4 |
| Next.js scaffold, design system, UI components | 5 |
| Preference form, recommendation cards, API integration | 6 |
| Tests, README, deployment | 7 |

## Appendix C: Suggested Daily Schedule (Single Developer)

| Day | Phases | Focus |
|---|---|---|
| Day 1 | 0 + 1 | Scaffold + ETL pipeline |
| Day 2 | 2 | Models, repository, filter service |
| Day 3 | 3 | Groq integration, prompts, parser |
| Day 4 | 4 | API & orchestration |
| Day 5 | 5 | Next.js setup, design system, UI primitives |
| Day 6 | 6 | Frontend features, API integration, polish |
| Day 7 | 7 | Tests, hardening, README, E2E validation |

---

*Document version: 2.0 — updated to replace Streamlit with Next.js frontend; split into two frontend phases (5 & 6). Aligned with `docs/context.md` and `docs/architecture.md`.*
