"""Curated quantum knowledge base. Original content; every entry still needs source review.

`source_status` is "needs_verification" until a human has checked the claim against the source.
"""
from .exceptions import OutputValidationError

KB: dict[str, dict[str, str]] = {
    "Q1": {"claim": "Current quantum devices are noisy and limited in qubits and circuit depth (NISQ era).",
           "maturity": "current", "source_url": "https://docs.quantum.ibm.com/"},
    "Q2": {"claim": "No broadly established quantum advantage exists for everyday ML or business automation tasks.",
           "maturity": "current", "source_url": "https://docs.pennylane.ai/"},
    "Q3": {"claim": "Quantum machine learning is an active research area; practical advantage over classical ML is not established.",
           "maturity": "experimental", "source_url": "https://docs.pennylane.ai/"},
    "Q4": {"claim": "Hybrid workflows run quantum circuits inside classical optimisation loops; this is the common NISQ-era pattern.",
           "maturity": "experimental", "source_url": "https://docs.pennylane.ai/"},
    "Q5": {"claim": "Small circuits can be simulated on classical hardware; simulation teaches concepts but shows no quantum advantage.",
           "maturity": "current", "source_url": "https://quantumai.google/cirq"},
    "Q6": {"claim": "Large-scale fault-tolerant quantum computers do not exist today; their capabilities and timelines are theoretical.",
           "maturity": "theoretical", "source_url": "https://docs.quantum.ibm.com/"},
    "Q7": {"claim": "Large future quantum computers threaten some public-key cryptography; NIST has post-quantum standards work.",
           "maturity": "theoretical", "source_url": "https://csrc.nist.gov/projects/post-quantum-cryptography"},
    "Q8": {"claim": "Generative AI such as Gemini runs on classical hardware and is available now through APIs; quantum cloud access exists but is small-scale.",
           "maturity": "current", "source_url": "https://ai.google.dev/gemini-api/docs"},
}
for _entry in KB.values():
    _entry["source_status"] = "needs_verification"


def validate_refs(report: object) -> None:
    """Reject unknown knowledge-base ids and points repeated across or within levels."""
    seen: set[str] = set()
    for level in ("low", "medium", "high"):
        for point in getattr(report, level):
            unknown = [r for r in point.kb_refs if r not in KB]
            if unknown:
                raise OutputValidationError(f"unknown kb refs: {unknown}")
            key = point.feasibility.strip().lower()
            if key in seen:
                raise OutputValidationError("comparison points repeat; make each one unique")
            seen.add(key)
