"""FastAPI application: JSON API under /api, static frontend at /."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import catalog
from .coach.schemas import SCENARIO_LABELS, CoachAdvice, CoachRequest
from .coach.service import get_advice
from .compensation.calculator import calculate_offer, compare_offers
from .compensation.models import CompareRequest, OfferInput
from .config import FRONTEND_DIR, get_settings
from .errors import CareerPilotError
from .salary.service import BASELINE_LIMITATIONS, SOURCE_HIERARCHY, estimate_salary
from .salary.training import load_trained_model

log = logging.getLogger("careerpilot")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
}


class SalaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    job_title: str = Field(min_length=1, max_length=60)
    industry: str = Field(min_length=1, max_length=60)
    location: str = Field(min_length=1, max_length=60)
    education: str = Field(default="bachelor", min_length=1, max_length=60)
    years_experience: float = Field(ge=0, le=50)


class RateLimiter:
    """Small in-memory sliding-window limiter (per client IP). Single-process only."""

    def __init__(self, limit_per_minute: int):
        self.limit = limit_per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        window = self.hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.limit:
            return False
        window.append(now)
        return True


def error_response(status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or {}}})


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    app = FastAPI(title="CareerPilot AI", version="2.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    limiter = RateLimiter(settings.coach_rate_limit_per_minute)

    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                           allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            if request.url.path.startswith("/api/docs") and name == "Content-Security-Policy":
                continue  # Swagger UI loads assets from a CDN
            response.headers.setdefault(name, value)
        return response

    @app.exception_handler(CareerPilotError)
    async def domain_error(_: Request, exc: CareerPilotError):
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        issues = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]} for e in exc.errors()]
        return error_response(422, "INVALID_INPUT", "Some inputs are invalid.", {"issues": issues})

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)  # stack trace stays in server logs
        return error_response(500, "INTERNAL_ERROR", "Something went wrong on our side. Please try again.")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": app.version}

    @app.get("/api/metadata")
    def metadata():
        cat = catalog.load_catalog()
        trained = load_trained_model()
        return {
            "roles": [{"key": r["key"], "label": r["label"]} for r in cat["roles"]],
            "industries": [{"key": i["key"], "label": i["label"]} for i in cat["industries"]],
            "locations": [{"key": l["key"], "label": l["label"], "currency": l["currency"]} for l in cat["locations"]],
            "education": cat["education"],
            "currencies": cat["currencies"],
            "scenarios": [{"key": k, "label": v} for k, v in SCENARIO_LABELS.items()],
            "system": {
                "salary_method": "trained_model" if trained else "transparent_baseline",
                "trained_model_report": trained[1] if trained else None,
                "coach_mode": "llm" if settings.llm_configured else "rule_based_prototype",
                "limitations": BASELINE_LIMITATIONS,
                "source_hierarchy": SOURCE_HIERARCHY,
            },
        }

    @app.post("/api/salary/estimate")
    def salary_estimate(body: SalaryRequest):
        return estimate_salary(body.job_title, body.industry, body.location, body.education, body.years_experience)

    @app.post("/api/compensation/calculate")
    def compensation_calculate(offer: OfferInput):
        return calculate_offer(offer)

    @app.post("/api/compensation/compare")
    def compensation_compare(body: CompareRequest):
        return compare_offers(body.offers)

    @app.post("/api/coach/advice", response_model=CoachAdvice)
    def coach_advice(body: CoachRequest, request: Request):
        client = request.client.host if request.client else "unknown"
        if not limiter.allow(client):
            return error_response(429, "RATE_LIMITED", "Too many requests. Please wait a minute and try again.")
        return get_advice(body, settings)

    if FRONTEND_DIR.is_dir():
        app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    return app


app = create_app()
