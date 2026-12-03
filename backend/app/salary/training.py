"""Reproducible RandomForest training and evaluation.

This pipeline only trains when it is given a dataset that passes validation
*and* is large enough. It will refuse to train otherwise, because a model fitted
to a handful of rows would produce numbers that look precise but are not.

No dataset ships with this repository, so no trained model ships either. All
metrics are computed on a held-out test split and by cross-validation; nothing
here hard-codes an accuracy figure.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ..config import MODEL_DIR
from ..errors import InsufficientDataError
from .data_quality import read_salary_csv, validate_salary_frame

RANDOM_SEED = 42
TEST_FRACTION = 0.2
CV_FOLDS = 5
# Below this many validated rows the pipeline refuses to train. It is a guard
# rail, not a guarantee of quality: more rows are needed for stable estimates.
DEFAULT_MIN_ROWS = 300
N_ESTIMATORS = 300

CATEGORICAL_FEATURES = ["job_title", "location", "industry", "education"]
NUMERIC_FEATURES = ["years_experience"]
TARGET = "annual_salary"
MODEL_FILE = "salary_model.joblib"
REPORT_FILE = "salary_model_report.json"


def build_pipeline(categorical: list[str], numeric: list[str]) -> Pipeline:
    pre = ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=1), categorical),
            ("num", "passthrough", numeric),
        ]
    )
    forest = RandomForestRegressor(n_estimators=N_ESTIMATORS, random_state=RANDOM_SEED, n_jobs=1)
    return Pipeline([("prep", pre), ("rf", forest)])


def _usable_categoricals(df: pd.DataFrame) -> list[str]:
    """Use optional categorical columns only if they are present and not all-empty."""
    cols = []
    for col in CATEGORICAL_FEATURES:
        if col in df.columns and df[col].notna().any() and df[col].nunique() > 1:
            cols.append(col)
    return cols


def evaluate(y_true, y_pred) -> dict:
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)),
        "median_absolute_error": float(median_absolute_error(y_true, y_pred)),
    }


def train_model(df: pd.DataFrame, currency: str, min_rows: int = DEFAULT_MIN_ROWS) -> tuple[Pipeline, dict]:
    """Train on validated rows for a single currency and return (pipeline, report)."""
    clean, quality = validate_salary_frame(df)
    subset = clean[clean["currency"] == currency.upper()].copy()
    if len(subset) < min_rows:
        raise InsufficientDataError(
            f"Only {len(subset)} validated {currency.upper()} rows are available; "
            f"at least {min_rows} are required to train. Not training a model.",
            {"validated_rows": len(subset), "required": min_rows, "currency": currency.upper()},
        )
    categorical = _usable_categoricals(subset)
    features = categorical + NUMERIC_FEATURES
    for col in categorical:
        subset[col] = subset[col].fillna("unknown")
    X, y = subset[features], subset[TARGET].astype(float)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=TEST_FRACTION, random_state=RANDOM_SEED)
    pipe = build_pipeline(categorical, NUMERIC_FEATURES)

    cv = KFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_SEED)
    cv_r2 = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="r2")
    cv_mae = -cross_val_score(pipe, X_train, y_train, cv=cv, scoring="neg_mean_absolute_error")

    pipe.fit(X_train, y_train)
    test_metrics = evaluate(y_test, pipe.predict(X_test))
    # Residual quantiles on the held-out set give an empirical (not parametric) error band.
    residuals = (y_test.to_numpy() - pipe.predict(X_test))
    pipe.fit(X, y)  # refit on all validated rows for the persisted artefact

    report = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "algorithm": "RandomForestRegressor",
        "random_seed": RANDOM_SEED,
        "n_estimators": N_ESTIMATORS,
        "currency": currency.upper(),
        "features": features,
        "rows_total_validated": int(len(subset)),
        "rows_train": int(len(X_train)),
        "rows_test": int(len(X_test)),
        "test_metrics": test_metrics,
        "cross_validation": {
            "folds": CV_FOLDS,
            "r2_mean": float(cv_r2.mean()),
            "r2_std": float(cv_r2.std()),
            "mae_mean": float(cv_mae.mean()),
            "mae_std": float(cv_mae.std()),
        },
        "holdout_residual_p10": float(np.percentile(residuals, 10)),
        "holdout_residual_p90": float(np.percentile(residuals, 90)),
        "source_tier_mix": quality.rows_by_source_tier,
        "data_quality": quality.to_dict(),
        "limitations": [
            "Metrics describe fit on this dataset only; they do not guarantee accuracy on new employers or cities.",
            "Residual-based range assumes future errors look like held-out errors.",
            "No currency conversion: the model covers a single currency.",
        ],
    }
    return pipe, report


def train_and_save(csv_path: str | Path, currency: str, min_rows: int = DEFAULT_MIN_ROWS,
                   out_dir: str | Path | None = None) -> dict:
    out = Path(out_dir) if out_dir else MODEL_DIR
    out.mkdir(parents=True, exist_ok=True)
    pipe, report = train_model(read_salary_csv(csv_path), currency, min_rows)
    joblib.dump(pipe, out / MODEL_FILE)
    (out / REPORT_FILE).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def load_trained_model(model_dir: str | Path | None = None) -> tuple[Pipeline, dict] | None:
    """Return (pipeline, report) if a trained artefact exists, else ``None``."""
    base = Path(model_dir) if model_dir else MODEL_DIR
    model_path, report_path = base / MODEL_FILE, base / REPORT_FILE
    if not (model_path.is_file() and report_path.is_file()):
        return None
    return joblib.load(model_path), json.loads(report_path.read_text(encoding="utf-8"))
