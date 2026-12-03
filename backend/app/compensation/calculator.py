"""Deterministic compensation maths: bonus, equity vesting, projections, comparison.

Design rules
------------
* Equity is counted only when it *vests*; the grant value is never added in full.
* The sign-on bonus is counted once, in year 1.
* Bonus is computed once per year from that year's base salary.
* Growth assumptions default to zero and are always user-supplied.
"""
from __future__ import annotations

from ..errors import ValidationFailure
from .models import PERIOD_MONTHS, OfferInput

PROJECTION_YEARS = 5
# Offers whose year-1 totals differ by less than this share are called "similar".
SIMILARITY_THRESHOLD_PCT = 3.0


def cumulative_vested_fraction(month: int, vesting_years: int, cliff_months: int, frequency: str) -> float:
    """Fraction of the grant vested after ``month`` months of employment."""
    total = vesting_years * 12
    if month < cliff_months or month <= 0:
        return 0.0
    if month >= total:
        return 1.0
    period = PERIOD_MONTHS[frequency]
    vested_months = max(cliff_months, (month // period) * period)
    return vested_months / total


def yearly_vested_fractions(vesting_years: int, cliff_months: int, frequency: str,
                            years: int = PROJECTION_YEARS) -> list[float]:
    """Fraction of the grant that vests *during* each of the first ``years`` years."""
    fractions = []
    for year in range(1, years + 1):
        now = cumulative_vested_fraction(year * 12, vesting_years, cliff_months, frequency)
        before = cumulative_vested_fraction((year - 1) * 12, vesting_years, cliff_months, frequency)
        fractions.append(round(now - before, 10))
    return fractions


def _r(value: float) -> float:
    return round(value + 0.0, 2)


def calculate_offer(offer: OfferInput) -> dict:
    fractions = yearly_vested_fractions(offer.vesting_years, offer.vesting_cliff_months, offer.vesting_frequency)
    growth = offer.equity_value_change_pct_per_year / 100
    rows = []
    for idx in range(PROJECTION_YEARS):
        year = idx + 1
        base = offer.base_salary * (1 + offer.annual_raise_pct / 100) ** idx
        bonus = base * offer.bonus_target_pct / 100 * offer.bonus_expected_payout_pct / 100
        equity = offer.equity_grant_value * fractions[idx] * (1 + growth) ** year
        sign_on = offer.sign_on_bonus if year == 1 else 0.0
        benefits = offer.benefits_annual
        retirement = offer.retirement_employer_contribution_annual
        guaranteed = base + sign_on + benefits + retirement
        variable = bonus + equity
        rows.append({
            "year": year,
            "base_salary": _r(base),
            "expected_bonus": _r(bonus),
            "vested_equity": _r(equity),
            "sign_on_bonus": _r(sign_on),
            "benefits": _r(benefits),
            "retirement_contribution": _r(retirement),
            "guaranteed": _r(guaranteed),
            "variable": _r(variable),
            "total": _r(guaranteed + variable),
        })
    year1 = rows[0]
    five_year_total = _r(sum(r["total"] for r in rows))
    return {
        "name": offer.name,
        "currency": offer.currency,
        "year1": {
            **{k: year1[k] for k in ("base_salary", "expected_bonus", "vested_equity", "sign_on_bonus",
                                      "benefits", "retirement_contribution", "guaranteed", "variable", "total")},
            "variable_share_pct": _r(year1["variable"] / year1["total"] * 100) if year1["total"] else 0.0,
        },
        "recurring_year2": {"total": rows[1]["total"]},
        "projection": rows,
        "five_year_total": five_year_total,
        "equity_vesting": {
            "yearly_vested_fraction": fractions,
            "unvested_after_projection": _r(offer.equity_grant_value * (1 - sum(fractions))) if offer.equity_grant_value else 0.0,
        },
        "assumptions": [
            "Bonus uses target % x expected payout % of that year's base salary.",
            "Equity counts only the portion that vests each year, valued at the grant value adjusted by the stated yearly change.",
            "Sign-on bonus is counted once, in year 1; clawback terms are not modelled.",
            "Benefits and retirement contributions are held flat; taxes are not modelled.",
            f"Projection covers {PROJECTION_YEARS} years; equity vesting beyond that is reported as unvested.",
        ],
    }


def compare_offers(offers: list[OfferInput]) -> dict:
    currencies = {o.currency for o in offers}
    if len(currencies) > 1:
        raise ValidationFailure(
            "All offers must use the same currency; no exchange-rate data is available to convert.",
            {"currencies": sorted(currencies)},
        )
    results = [calculate_offer(o) for o in offers]

    def ranking(key) -> list[dict]:
        ordered = sorted(results, key=key, reverse=True)
        best = key(ordered[0])
        return [
            {"name": r["name"], "value": _r(key(r)),
             "difference_from_best": _r(key(r) - best),
             "difference_from_best_pct": _r((key(r) - best) / best * 100) if best else 0.0}
            for r in ordered
        ]

    by_year1 = ranking(lambda r: r["year1"]["total"])
    by_guaranteed = ranking(lambda r: r["year1"]["guaranteed"])
    by_five_year = ranking(lambda r: r["five_year_total"])

    top, runner = by_year1[0], by_year1[1]
    gap_pct = abs(runner["difference_from_best_pct"])
    if gap_pct < SIMILARITY_THRESHOLD_PCT:
        summary = (f"Year-1 totals are within {SIMILARITY_THRESHOLD_PCT:g}% of each other "
                   f"({top['name']} vs {runner['name']}): financially similar on this basis.")
    else:
        summary = (f"{top['name']} has the highest year-1 total, {gap_pct:.1f}% above {runner['name']}.")
    if by_guaranteed[0]["name"] != top["name"]:
        summary += (f" On guaranteed pay alone (base, sign-on, benefits, retirement) "
                    f"{by_guaranteed[0]['name']} leads instead, so the ranking depends on variable pay.")
    return {
        "currency": results[0]["currency"],
        "offers": results,
        "rankings": {"year1_total": by_year1, "year1_guaranteed": by_guaranteed, "five_year_total": by_five_year},
        "summary": summary,
        "notes": ["Variable pay (bonus and equity) is uncertain; compare guaranteed pay as well.",
                  "Taxes, cost of living and non-financial factors are not modelled."],
    }
