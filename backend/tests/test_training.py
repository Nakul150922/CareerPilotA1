import json

import pytest

from app.errors import InsufficientDataError
from app.salary import training


def test_refuses_to_train_on_too_little_data(synthetic_salary_frame):
    with pytest.raises(InsufficientDataError) as exc:
        training.train_model(synthetic_salary_frame.head(20), "INR")
    assert exc.value.details["validated_rows"] <= 20


def test_refuses_when_currency_has_no_rows(synthetic_salary_frame):
    with pytest.raises(InsufficientDataError):
        training.train_model(synthetic_salary_frame, "USD")


def test_trains_and_reports_real_metrics(synthetic_salary_frame):
    pipe, report = training.train_model(synthetic_salary_frame, "INR", min_rows=100)
    m = report["test_metrics"]
    assert set(m) == {"mae", "rmse", "r2", "median_absolute_error"}
    assert m["rmse"] >= m["mae"] >= 0 and -1 <= m["r2"] <= 1
    assert report["rows_train"] + report["rows_test"] == report["rows_total_validated"]
    assert report["cross_validation"]["folds"] == 5 and report["random_seed"] == 42


def test_training_is_reproducible(synthetic_salary_frame):
    _, a = training.train_model(synthetic_salary_frame, "INR", min_rows=100)
    _, b = training.train_model(synthetic_salary_frame, "INR", min_rows=100)
    assert a["test_metrics"] == b["test_metrics"]


def test_persist_and_reload(tmp_path, synthetic_salary_frame):
    csv = tmp_path / "s.csv"
    synthetic_salary_frame.to_csv(csv, index=False)
    before = csv.read_bytes()
    report = training.train_and_save(csv, "INR", min_rows=100, out_dir=tmp_path / "m")
    assert csv.read_bytes() == before
    loaded = training.load_trained_model(tmp_path / "m")
    assert loaded is not None and loaded[1]["currency"] == "INR"
    assert json.loads((tmp_path / "m" / training.REPORT_FILE).read_text())["rows_total_validated"] == report["rows_total_validated"]


def test_no_model_present_returns_none(tmp_path):
    assert training.load_trained_model(tmp_path) is None


def test_service_uses_trained_model_when_available(tmp_path, monkeypatch, synthetic_salary_frame):
    from app.salary import service
    csv = tmp_path / "s.csv"
    synthetic_salary_frame.to_csv(csv, index=False)
    training.train_and_save(csv, "INR", min_rows=100, out_dir=tmp_path / "m")
    monkeypatch.setattr(service, "load_trained_model", lambda: training.load_trained_model(tmp_path / "m"))
    r = service.estimate_salary("software_engineer", "fintech", "bangalore", "bachelor", 5)
    assert r["method"] == "trained_model" and r["evidence"]["test_metrics"]["mae"] >= 0
    # A role the model never saw falls back to the baseline rather than extrapolating.
    r2 = service.estimate_salary("cto", "fintech", "bangalore", "bachelor", 15)
    assert r2["method"] == "transparent_baseline"
