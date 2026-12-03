import math

import pytest

from app.errors import InsufficientDataError, ValidationFailure
from app.salary import estimator
from app.salary.service import estimate_salary


def est(**kw):
    args = dict(job_title="software_engineer", industry="fintech", location="bangalore", education="bachelor", years_experience=3)
    args.update(kw)
    return estimate_salary(**args)


def test_deterministic():
    assert est() == est()


def test_estimate_is_baseline_and_not_fabricating_confidence():
    r = est()
    assert r["method"] == "transparent_baseline"
    assert r["evidence"]["sample_size"] is None and r["evidence"]["statistical_confidence"] is None
    assert r["evidence"]["model_evaluation"] is None
    assert "confidence" not in r and r["limitations"]


def test_factor_effects_sum_to_estimate():
    r = est()
    assert math.isclose(sum(f["effect"] for f in r["factors"]), r["estimate"], abs_tol=10000 / 2 + 1)


def test_education_not_applied():
    assert est(education="phd")["estimate"] == est(education="highschool")["estimate"]


def test_range_brackets_estimate_and_uses_local_currency():
    r = est()
    assert r["range_low"] < r["estimate"] < r["range_high"] and r["currency"] == "INR"


def test_experience_increases_estimate():
    assert est(years_experience=10)["estimate"] > est(years_experience=1)["estimate"]


def test_us_city_multiplier_only_for_usd():
    assert est(location="sf")["estimate"] > est(location="midwest")["estimate"]
    assert est(location="delhi_ncr")["estimate"] == est(location="pune")["estimate"]


@pytest.mark.parametrize("years", [-1, 51, float("nan"), "5", True])
def test_invalid_experience_rejected(years):
    with pytest.raises(ValidationFailure):
        est(years_experience=years)


@pytest.mark.parametrize("field,value", [("job_title", "wizard"), ("industry", "x"), ("location", "mars"), ("education", "none")])
def test_unknown_categories_rejected(field, value):
    with pytest.raises(ValidationFailure):
        est(**{field: value})


def test_implausible_experience_produces_warning_not_error():
    r = est(job_title="cto", years_experience=1)
    assert r["warnings"]


def test_missing_reference_raises_instead_of_guessing(monkeypatch):
    monkeypatch.setattr(estimator, "reference_salary", lambda *a: (_ for _ in ()).throw(InsufficientDataError("none")))
    with pytest.raises(InsufficientDataError):
        est()


def test_reference_table_has_every_role_in_every_currency():
    from app import catalog
    for loc in catalog.locations().values():
        for role in catalog.roles():
            assert estimator.reference_salary(role, loc["currency"]) > 0


def test_currency_rounding_inr_and_jpy():
    assert est()["estimate"] % 10000 == 0
    assert est(location="tokyo")["estimate"] % 100000 == 0
