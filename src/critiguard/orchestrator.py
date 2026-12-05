"""Workflow orchestration with graceful degradation. Original implementation."""
import json
import logging
import time
from collections.abc import Callable
from typing import Any

from .classify import merge, score
from .config import Settings, get_settings
from .exceptions import LLM_FAILURES
from .kb import KB, validate_refs
from .llm import build_chain, invoke_validated
from .prompts import SPECS
from .safety import enforce_medical, sanitize
from .schemas import AnalysisResult, Level, Workflow

log = logging.getLogger(__name__)
FLOOR: dict[str, Level] = {"ecommerce": "medium", "medical": "high", "quantum": "low"}
FALLBACK_GUIDANCE = {
    "ecommerce": [
        ("Automate low-impact work (status replies, tagging, drafts); require human approval "
         "for refunds above a limit, price changes and cancellations."),
        "Never let a model handle raw payment credentials; log every action for audit.",
    ],
    "medical": [
        "Administrative support (scheduling, documentation drafts) may be automated with oversight.",
        "Diagnosis, prescribing, dosing and triage require a qualified professional.",
    ],
    "quantum": [
        "Classical AI is the practical option today; quantum hardware is small and noisy.",
        "Quantum advantage for everyday automation is not established; future claims are theoretical.",
    ],
}


def run(
    workflow: Workflow,
    task: str,
    *,
    override: Level | None = None,
    reason: str | None = None,
    settings: Settings | None = None,
    chain: Any = None,
    sleep: Callable[[float], None] = time.sleep,
) -> AnalysisResult:
    """sanitize -> rules -> chain -> validate -> policy; degrade if the LLM path fails."""
    settings = settings or get_settings()
    clean = sanitize(task, settings.max_input_chars)
    classification = merge(
        score(clean.text), override=override, reason=reason, floor=FLOOR[workflow])
    base = {
        "workflow": workflow, "classification": classification,
        "pii_masked": clean.pii_found, "injection_flags": clean.injection_flags,
    }
    spec, schema = SPECS[workflow]
    try:
        if settings.offline_mode:
            return _degraded(base, workflow, "Offline mode: AI analysis skipped.")
        chain = chain or build_chain(spec, schema, settings)
        extra = json.dumps(KB) if workflow == "quantum" else ""
        report = invoke_validated(
            chain,
            {"criticality": classification.level, "task": clean.text, "extra": extra},
            schema, max_retries=settings.llm_max_retries,
            post_validate=validate_refs if workflow == "quantum" else None, sleep=sleep,
        )
        if workflow == "medical":
            report = enforce_medical(report, clean.text)
        return AnalysisResult(**base, report=report.model_dump())
    except LLM_FAILURES as exc:
        log.error("degrading %s: %s | %s", workflow, exc.code, exc.detail[:500])
        return _degraded(base, workflow, f"AI analysis unavailable ({exc.code}).")


def _degraded(base: dict, workflow: str, notice: str) -> AnalysisResult:
    return AnalysisResult(
        **base, report=None, degraded=True, notice=notice,
        guidance=FALLBACK_GUIDANCE[workflow],
    )
