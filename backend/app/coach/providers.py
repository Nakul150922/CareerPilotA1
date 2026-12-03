"""LLM provider adapter. The API key stays on the server."""
from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod

import httpx

from ..config import Settings
from ..errors import LLMResponseError, LLMUnavailableError

log = logging.getLogger(__name__)
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """Return the model's raw text response."""


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, settings: Settings, client: httpx.Client | None = None):
        if not settings.anthropic_api_key:
            raise LLMUnavailableError("No LLM API key is configured.")
        self._settings = settings
        self._client = client or httpx.Client(timeout=settings.llm_timeout_seconds)

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self._settings.anthropic_model,
            "max_tokens": 1500,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        headers = {
            "x-api-key": self._settings.anthropic_api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }
        try:
            resp = self._client.post(ANTHROPIC_URL, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            log.warning("LLM request failed: %s", type(exc).__name__)
            raise LLMUnavailableError("The AI service could not be reached. Please try again later.") from exc
        if resp.status_code != 200:
            # Log the status only; never log request headers (they contain the key).
            log.warning("LLM returned HTTP %s", resp.status_code)
            raise LLMUnavailableError("The AI service returned an error. Please try again later.")
        try:
            blocks = resp.json()["content"]
            return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise LLMResponseError("The AI service returned an unreadable response.") from exc
