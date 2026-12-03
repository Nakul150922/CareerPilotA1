import pytest
from pydantic import ValidationError

from app.compensation.calculator import (calculate_offer, compare_offers, cumulative_vested_fraction,
                                         yearly_vested_fractions)
from app.compensation.models import OfferInput
from app.errors import ValidationFailure


def offer(**kw):
    args = dict(name="A", currency="INR", base_salary=1_000_000)
    args.update(kw)
    return OfferInput(**args)


def test_year1_total_formula():
    o = offer(bonus_target_pct=10, sign_on_bonus=50_000, equity_grant_value=400_000, benefits_annual=20_000,
              retirement_employer_contribution_annual=30_000)
    y1 = calculate_offer(o)["year1"]
    # base + bonus + year-1 vested equity (25%) + sign-on + benefits + retirement
    assert y1["total"] == 1_000_000 + 100_000 + 100_000 + 50_000 + 20_000 + 30_000


def test_guaranteed_vs_variable_split():
    y1 = calculate_offer(offer(bonus_target_pct=10, sign_on_bonus=10_000, equity_grant_value=400_000))["year1"]
    assert y1["guaranteed"] == 1_010_000 and y1["variable"] == 200_000
    assert y1["guaranteed"] + y1["variable"] == y1["total"]


def test_expected_payout_scales_bonus():
    y1 = calculate_offer(offer(bonus_target_pct=20, bonus_expected_payout_pct=50))["year1"]
    assert y1["expected_bonus"] == 100_000


def test_standard_four_year_one_year_cliff():
    assert yearly_vested_fractions(4, 12, "monthly") == [0.25, 0.25, 0.25, 0.25, 0.0]
    assert cumulative_vested_fraction(11, 4, 12, "monthly") == 0.0
    assert cumulative_vested_fraction(12, 4, 12, "monthly") == 0.25
    assert cumulative_vested_fraction(18, 4, 12, "monthly") == pytest.approx(0.375)


def test_quarterly_and_annual_frequency():
    assert cumulative_vested_fraction(14, 4, 12, "quarterly") == pytest.approx(12 / 48)
    assert cumulative_vested_fraction(15, 4, 12, "quarterly") == pytest.approx(15 / 48)
    assert cumulative_vested_fraction(23, 4, 12, "annually") == pytest.approx(12 / 48)


def test_no_cliff_and_short_schedule():
    assert yearly_vested_fractions(2, 0, "monthly")[:2] == [0.5, 0.5]
    assert sum(yearly_vested_fractions(10, 12, "monthly")) == pytest.approx(0.5)


def test_equity_not_double_counted_across_years():
    r = calculate_offer(offer(equity_grant_value=800_000))
    assert sum(row["vested_equity"] for row in r["projection"]) == pytest.approx(800_000)


def test_unvested_beyond_projection_reported():
    r = calculate_offer(offer(equity_grant_value=1_000_000, vesting_years=10, vesting_cliff_months=0))
    assert r["equity_vesting"]["unvested_after_projection"] == pytest.approx(500_000)


def test_sign_on_only_in_year_one():
    rows = calculate_offer(offer(sign_on_bonus=100_000))["projection"]
    assert rows[0]["sign_on_bonus"] == 100_000 and all(r["sign_on_bonus"] == 0 for r in rows[1:])


def test_raise_compounds_from_year_two():
    rows = calculate_offer(offer(annual_raise_pct=10))["projection"]
    assert rows[0]["base_salary"] == 1_000_000 and rows[1]["base_salary"] == 1_100_000 and rows[2]["base_salary"] == 1_210_000


def test_zero_growth_by_default():
    rows = calculate_offer(offer())["projection"]
    assert len({r["total"] for r in rows}) == 1


def test_five_year_total_matches_rows():
    r = calculate_offer(offer(bonus_target_pct=10, equity_grant_value=400_000, sign_on_bonus=10_000))
    assert r["five_year_total"] == pytest.approx(sum(x["total"] for x in r["projection"]))


@pytest.mark.parametrize("kw", [
    dict(base_salary=0), dict(base_salary=-1), dict(bonus_target_pct=-5), dict(currency="XYZ"),
    dict(vesting_years=0), dict(vesting_cliff_months=60), dict(base_salary=1e12), dict(unknown_field=1),
])
def test_invalid_offer_inputs_rejected(kw):
    with pytest.raises(ValidationError):
        offer(**kw)


def test_currency_normalised_to_upper():
    assert offer(currency="inr").currency == "INR"


def test_compare_ranks_and_reports_guaranteed_disagreement():
    a = offer(name="A", base_salary=1_000_000, bonus_target_pct=0)
    b = offer(name="B", base_salary=800_000, equity_grant_value=1_200_000)
    r = compare_offers([a, b])
    assert r["rankings"]["year1_total"][0]["name"] == "B"
    assert r["rankings"]["year1_guaranteed"][0]["name"] == "A"
    assert "guaranteed" in r["summary"]


def test_compare_similar_offers():
    r = compare_offers([offer(name="A"), offer(name="B", base_salary=1_010_000)])
    assert "similar" in r["summary"]


def test_compare_rejects_mixed_currency():
    with pytest.raises(ValidationFailure):
        compare_offers([offer(), offer(currency="USD")])
