"""FastAPI application factory and startup hooks.

Entry point for the API server:
    uvicorn src.main:app --reload

See architecture.md §7 API Design and §11 Project Structure.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src import __version__
from src.config import settings

logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown) ──────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler — load the dataset on startup."""
    # ── Startup ─────────────────────────────────────────────────────
    _configure_logging()
    logger.info("Starting Zomato Recommendation API v%s", __version__)

    try:
        from src.data.repository import RestaurantRepository
        from src.llm.client import GroqClient
        from src.services.orchestrator import Orchestrator

        repo = RestaurantRepository(settings.data_path)
        llm_client = GroqClient()
        app.state.orchestrator = Orchestrator(
            repository=repo,
            llm_client=llm_client,
            max_candidates=settings.max_candidates,
        )
        logger.info(
            "Dataset loaded: %d restaurants from %s",
            repo.count,
            settings.data_path,
        )
    except FileNotFoundError as e:
        logger.error(
            "Dataset not found: %s. The API will start in degraded mode. "
            "Run 'python scripts/run_etl.py' to generate the Parquet file.",
            e,
        )
        app.state.orchestrator = None
    except Exception as e:
        logger.error("Failed to initialize orchestrator: %s", e, exc_info=True)
        app.state.orchestrator = None

    yield

    # ── Shutdown ────────────────────────────────────────────────────
    logger.info("Shutting down Zomato Recommendation API.")


# ── App factory ────────────────────────────────────────────────────────


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title="Zomato AI Restaurant Recommendations",
        description=(
            "AI-powered restaurant recommendation engine that combines "
            "deterministic filtering over ~51K Zomato restaurants with "
            "Groq LLM ranking, explanations, and summaries."
        ),
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── CORS ────────────────────────────────────────────────────────
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routes ──────────────────────────────────────────────────────
    from src.api.routes import router

    application.include_router(router)

    return application


# ── Logging ────────────────────────────────────────────────────────────


def _configure_logging() -> None:
    """Set up structured logging based on config."""
    log_format = (
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    )
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format=log_format,
        force=True,
    )


# ── Module-level app instance for uvicorn ──────────────────────────────

app = create_app()
