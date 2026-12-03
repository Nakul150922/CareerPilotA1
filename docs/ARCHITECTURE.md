# Architecture

## Principles
- **One source of business logic.** All calculation lives in Python; the browser only collects input and renders results.
- **Separation of concerns.** HTTP handling (`main.py`) is separate from services (`salary/service.py`, `coach/service.py`), pure calculators (`salary/estimator.py`, `compensation/calculator.py`) and data pipelines (`salary/data_quality.py`, `salary/training.py`).
- **Honest by construction.** Missing evidence raises `INSUFFICIENT_DATA` instead of falling back to a guess; every response carries its method, evidence level and limitations.
- **Secrets stay server-side.**

## Components
| Module | Responsibility |
|---|---|
| `app/main.py` | Routes, security headers, error envelope, CORS (opt-in), rate limiter, static frontend |
| `app/config.py` | Environment-based settings (`ANTHROPIC_API_KEY`, model, CORS, limits) |
| `app/catalog.py` | Roles, industries, locations, currencies from `data/catalog.json` |
| `app/salary/estimator.py` | Deterministic baseline: reference lookup x multipliers, named constants, factor explanations |
| `app/salary/service.py` | Input validation, plausibility warnings, chooses trained model vs baseline, structured result |
| `app/salary/data_quality.py` | Read-only CSV validation/cleaning and `QualityReport` |
| `app/salary/training.py` | RandomForest pipeline, evaluation, persistence, refuses to train on too little data |
| `app/compensation/` | Pydantic offer model; vesting, projection, comparison |
| `app/coach/` | Request/response schemas, provider adapter (`LLMProvider`/`AnthropicProvider`), prompt building, response validation, labelled rule-based fallback |
| `frontend/js/` | ES modules: `api`, `dom` (safe DOM builder), `format`, one module per tab |

## Request flows
**Salary:** browser -> `POST /api/salary/estimate` -> validate against catalogue -> try trained model (only if an artefact exists, currency matches and every category was seen in training) -> otherwise baseline -> factors, evidence, limitations.

**Coach:** browser -> `POST /api/coach/advice` -> Pydantic validation (character whitelist on free text) -> rate limit -> if key configured: prompt (user fields passed as JSON data) -> provider -> extract JSON -> validate against `LLMAdvice` -> merge with our own reference estimate -> `CoachAdvice(source="llm")`. If the LLM fails or returns invalid output the API returns `502`; it never substitutes canned text. If no key is configured it returns `source="rule_based_prototype"`.

## Error handling
All errors use `{"error": {"code", "message", "details"}}`. Domain errors map to 4xx/502; unexpected exceptions are logged server-side and returned as a generic `INTERNAL_ERROR`.

## Security controls
CSP (`script-src 'self'`), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; no `innerHTML`; request size bounded by field limits; log lines never include request headers or keys; Docker image runs as a non-root user.

## Extending
Add a new LLM vendor by implementing `LLMProvider.complete`. Add data by dropping a validated CSV and running the training CLI.
