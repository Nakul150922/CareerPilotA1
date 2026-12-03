import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client():
    return TestClient(create_app())


@pytest.fixture()
def synthetic_salary_frame():
    """Entirely SYNTHETIC data used only to exercise the pipeline in tests."""
    rng = np.random.default_rng(0)
    n = 400
    titles = rng.choice(["software engineer", "data analyst", "product manager"], n)
    base = {"software engineer": 900000, "data analyst": 600000, "product manager": 1500000}
    years = rng.integers(0, 12, n)
    salary = [base[t] * (1 + 0.08 * y) * rng.normal(1, 0.05) for t, y in zip(titles, years)]
    return pd.DataFrame({
        "job_title": titles, "location": rng.choice(["bangalore", "pune"], n),
        "industry": rng.choice(["it_services", "fintech"], n), "education": "bachelor",
        "years_experience": years.astype(str), "annual_salary": [f"{s:.0f}" for s in salary],
        "currency": "INR", "source_tier": "licensed_dataset",
    })
