"""Pydantic input models for compensation calculations."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .. import catalog

MAX_AMOUNT = 10_000_000_000  # sanity ceiling, in any supported currency
VestingFrequency = Literal["monthly", "quarterly", "annually"]
PERIOD_MONTHS = {"monthly": 1, "quarterly": 3, "annually": 12}


class OfferInput(BaseModel):
    """One job offer. All money amounts are annual, in a single ``currency``."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(default="Offer", min_length=1, max_length=60)
    currency: str = Field(min_length=3, max_length=3)
    base_salary: float = Field(gt=0, le=MAX_AMOUNT)
    bonus_target_pct: float = Field(default=0, ge=0, le=500, description="Target bonus as % of base")
    bonus_expected_payout_pct: float = Field(default=100, ge=0, le=300, description="Expected payout as % of target")
    sign_on_bonus: float = Field(default=0, ge=0, le=MAX_AMOUNT, description="One-time, paid in year 1")
    equity_grant_value: float = Field(default=0, ge=0, le=MAX_AMOUNT, description="Total grant value at grant date")
    vesting_years: int = Field(default=4, ge=1, le=10)
    vesting_cliff_months: int = Field(default=12, ge=0, le=120)
    vesting_frequency: VestingFrequency = "monthly"
    equity_value_change_pct_per_year: float = Field(default=0, ge=-100, le=1000,
                                                   description="Assumed annual change in share value (user assumption)")
    benefits_annual: float = Field(default=0, ge=0, le=MAX_AMOUNT, description="Employer-paid benefits value per year")
    retirement_employer_contribution_annual: float = Field(default=0, ge=0, le=MAX_AMOUNT)
    annual_raise_pct: float = Field(default=0, ge=-50, le=100, description="Assumed yearly base raise from year 2")

    @model_validator(mode="after")
    def _check(self) -> "OfferInput":
        self.currency = self.currency.upper()
        if self.currency not in catalog.currencies():
            raise ValueError(f"Unsupported currency {self.currency!r}. Supported: {sorted(catalog.currencies())}")
        if self.vesting_cliff_months > self.vesting_years * 12:
            raise ValueError("vesting_cliff_months cannot exceed the total vesting period")
        return self


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offers: list[OfferInput] = Field(min_length=2, max_length=4)
