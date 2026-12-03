# Technical audit of the original project (SalaryML / CareerPilot AI)

Scope: the original `CareerPilot_GitHub_Final.zip` (HTML/CSS/JS only). Each finding was verified against source, not the README.
"Fix" shows what this version does about it.

| # | Finding (evidence) | Severity | Fix |
|---|---|---|---|
| 1 | The "ML model" is a hard-coded lookup of base salaries times multipliers (`MODEL.predict`, `script.js`). No dataset, training or evaluation exists. README claimed a Random Forest, GridSearch and 94.2% accuracy. | Critical | Replaced with a transparent baseline that says it is not a trained model; real training pipeline added that refuses to run without enough data. All accuracy claims removed. |
| 2 | "Confidence" percentage is a hand-tuned score (`MODEL.confidence`: +2 per year, +10 for big tech, ...). | Critical | Removed. No confidence value is shown because none can be computed. |
| 3 | "Feature importance" is a made-up formula with magic numbers (`computeWeights`: x280, x180, x220). | Critical | Replaced by factor-by-factor effects that sum to the estimate. |
| 4 | Browser called `api.anthropic.com` directly with the placeholder key `REPLACE_WITH_BACKEND_PROXY_ENDPOINT` (twice). It cannot work (CORS, no key) and invites pasting a real key into front-end code. | Critical | All LLM access moved to a FastAPI backend; key read from the server environment only. |
| 5 | On any API failure the coach silently showed canned tips with a fake typewriter effect as if AI-generated. | Critical | Failures now return an explicit error. The no-key fallback is labelled "Prototype — not AI". |
| 6 | Voice "negotiation practice" scored with `Math.random()` (`enhancements.js`). | Critical | Feature removed (genuine speech evaluation is out of scope). |
| 7 | Chatbot and AI output rendered with `innerHTML` from user/model text (`addChatbotMessage`, `formatAIText`): XSS. | High | No `innerHTML`; DOM built with `textContent`; strict CSP. |
| 8 | Compare tab used a fixed `$10,000` threshold for every currency (meaningless for INR/JPY) and added full sign-on to a yearly total while the chart used `signOn/3`. | High | Relative threshold; consistent year-1 definition; unit-tested. |
| 9 | Total-comp tab: `$` hard-coded on sliders; 401k (US) shown to all; vesting "4cliff" treated as straight-line; "projections" were arbitrary multipliers. | High | Currency-aware inputs; real vesting schedule (cliff, frequency); projections use only user-supplied assumptions (default 0). |
| 10 | Unknown role silently fell back to `110000` (`MODEL.predict`). | High | Raises `INSUFFICIENT_DATA`; no silent defaults. |
| 11 | India had one city (Bangalore); no Delhi NCR. | Medium | Added Indian cities that share one national table, with the limitation stated. |
| 12 | Insights text used `$20-40K` etc. regardless of currency and gave unsupported advice. | Medium | Removed. |
| 13 | README claims with no support: "live market data", "real-time", GDPR/WCAG compliance, authentication, rate limiting, awards, "15-20% average increase", Docker. Placeholder badge links. | High | README rewritten; only implemented features documented. |
| 14 | Duplicate/dead code: `enhancements.html` (unlinked fragment), duplicate theme toggles, fake heat map and "AI skill assessment", test stubs in production code. | Medium | Removed. |
| 15 | No tests, no CI, no licence file despite `package.json` saying MIT. | Medium | 105 pytest tests, 5 JS tests, CI workflow, LICENSE. |
| 16 | Roadmap dated 2024; branding split between SalaryML and CareerPilot AI. | Low | Unified as CareerPilot AI. |

## Not found
No real API key was present in the archive (only the placeholder string).
Rotate any key you may have pasted during development and check git history (`git log -p -S"sk-ant"`).
