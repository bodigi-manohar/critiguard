"""FastAPI service: validation, rate limiting, safe errors. Original code on FastAPI/slowapi."""
import logging
import os
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .classify import merge, score
from .config import get_settings
from .exceptions import CritiGuardError
from .orchestrator import run
from .safety import sanitize
from .schemas import AnalysisResult, AnalyzeRequest, Classification, Workflow

log = logging.getLogger("critiguard.api")
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="CritiGuard AI", version="0.1.0")
app.state.limiter = limiter
_RATE = get_settings().rate_limit


def _error(status: int, code: str, message: str) -> JSONResponse:
    cid = uuid.uuid4().hex[:12]
    return JSONResponse(status_code=status, content={
        "error": code, "message": message, "correlation_id": cid})


@app.exception_handler(CritiGuardError)
async def _app_error(request: Request, exc: CritiGuardError) -> JSONResponse:
    log.warning("%s: %s", exc.code, exc.detail[:200])  # never log the user's task text
    return _error(exc.status, exc.code, exc.user_message)


@app.exception_handler(RequestValidationError)
async def _bad_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    return _error(422, "invalid_input", "The input is missing or not valid.")


@app.exception_handler(RateLimitExceeded)
async def _limited(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return _error(429, "rate_limited", "Too many requests. Please slow down.")


@app.exception_handler(Exception)
async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error")
    return _error(500, "internal_error", "Something went wrong. Please try again.")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """The API has no page of its own: send browsers to the Streamlit UI."""
    return RedirectResponse(os.getenv("CRITIGUARD_UI", "http://localhost:8501"))


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/classify", response_model=Classification)
@limiter.limit(_RATE)
def classify(request: Request, body: AnalyzeRequest) -> Classification:
    clean = sanitize(body.task, get_settings().max_input_chars)
    return merge(score(clean.text), override=body.criticality_override,
                 reason=body.override_reason)


@app.post("/v1/analyze/{workflow}", response_model=AnalysisResult)
@limiter.limit(_RATE)
def analyze(request: Request, workflow: Workflow, body: AnalyzeRequest) -> AnalysisResult:
    return run(workflow, body.task, override=body.criticality_override,
               reason=body.override_reason)
