"""Application configuration, read from environment variables.

Secrets (such as ``ANTHROPIC_API_KEY``) are only ever read server-side and are
never sent to the browser.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
FRONTEND_DIR = BASE_DIR.parent / "frontend"


def _csv_env(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str | None = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY") or None)
    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"))
    llm_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT_SECONDS", "30")))
    # Same-origin by default. Set CORS_ORIGINS="https://example.com" to allow others.
    cors_origins: list[str] = field(default_factory=lambda: _csv_env("CORS_ORIGINS"))
    coach_rate_limit_per_minute: int = field(default_factory=lambda: int(os.getenv("COACH_RATE_LIMIT_PER_MINUTE", "10")))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    @property
    def llm_configured(self) -> bool:
        return bool(self.anthropic_api_key)


def get_settings() -> Settings:
    """Build settings fresh each call so tests can change the environment."""
    return Settings()
