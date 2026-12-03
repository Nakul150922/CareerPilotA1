# CareerPilot AI

Transparent salary estimates, compensation comparison and negotiation coaching. Every number comes with the assumptions behind it, and the app tells you plainly when it is *not* backed by evidence.

> **Status:** portfolio / educational project. It does not ship with a trained salary model or a verified salary dataset. See [Known limitations](#known-limitations).

## Problem statement
Salary tools usually show a single confident number with no explanation. Candidates comparing offers also tend to mix guaranteed pay with uncertain pay (bonus, equity). CareerPilot AI explains how an estimate was built, separates guaranteed from variable compensation, and refuses to invent confidence figures.

## Implemented features
| Area | What exists |
|---|---|
| Salary Predictor | Deterministic baseline estimator with a factor-by-factor explanation, heuristic range, warnings for implausible inputs, and an explicit "unverified data" label. Automatically uses a trained model if one has been trained (see below). |
| Compensation Intelligence | *Compare offers* (2-4 offers) and *Detailed calculation*: base, expected bonus, sign-on, equity with real vesting schedules (cliff; monthly/quarterly/annual), benefits, retirement contribution, guaranteed vs variable split, 5-year projection. |
| AI Negotiation Coach | FastAPI endpoint that builds a structured prompt, calls an LLM **server-side**, validates the JSON reply against a schema, and returns structured advice. Without an API key it returns a rule-based result labelled "Prototype - not AI". |
| About & Methodology | Live view of the current method, limitations, data-source reliability hierarchy and (if present) held-out metrics. |
| Data pipeline (CLI) | CSV validation (columns, types, duplicates, missing values, salary/experience ranges, currency codes, title normalisation) with a data-quality report; reproducible RandomForest training with train/test split, 5-fold CV, MAE/RMSE/R²/MedAE and Joblib persistence. |

## Technology stack
Python 3.12, FastAPI, Pydantic v2, pandas, NumPy, scikit-learn, Joblib, httpx; vanilla ES-module JavaScript (no framework, no build step); pytest; Node's built-in test runner.

## Architecture
```mermaid
flowchart LR
  B[Browser UI - vanilla JS] -->|JSON| A[FastAPI app]
  A --> S[Salary service]
  A --> C[Compensation calculator]
  A --> K[Coach service]
  S --> E[Baseline estimator + reference CSV]
  S -.->|if artefact exists| M[(Trained model .joblib)]
  K --> P[LLM provider adapter]
  P -->|server-side key| L[(LLM API)]
  K --> R[Rule-based prototype]
  T[CLI: validate / train] --> D[Data-quality pipeline] --> M
```
Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Application workflow
1. The browser loads `/api/metadata` (roles, locations, currencies, current method/limitations).
2. Each tab posts structured JSON to the API; all calculations happen in Python, so there is a single source of business logic.
3. Responses include their evidence level and limitations, which the UI shows next to the result.

## ML methodology
Short version: **no trained model is bundled**, so the default is a transparent baseline (reference-table lookup x documented multipliers). The training pipeline exists and is tested, but refuses to train below a minimum number of validated rows and reports only measured metrics. Full detail: [docs/MODEL_METHODOLOGY.md](docs/MODEL_METHODOLOGY.md).

## Dataset information and sources
`backend/data/reference_benchmarks.csv` is the author-compiled table carried over from the original prototype (2024-25, underlying sources not recorded) and is therefore tagged `source_tier = unverified`. Do not treat it as market data. A reliability hierarchy (government statistics > verified employer disclosures > licensed datasets > voluntary submissions > unverified claims) is encoded in the data schema and described in the methodology doc.

## Model evaluation metrics
None are published, because no model has been trained on a reliable dataset. When you train one, the metrics are written to `backend/models/salary_model_report.json` and appear in the About tab.

## API documentation
See [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md). Interactive docs at `/api/docs` while the server runs.

## Installation and running locally
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # optional: add ANTHROPIC_API_KEY
cd backend
uvicorn app.main:app --reload --port 8000
# open http://localhost:8000
```
To enable the AI coach export the key in your shell or load `.env` (e.g. `set -a; source ../.env; set +a`). The key is read only by the server.

Docker: `docker build -t careerpilot . && docker run --env-file .env -p 8000:8000 careerpilot`

Validate or train on your own data (see the methodology doc for the CSV format):
```bash
cd backend
python -m app.salary.cli validate path/to/salaries.csv
python -m app.salary.cli train path/to/salaries.csv --currency INR
```

## Testing
```bash
pip install -r requirements-dev.txt
cd backend && pytest            # 105 backend tests
cd ../frontend && node --test   # frontend formatting tests
```
CI runs both on every push (`.github/workflows/ci.yml`).

## Security notes
No secrets in front-end code; `.env` is git-ignored; strict Content-Security-Policy (no inline scripts, no `innerHTML`); strict Pydantic validation with length and character limits on free text sent to the LLM; generic error messages (stack traces stay in server logs); same-origin by default with opt-in `CORS_ORIGINS`; in-memory rate limit on the coach endpoint (single process only). `joblib` model files are pickles: only load artefacts you trained yourself.

## Known limitations
- No trained model or verified dataset ships; baseline numbers are illustrative and the multipliers are assumptions.
- No confidence percentage, sample size or accuracy figure is reported because none can be honestly computed.
- Education is collected but not applied (no evidence for a premium).
- India uses one national reference table; no city-level adjustment (Delhi NCR, Bangalore etc. give the same number).
- No live market data, no currency conversion, no tax modelling.
- Offers in a comparison must share a currency.
- The in-memory rate limiter does not work across multiple server processes.
- The coach is only as good as the LLM and the data you give it; always review its output.

## Future improvements
- Source and license a real dataset (e.g. employer-published ranges, Labour Bureau Occupational Wage Survey, PLFS for baselines) and train per-currency models.
- Quantile / conformal intervals instead of the heuristic band.
- Currency conversion from a dated exchange-rate table.
- Persistent rate limiting and request logging; user accounts only if there is a need.
- Optional document intelligence for offer letters (with explicit consent and evaluation).

## Project layout
```
backend/app/        FastAPI app, salary/, compensation/, coach/
backend/data/       catalog.json, reference_benchmarks.csv
backend/tests/      pytest suite
frontend/           index.html, css/, js/ (ES modules), tests/
docs/               AUDIT, ARCHITECTURE, MODEL_METHODOLOGY, API_DOCUMENTATION
```
Licence: MIT.
