# API documentation

Base URL: `http://localhost:8000`. Interactive Swagger UI: `/api/docs`.

## Error format
```json
{"error": {"code": "INVALID_INPUT", "message": "Some inputs are invalid.", "details": {"issues": [{"field": "years_experience", "message": "..."}]}}}
```
| Code | HTTP | Meaning |
|---|---|---|
| `INVALID_INPUT` | 422 | Schema or business-rule validation failed |
| `INSUFFICIENT_DATA` | 422 | No evidence to answer honestly |
| `RATE_LIMITED` | 429 | Coach rate limit exceeded |
| `LLM_UNAVAILABLE` / `LLM_INVALID_RESPONSE` | 502 | LLM call failed or returned an invalid response (no fallback is substituted) |
| `INTERNAL_ERROR` | 500 | Unexpected; details only in server logs |

## GET `/api/health`
`{"status":"ok","version":"2.0.0"}`

## GET `/api/metadata`
Roles, industries, locations (with currency), education levels, currencies, coach scenarios and a `system` block: `salary_method` (`transparent_baseline` | `trained_model`), `coach_mode` (`llm` | `rule_based_prototype`), `limitations`, `source_hierarchy`, and the trained-model report if one exists.

## POST `/api/salary/estimate`
```json
{"job_title":"junior_engineer","industry":"it_services","location":"delhi_ncr","education":"bachelor","years_experience":0.5}
```
Keys come from `/api/metadata`. Response fields: `method`, `currency`, `estimate`, `range_low`, `range_high`, `range_basis`, `inputs`, `factors[]` (`name,input,multiplier,effect,status,note`), `evidence` (`evidence_level`, `source_tier`, `sample_size` = null for the baseline, test metrics for a trained model), `limitations[]`, `warnings[]`.

## POST `/api/compensation/calculate`
One offer (all amounts annual):
```json
{"name":"My offer","currency":"INR","base_salary":1200000,"bonus_target_pct":10,"bonus_expected_payout_pct":100,
 "sign_on_bonus":100000,"equity_grant_value":800000,"vesting_years":4,"vesting_cliff_months":12,
 "vesting_frequency":"monthly","equity_value_change_pct_per_year":0,"benefits_annual":50000,
 "retirement_employer_contribution_annual":0,"annual_raise_pct":0}
```
Response: `year1` (components, `guaranteed`, `variable`, `variable_share_pct`, `total`), `projection[5]`, `five_year_total`, `equity_vesting`, `assumptions[]`.
`Year 1 total = base + expected bonus + year-1 vested equity + sign-on + benefits + retirement contribution`. Unknown fields are rejected.

## POST `/api/compensation/compare`
`{"offers":[<offer>, <offer>]}` (2-4, same currency). Response: `offers[]` (as above), `rankings` (`year1_total`, `year1_guaranteed`, `five_year_total`), `summary`, `notes`.

## POST `/api/coach/advice`
```json
{"job_title":"Software Engineer","location":"Bangalore","experience":2,"current_offer":1200000,"target_salary":1500000,"currency":"INR","scenario":"counter_offer"}
```
`scenario`: `counter_offer, raise, competing_offer, equity, remote_pay, first_job, career_gap, underpaid`. Free text is limited to 80 characters of letters, digits, spaces and `. , & + / ( ) ' -`.

Response: `source` (`llm` | `rule_based_prototype`), `provider`, `market_positioning`, `negotiation_strategy`, `suggested_counteroffer{amount,currency,rationale}`, `talking_points[]`, `potential_risks[]`, `script`, `disclaimer`.

## Configuration
See `.env.example`. `ANTHROPIC_API_KEY` is read only by the server and never returned by any endpoint.
