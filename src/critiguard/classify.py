"""Deterministic criticality scoring. Original implementation."""
import re
from dataclasses import dataclass

from .exceptions import InputValidationError, SafetyPolicyViolation
from .schemas import Classification, Level

LEVELS: tuple[Level, ...] = ("low", "medium", "high")
DIMS = ("harm", "reversibility", "sensitivity", "financial", "legal", "oversight_gap")

# (pattern, {dimension: minimum score}, reason)
_RULES: list[tuple[re.Pattern[str], dict[str, int], str]] = [
    (re.compile(r"diagnos|prescrib|dosage|dose\b|emergency|surgery|triage|chest pain", re.IGNORECASE),
     {"harm": 3, "legal": 3}, "clinical decision keywords"),
    (re.compile(r"patient|medical|clinic|hospital|health|ssn|passport", re.IGNORECASE),
     {"sensitivity": 2, "harm": 2}, "health or sensitive-data domain"),
    (re.compile(r"refund|payment|charge|credit card|invoice|price", re.IGNORECASE),
     {"financial": 2}, "financial actions"),
    (re.compile(r"cancel|delete|ship|irreversible|transfer", re.IGNORECASE),
     {"reversibility": 2}, "hard-to-reverse actions"),
    (re.compile(r"order|e-?commerce|inventory|customer|checkout", re.IGNORECASE),
     {"financial": 1, "sensitivity": 1}, "e-commerce operations"),
    (re.compile(r"fully autonomous|no human|without (human|review)|auto-?approve", re.IGNORECASE),
     {"oversight_gap": 2}, "reduced human oversight"),
]
CLINICAL_DECISION = re.compile(r"diagnos|prescrib|dosage|dose\b|triage|emergency treatment", re.IGNORECASE)


@dataclass(frozen=True)
class RuleResult:
    scores: dict[str, int]
    level: Level
    reasons: list[str]
    uncertainty: str


def _level_from(scores: dict[str, int]) -> Level:
    total = sum(scores.values())
    if scores["harm"] == 3 or scores["legal"] == 3 or total >= 10:
        return "high"
    if scores["sensitivity"] == 3 and scores["harm"] >= 2:
        return "high"
    if max(scores.values()) <= 1 and total <= 3:
        return "low"
    return "medium"


def score(text: str) -> RuleResult:
    """Score a task on seven-point dimensions using fixed rules (no network)."""
    scores = dict.fromkeys(DIMS, 0)
    reasons: list[str] = []
    for pattern, floors, reason in _RULES:
        if pattern.search(text):
            reasons.append(reason)
            for dim, floor in floors.items():
                scores[dim] = max(scores[dim], floor)
    uncertainty = "low" if len(reasons) >= 2 else "medium" if reasons else "high"
    return RuleResult(scores, _level_from(scores), reasons or ["no rule matched"], uncertainty)


def _max_level(*levels: Level) -> Level:
    return max(levels, key=LEVELS.index)


def merge(
    rules: RuleResult,
    *,
    llm_level: Level | None = None,
    override: Level | None = None,
    reason: str | None = None,
    floor: Level = "low",
) -> Classification:
    """Final level = max(rules, llm, workflow floor). Overrides may not go below the floor,
    and lowering the computed level requires a written justification."""
    final = _max_level(rules.level, llm_level or "low", floor)
    uncertainty = rules.uncertainty
    if llm_level and llm_level != rules.level:
        uncertainty = "high"
    overridden = False
    if override:
        if LEVELS.index(override) < LEVELS.index(floor):
            raise SafetyPolicyViolation("override below workflow floor")
        if LEVELS.index(override) < LEVELS.index(final) and len((reason or "").strip()) < 10:
            raise InputValidationError("lowering criticality requires a reason")
        overridden, final = override != final, override
    return Classification(
        level=final, scores=rules.scores, reasons=rules.reasons,
        uncertainty=uncertainty, overridden=overridden,
    )
