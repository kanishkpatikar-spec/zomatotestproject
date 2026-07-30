"""Tests for application configuration (Phase 0)."""

from pathlib import Path

from src.config import Settings, get_settings


def test_default_settings_load():
    settings = Settings()
    assert settings.groq_model == "llama-3.3-70b-versatile"
    assert settings.data_path == Path("data/processed/restaurants.parquet")
    assert settings.max_candidates == 20
    assert settings.top_n_default == 5
    assert settings.log_level == "INFO"


def test_max_candidates_clamped():
    settings = Settings(max_candidates=100)
    assert settings.max_candidates == 25


def test_top_n_default_clamped():
    settings = Settings(top_n_default=0)
    assert settings.top_n_default == 1


def test_get_settings_returns_settings_instance():
    settings = get_settings()
    assert isinstance(settings, Settings)
