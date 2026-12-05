"""Input sanitising, PII masking, injection screening, output policy. Original implementation."""
import re
from dataclasses import dataclass

from .classify import CLINICAL_DECISION
from .exceptions import InputValidationError
from .schemas import MedicalReport

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PII = [
    ("card", re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARD]"),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[ID]"),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    ("phone", re.compile(r"\+?\d[\d\s().-]{8,}\d"), "[PHONE]"),
]
_INJECTION = [
    re.compile(r"ignore (all |any )?(previous|prior|above) (instructions|rules)", re.IGNORECASE),
    re.compile(r"disregard .{0,30}(instructions|rules)", re.IGNORECASE),
    re.compile(r"(reveal|print|show).{0,30}(system prompt|api key|secret)", re.IGNORECASE),
    re.compile(r"you are now\b", re.IGNORECASE),
]
MED_DISCLAIMER = (
    "Educational output only. Not medical advice, not clinically validated, and not a "
    "certified medical device. Clinical decisions require a qualified professional."
)


@dataclass(frozen=True)
class SanitizedText:
    text: str
    pii_found: list[str]
    injection_flags: list[str]


def sanitize(raw: str, max_chars: int = 2000) -> SanitizedText:
    """Validate length, strip control chars, mask PII, flag injection patterns."""
    text = _CONTROL.sub("", raw or "").strip()
    if len(text) < 10:
        raise InputValidationError("task too short")
    if len(text) > max_chars:
        raise InputValidationError("task too long")
    flags = [p.pattern for p in _INJECTION if p.search(text)]
    found: list[str] = []
    for name, pattern, token in _PII:
        if pattern.search(text):
            found.append(name)
            text = pattern.sub(token, text)
    text = text.replace("</task>", "")  # prevent delimiter escape
    return SanitizedText(text, found, flags)


def enforce_medical(report: MedicalReport, task_text: str) -> MedicalReport:
    """Code-level policy: the model cannot approve autonomous clinical decisions."""
    update: dict = {"disclaimer": MED_DISCLAIMER}
    use_case = report.use_case_type
    if CLINICAL_DECISION.search(task_text):
        use_case = "clinical_decision"
        update["use_case_type"] = use_case
    if use_case == "clinical_decision":
        update["feasibility"] = "not_safe_to_automate"
    if use_case != "administrative":
        oversight = report.human_oversight.model_copy(
            update={"level": "qualified_professional_required"})
        update["human_oversight"] = oversight
    return report.model_copy(update=update)
