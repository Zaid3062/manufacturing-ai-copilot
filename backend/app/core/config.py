"""Typed configuration populated from environment variables or local .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Path resolves to repository root no matter which working directory starts Uvicorn.
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Manufacturing AI Copilot"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"])
    database_url: str = "sqlite:///./copilot.db"
    auto_init_db: bool = True
    seed_demo: bool = True
    demo_auth: bool = True
    api_tokens: dict[str, str] = Field(default_factory=dict)  # token -> user_id:role
    llm_provider: Literal["demo", "gemini"] = "demo"
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-3.5-flash-lite"
    embedding_provider: Literal["local", "gemini"] = "local"
    embedding_model: str = "gemini-embedding-001"
    chunk_words: int = Field(160, ge=40, le=400)
    chunk_overlap: int = Field(25, ge=0, le=39)
    top_k: int = Field(4, ge=1, le=10)
    history_window: int = Field(8, ge=2, le=30)
    provider_timeout: float = Field(25, gt=0, le=90)
    max_upload_bytes: int = Field(2_000_000, gt=0, le=10_000_000)


@lru_cache
def get_settings() -> Settings:
    return Settings()
