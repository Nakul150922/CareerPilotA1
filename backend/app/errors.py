"""Domain exceptions. API handlers turn these into clean JSON errors."""
from __future__ import annotations


class CareerPilotError(Exception):
    """Base class. ``code`` is stable and safe to show to clients."""

    code = "INTERNAL_ERROR"
    status_code = 500

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationFailure(CareerPilotError):
    code = "INVALID_INPUT"
    status_code = 422


class InsufficientDataError(CareerPilotError):
    """Raised when there is not enough evidence to produce an honest answer."""

    code = "INSUFFICIENT_DATA"
    status_code = 422


class LLMUnavailableError(CareerPilotError):
    code = "LLM_UNAVAILABLE"
    status_code = 502


class LLMResponseError(CareerPilotError):
    code = "LLM_INVALID_RESPONSE"
    status_code = 502
