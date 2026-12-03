# Model methodology

## Current default: transparent baseline (not a trained model)
```
estimate = reference_salary[role, currency]
           x industry_multiplier
           x us_city_multiplier        (USD locations only)
           x (1 + ln(1 + years) x k)   k = 0.26, or 0.16 for principal/distinguished/CTO/VP roles
           (education: not applied)
```
Rounded to the currency's rounding step. Range = estimate x (1 +/- 0.30).

What is and is not evidence:
- `reference_benchmarks.csv`: author-compiled, unverified, sources not recorded.
- Industry, US-city and experience parameters are **assumptions**, not fitted. They live in `catalog.json` and `estimator.py` as named constants.
- The +/-30% band is a heuristic, **not** a confidence interval. No confidence percentage, sample size or accuracy is reported.
- Education is not applied because nothing here statistically justifies a specific premium.
- Missing reference rows raise an error; there is no silent default salary.
- Implausible inputs (e.g. 1 year of experience for a CTO) produce a warning.

## Trained pipeline (available, not bundled)
Input CSV columns: required `job_title, location, years_experience, annual_salary, currency`; optional `industry, education, company_size, observation_year, source, source_tier`.

1. **Validation** (`data_quality.py`): required columns, numeric coercion, missing-value counts, salary range (1 to 1e9), experience (0-50), ISO currency whitelist, title normalisation, source-tier normalisation (unknown -> `unverified`), duplicate removal after normalisation. Original file is never modified; a `QualityReport` lists everything dropped.
2. **Single currency:** training is per currency (`--currency INR`). There is no FX conversion.
3. **Guard rail:** fewer than 300 validated rows (configurable) -> `INSUFFICIENT_DATA`, no model written.
4. **Features:** one-hot categorical (job title, location, industry, education if informative) + years of experience.
5. **Model:** `RandomForestRegressor(n_estimators=300, random_state=42)` inside a scikit-learn `Pipeline`.
6. **Evaluation:** 80/20 split (seed 42); 5-fold CV on the training part; metrics on the held-out part: MAE, RMSE, R², median absolute error. Reported range uses the 10th-90th percentile of held-out residuals.
7. **Persistence:** `models/salary_model.joblib` + `salary_model_report.json` (git-ignored).
8. **Serving:** used only when the currency matches and every categorical value was seen in training; otherwise the baseline is used and says so.

Metrics describe performance on *your* dataset and should not be generalised.

## Data-source hierarchy
| Tier | Reliability | Usage |
|---|---|---|
| government | High for population-level benchmarks | Baseline context only. E.g. MoSPI Periodic Labour Force Survey, Labour Bureau Occupational Wage Survey. Occupational averages are not software-engineer benchmarks. |
| verified_employer | High for the specific vacancy | Direct benchmark (employer-published ranges) |
| licensed_dataset | Depends on methodology | Model training |
| voluntary_submission | Variable | Supporting evidence |
| unverified | Low | Excluded or flagged |

The tier is a column in the data schema; the training report records the tier mix. Check the licence and terms of any dataset before committing or redistributing it.

## Known gaps
No bundled dataset; no recency weighting yet (the `observation_year` column is accepted but unused); no company-size feature; no prediction intervals beyond residual quantiles.
