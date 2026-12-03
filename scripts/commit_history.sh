#!/usr/bin/env bash
# Creates a meaningful commit history for the upgrade in your existing clone.
# Usage: copy this project's files into your clone (after deleting the old ones), then run:
#   bash scripts/commit_history.sh
set -euo pipefail
c() { git add -A -- "${@:2}" 2>/dev/null || true; git diff --cached --quiet || git commit -q -m "$1"; }

# 1. Remove the old prototype and its misleading claims (stages deletions of tracked files only)
git rm -rq --ignore-unmatch index.html script.js styles.css enhancements.html enhancements.css enhancements.js package.json DATA_MODEL_ANALYSIS.md 2>/dev/null || true
git add -u -- . ':!README.md'
git diff --cached --quiet || git commit -q -m "chore: remove prototype with simulated AI, fake scores and unsupported claims"

c "chore: add project config, licence and secret-safe .gitignore" .gitignore .env.example LICENSE requirements.txt requirements-dev.txt
c "feat: add Python data model, catalogue and reference benchmarks" backend/app/__init__.py backend/app/config.py backend/app/errors.py backend/app/catalog.py backend/data
c "feat: add Python salary data validation pipeline" backend/app/salary/__init__.py backend/app/salary/data_quality.py backend/app/salary/cli.py
c "feat: add transparent salary estimator with factor explanations" backend/app/salary/estimator.py backend/app/salary/service.py
c "feat: add reproducible RandomForest training and evaluation pipeline" backend/app/salary/training.py
c "feat: add compensation engine with vesting, projections and comparison" backend/app/compensation
c "feat: add secure negotiation coach with provider adapter and schema validation" backend/app/coach
c "feat: add FastAPI app with security headers, error envelope and rate limiting" backend/app/main.py
c "test: add backend test suite for validation, estimation, compensation, training, coach and API" backend/tests backend/pytest.ini
c "feat: rebuild frontend as four-tab app without innerHTML or inline scripts" frontend
c "docs: add audit, architecture, methodology and API documentation" docs
c "docs: rewrite README to describe only implemented functionality" README.md
c "ci: add GitHub Actions, Dockerfile and commit helper" .github Dockerfile .dockerignore scripts
git add -A; git diff --cached --quiet || git commit -q -m "chore: final cleanup"
git log --oneline
