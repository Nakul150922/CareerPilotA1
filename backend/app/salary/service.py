"""Salary estimation service: validation, method selection and explanation.

Business logic lives here and in :mod:`estimator`; the HTTP layer only parses
requests and serialises results.
"""
from __future__ import annotations

import pandas as pd

from .. import catalog
from ..errors import ValidationFailure
from .data_quality import normalise_title
from .estimator import baseline_estimate, round_to
from .training import load_trained_model

BASELINE_LIMITATIONS = [
    "Not a trained model: the estimate is a reference-table lookup with assumed multipliers.",
    "The reference table is unverified and author-compiled; no sample size or collection method is recorded.",
    "The range is a heuristic band, not a statistical confidence interval.",
    "No confidence percentage is reported because there is no evidence to compute one.",
    "Compare against employer-published salary ranges and verified sources before relying on this.",
]

SOURCE_HIERARCHY = [
    {"tier": "government", "reliability": "High for population-level benchmarks", "usage": "Baseline context (e.g. PLFS, Labour Bureau Occupational Wage Survey). Not specific to software roles."},
    {"tier": "verified_employer", "reliability": "High for the specific vacancy", "usage": "Direct benchmark (employer-published salary ranges)."},
    {"tier": "licensed_dataset", "reliability": "Depends on methodology", "usage": "Model training."},
    {"tier": "voluntary_submission", "reliability": "Variable", "usage": "Supporting evidence only."},
    {"tier": "unverified", "reliability": "Low", "usage": "Excluded from training; flagged when used for illustration."},
]


def _validate_inputs(job_title: str, industry: str, location: str, education: str, years: float) -> list[str]:
    catalog.require_key("role", job_title, catalog.roles())
    catalog.require_key("industry", industry, catalog.industries())
    catalog.require_key("location", location, catalog.locations())
    catalog.require_key("education", education, catalog.education_levels())
    if not isinstance(years, (int, float)) or isinstance(years, bool) or years != years:
        raise ValidationFailure("years_experience must be a number.", {"field": "years_experience"})
    if years < 0 or years > 50:
        raise ValidationFailure("years_experience must be between 0 and 50.", {"field": "years_experience"})
    warnings: list[str] = []
    minimum = catalog.roles()[job_title]["min_typical_years"]
    if years < minimum:
        warnings.append(
            f"{years:g} years of experience is below the typically expected {minimum}+ for this title; "
            "the estimate may be too high for you."
        )
    return warnings


def _try_trained_model(job_title: str, industry: str, location: str, education: str,
                       years: float, currency: str) -> dict | None:
    loaded = load_trained_model()
    if loaded is None:
        return None
    pipe, report = loaded
    if report["currency"] != currency:
        return None
    features = report["features"]
    row = {
        "job_title": normalise_title(catalog.roles()[job_title]["label"].split("(")[0]),
        "location": location.replace("_", " "),
        "industry": industry.replace("_", " "),
        "education": education.replace("_", " "),
        "years_experience": years,
    }
    frame = pd.DataFrame([{k: row[k] for k in features}])
    # Refuse to extrapolate over categories the model never saw.
    encoder = pipe.named_steps["prep"].named_transformers_["cat"]
    cat_cols = [c for c in features if c != "years_experience"]
    for col, known in zip(cat_cols, encoder.categories_):
        if frame.iloc[0][col] not in set(known):
            return None
    point = float(pipe.predict(frame)[0])
    step = catalog.currencies()[currency]["rounding"]
    return {
        "estimate": round_to(point, step),
        "range_low": round_to(max(point + report["holdout_residual_p10"], 0), step),
        "range_high": round_to(point + report["holdout_residual_p90"], step),
        "report": report,
    }


def estimate_salary(job_title: str, industry: str, location: str, education: str, years_experience: float) -> dict:
    warnings = _validate_inputs(job_title, industry, location, education, years_experience)
    base = baseline_estimate(job_title, industry, location, education, years_experience)
    currency = base["currency"]

    trained = _try_trained_model(job_title, industry, location, education, years_experience, currency)
    if trained:
        report = trained["report"]
        return {
            "method": "trained_model",
            "currency": currency,
            "estimate": trained["estimate"],
            "range_low": trained["range_low"],
            "range_high": trained["range_high"],
            "range_basis": "10th-90th percentile of held-out residuals added to the point prediction.",
            "inputs": {"job_title": job_title, "industry": industry, "location": location,
                       "education": education, "years_experience": years_experience},
            "factors": [],
            "baseline_comparison": {"estimate": base["estimate"]},
            "evidence": {
                "evidence_level": "model_evaluated",
                "rows_total_validated": report["rows_total_validated"],
                "source_tier_mix": report["source_tier_mix"],
                "test_metrics": report["test_metrics"],
                "cross_validation": report["cross_validation"],
                "trained_at": report["trained_at"],
            },
            "limitations": report["limitations"],
            "warnings": warnings,
        }

    return {
        "method": "transparent_baseline",
        "currency": currency,
        "estimate": base["estimate"],
        "range_low": base["range_low"],
        "range_high": base["range_high"],
        "range_basis": base["range_basis"],
        "inputs": {"job_title": job_title, "industry": industry, "location": location,
                   "education": education, "years_experience": years_experience},
        "factors": base["factors"],
        "evidence": {
            "evidence_level": "illustrative",
            "source_tier": "unverified",
            "sample_size": None,
            "statistical_confidence": None,
            "data_description": "Author-compiled reference table from the original prototype (2024-25, sources not recorded).",
            "model_evaluation": None,
        },
        "limitations": BASELINE_LIMITATIONS,
        "warnings": warnings,
    }
