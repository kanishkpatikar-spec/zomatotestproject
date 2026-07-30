"""Application configuration loaded from environment variables."""

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings for the restaurant recommendation service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    data_path: Path = Path("data/processed/restaurants.parquet")
    max_candidates: int = 20
    top_n_default: int = 5
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("data_path", mode="before")
    @classmethod
    def parse_data_path(cls, value: str | Path) -> Path:
        return Path(value)

    @field_validator("max_candidates")
    @classmethod
    def validate_max_candidates(cls, value: int) -> int:
        return min(max(value, 1), 25)

    @field_validator("top_n_default")
    @classmethod
    def validate_top_n_default(cls, value: int) -> int:
        return min(max(value, 1), 10)


def get_settings() -> Settings:
    """Return application settings instance."""
    return Settings()


settings = get_settings()
