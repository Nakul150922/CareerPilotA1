import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

SALARY = dict(job_title="software_engineer", industry="fintech", location="bangalore", education="bachelor", years_experience=3)
OFFER = dict(name="A", currency="INR", base_salary=1_000_000)
COACH = dict(job_title="Software Engineer", location="Bangalore", experience=2, current_offer=1_200_000,
             target_salary=1_500_000, scenario="counter_offer")


def test_health_and_metadata(client):
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/metadata").json()
    assert meta["system"]["salary_method"] == "transparent_baseline" and meta["system"]["limitations"]
    assert any(l["key"] == "delhi_ncr" for l in meta["locations"])


def test_salary_response_schema(client):
    r = client.post("/api/salary/estimate", json=SALARY)
    assert r.status_code == 200
    body = r.json()
    for key in ("method", "currency", "estimate", "range_low", "range_high", "inputs", "factors", "evidence", "limitations", "warnings"):
        assert key in body
    assert {f["name"] for f in body["factors"]} == {"Role benchmark", "Industry", "Location", "Experience", "Education"}


@pytest.mark.parametrize("patch", [dict(years_experience=-2), dict(years_experience="abc"), dict(job_title=""), dict(extra=1), dict(job_title="nonsense")])
def test_salary_validation_errors_are_structured(client, patch):
    r = client.post("/api/salary/estimate", json={**SALARY, **patch})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_INPUT"


def test_compensation_endpoints(client):
    r = client.post("/api/compensation/calculate", json={**OFFER, "bonus_target_pct": 10})
    assert r.status_code == 200 and r.json()["year1"]["total"] == 1_100_000
    r = client.post("/api/compensation/compare", json={"offers": [OFFER, {**OFFER, "name": "B", "base_salary": 900_000}]})
    assert r.status_code == 200 and r.json()["rankings"]["year1_total"][0]["name"] == "A"


def test_compare_validation(client):
    assert client.post("/api/compensation/compare", json={"offers": [OFFER]}).status_code == 422
    mixed = client.post("/api/compensation/compare", json={"offers": [OFFER, {**OFFER, "currency": "USD"}]})
    assert mixed.status_code == 422 and mixed.json()["error"]["code"] == "INVALID_INPUT"


def test_coach_schema_and_label(client):
    r = client.post("/api/coach/advice", json=COACH)
    assert r.status_code == 200
    b = r.json()
    assert b["source"] == "rule_based_prototype"
    for key in ("market_positioning", "negotiation_strategy", "suggested_counteroffer", "talking_points", "potential_risks", "script"):
        assert key in b


def test_coach_rejects_bad_input(client):
    assert client.post("/api/coach/advice", json={**COACH, "job_title": "<img onerror=x>"}).status_code == 422
    assert client.post("/api/coach/advice", json={}).status_code == 422


def test_coach_rate_limit(monkeypatch):
    monkeypatch.setenv("COACH_RATE_LIMIT_PER_MINUTE", "2")
    c = TestClient(create_app())
    codes = [c.post("/api/coach/advice", json=COACH).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_llm_failure_returns_502_not_fake_advice(monkeypatch):
    import httpx
    from app.coach import providers
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-1234")
    real_client = httpx.Client
    monkeypatch.setattr(providers.httpx, "Client",
                        lambda **kw: real_client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    c = TestClient(create_app())
    r = c.post("/api/coach/advice", json=COACH)
    assert r.status_code == 502 and r.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert "sk-test-1234" not in r.text


def test_unexpected_error_hides_stack_trace(monkeypatch):
    import app.main as m
    monkeypatch.setattr(m, "estimate_salary", lambda *a, **k: 1 / 0)
    c = TestClient(m.create_app(), raise_server_exceptions=False)
    r = c.post("/api/salary/estimate", json=SALARY)
    assert r.status_code == 500 and "Traceback" not in r.text and "ZeroDivision" not in r.text
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"


def test_security_headers_present(client):
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff" and "script-src 'self'" in h["content-security-policy"]


def test_no_cors_by_default_and_explicit_when_configured(monkeypatch):
    c = TestClient(create_app())
    assert "access-control-allow-origin" not in c.get("/api/health", headers={"Origin": "https://evil.example"}).headers
    monkeypatch.setenv("CORS_ORIGINS", "https://good.example")
    c2 = TestClient(create_app())
    assert c2.get("/api/health", headers={"Origin": "https://good.example"}).headers["access-control-allow-origin"] == "https://good.example"


def test_api_key_never_in_metadata_or_frontend(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-value")
    c = TestClient(create_app())
    assert "sk-ant-secret-value" not in c.get("/api/metadata").text
    root = Path(__file__).resolve().parents[2]
    for path in list((root / "frontend").rglob("*")) + list((root / "backend/app").rglob("*.py")):
        if path.is_file():
            assert "sk-ant" not in path.read_text(encoding="utf-8", errors="ignore"), path
