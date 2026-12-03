"""Request and response schemas for the negotiation coach."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .. import catalog

Scenario = Literal["counter_offer", "raise", "competing_offer", "equity", "remote_pay", "first_job", "career_gap", "underpaid"]
SCENARIO_LABELS = {
    "counter_offer": "Countering a job offer",
    "raise": "Asking for a raise",
    "competing_offer": "Using a competing offer",
    "equity": "Negotiating equity",
    "remote_pay": "Remote / location pay adjustment",
    "first_job": "First job offer",
    "career_gap": "Career gap or non-traditional background",
    "underpaid": "Believe I am underpaid",
}
# Free text is passed to an LLM, so restrict it to a conservative character set.
_SAFE_TEXT = re.compile(r"^[A-Za-z0-9 .,&+/()'\-]{1,80}$")


class CoachRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    job_title: str = Field(min_length=2, max_length=80)
    location: str = Field(min_length=2, max_length=80)
    experience: float = Field(ge=0, le=50, description="Years of relevant experience")
    current_offer: float = Field(gt=0, le=10_000_000_000)
    target_salary: float = Field(gt=0, le=10_000_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    scenario: Scenario = "counter_offer"

    @field_validator("job_title", "location")
    @classmethod
    def _safe(cls, value: str) -> str:
        if not _SAFE_TEXT.match(value):
            raise ValueError("Only letters, numbers, spaces and . , & + / ( ) ' - are allowed (max 80 chars).")
        return value

    @model_validator(mode="after")
    def _check(self) -> "CoachRequest":
        self.currency = self.currency.upper()
        if self.currency not in catalog.currencies():
            raise ValueError(f"Unsupported currency {self.currency!r}.")
        return self


class MarketPositioning(BaseModel):
    summary: str = Field(min_length=1, max_length=800)
    reference_estimate: float | None = None
    reference_range_low: float | None = None
    reference_range_high: float | None = None
    offer_vs_reference_pct: float | None = None
    evidence_level: Literal["none", "illustrative", "model_evaluated"] = "none"


class Counteroffer(BaseModel):
    amount: float = Field(gt=0, le=10_000_000_000)
    currency: str
    rationale: str = Field(min_length=1, max_length=600)


class CoachAdvice(BaseModel):
    """Validated advice. ``source`` always states how it was produced."""

    source: Literal["llm", "rule_based_prototype"]
    provider: str
    market_positioning: MarketPositioning
    negotiation_strategy: str = Field(min_length=1, max_length=1500)
    suggested_counteroffer: Counteroffer
    talking_points: list[str] = Field(min_length=2, max_length=8)
    potential_risks: list[str] = Field(min_length=1, max_length=8)
    script: str = Field(min_length=1, max_length=3000)
    disclaimer: str


class LLMAdvice(BaseModel):
    """The subset of fields we ask the LLM to produce (the rest is added by us)."""

    model_config = ConfigDict(extra="ignore")

    negotiation_strategy: str = Field(min_length=1, max_length=1500)
    suggested_counteroffer_amount: float = Field(gt=0, le=10_000_000_000)
    counteroffer_rationale: str = Field(min_length=1, max_length=600)
    talking_points: list[str] = Field(min_length=2, max_length=8)
    potential_risks: list[str] = Field(min_length=1, max_length=8)
    script: str = Field(min_length=1, max_length=3000)
    market_commentary: str = Field(min_length=1, max_length=800)
