"""Transparent, deterministic baseline salary estimator.

This is *not* a trained model. It looks up a reference salary for a role in the
market's currency and applies a small set of explicit multipliers. Every number
used is returned to the caller, together with an honest status label, so the
result can be audited and unit-tested.

The reference table (``data/reference_benchmarks.csv``) and the multipliers in
``data/catalog.json`` come from the original prototype and are *unverified*.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import pandas as pd

from .. import catalog
from ..config import DATA_DIR
from ..errors import InsufficientDataError

# --- Named assumptions (previously unexplained magic numbers) ---------------
EXPERIENCE_LOG_COEFFICIENT = 0.26          # slope of ln(1+years) uplift for most roles
EXPERIENCE_LOG_COEFFICIENT_EXECUTIVE = 0.16  # flatter curve for already-senior titles
EXECUTIVE_ROLE_KEYS = frozenset({"principal_engineer", "distinguished_engineer", "cto", "vp_engineering"})
# Heuristic +/- band around the point estimate when the reference data is unverified.
# This is NOT a statistical confidence interval.
UNVERIFIED_BAND = 0.30
APPLY_EDUCATION_ADJUSTMENT = False  # no evidence supports a specific education premium


@dataclass(frozen=True)
class Factor:
    name: str
    input: str
    multiplier: float | None
    effect: float
    status: str  # reference_data | unverified_assumption | not_applied
    note: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@lru_cache(maxsize=1)
def load_reference_table() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "reference_benchmarks.csv")


def reference_salary(role_key: str, currency: str) -> float:
    table = load_reference_table()
    row = table[(table["role"] == role_key) & (table["currency"] == currency)]
    if row.empty:
        raise InsufficientDataError(
            f"No reference benchmark exists for role {role_key!r} in {currency}. "
            "Refusing to guess a number.",
            {"role": role_key, "currency": currency},
        )
    return float(row.iloc[0]["annual_base"])


def experience_multiplier(years: float, role_key: str) -> float:
    coeff = EXPERIENCE_LOG_COEFFICIENT_EXECUTIVE if role_key in EXECUTIVE_ROLE_KEYS else EXPERIENCE_LOG_COEFFICIENT
    return 1.0 + math.log1p(years) * coeff


def round_to(value: float, step: int) -> float:
    return float(round(value / step) * step)


def baseline_estimate(role_key: str, industry_key: str, location_key: str, education_key: str,
                      years: float) -> dict:
    """Compute the baseline estimate and its factor-by-factor explanation."""
    role = catalog.require_key("role", role_key, catalog.roles())
    industry = catalog.require_key("industry", industry_key, catalog.industries())
    location = catalog.require_key("location", location_key, catalog.locations())
    catalog.require_key("education", education_key, catalog.education_levels())
    currency = location["currency"]
    step = catalog.currencies()[currency]["rounding"]

    base = reference_salary(role_key, currency)
    factors: list[Factor] = [
        Factor("Role benchmark", role["label"], None, base, "unverified_assumption",
               f"Reference {currency} salary for this role from the author-compiled table (unverified).")
    ]
    running = base

    ind_mult = float(industry["multiplier"])
    effect = running * ind_mult - running
    factors.append(Factor("Industry", industry["label"], ind_mult, effect, industry["multiplier_status"],
                          "Industry multiplier is an author assumption, not derived from data."))
    running += effect

    us_mult = location.get("us_city_multiplier")
    if us_mult is not None:
        effect = running * us_mult - running
        factors.append(Factor("Location", location["label"], us_mult, effect, "unverified_assumption",
                              "US city multiplier is an author assumption, not derived from data."))
        running += effect
    else:
        note = "Single reference table for this currency area."
        if location["currency"] == "INR" and location_key != "bangalore":
            note = "India uses one national reference table; no city-specific adjustment is supported by the data."
        factors.append(Factor("Location", location["label"], 1.0, 0.0, "not_applied", note))

    x_mult = experience_multiplier(years, role_key)
    effect = running * x_mult - running
    factors.append(Factor("Experience", f"{years:g} years", round(x_mult, 4), effect, "unverified_assumption",
                          "Logarithmic uplift with assumed slope; not fitted to data."))
    running += effect

    factors.append(Factor("Education", education_key, 1.0, 0.0, "not_applied",
                          "Not applied: no statistical evidence is available to justify a premium."))

    point = round_to(running, step)
    low = round_to(running * (1 - UNVERIFIED_BAND), step)
    high = round_to(running * (1 + UNVERIFIED_BAND), step)
    return {
        "currency": currency,
        "estimate": point,
        "range_low": low,
        "range_high": high,
        "range_basis": f"Heuristic +/-{int(UNVERIFIED_BAND * 100)}% band because the reference data is unverified; "
                       "this is not a statistical confidence interval.",
        "factors": [f.to_dict() for f in factors],
        "unrounded_estimate": running,
    }
