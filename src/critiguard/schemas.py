"""Pydantic schemas for requests and reports. Original implementation."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field

Level = Literal["low", "medium", "high"]
Workflow = Literal["ecommerce", "medical", "quantum"]


class AnalyzeRequest(BaseModel):
    task: str = Field(min_length=10, max_length=5000)
    criticality_override: Level | None = None
    override_reason: str | None = Field(default=None, max_length=500)


class Point(BaseModel):
    title: str
    detail: str


Five = Annotated[list[Point], Field(min_length=5, max_length=5)]


class Risk(BaseModel):
    description: str
    likelihood: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    mitigation: str


class Oversight(BaseModel):
    level: Literal["none", "monitor", "approve_before_action", "qualified_professional_required"]
    required_for: list[str]


class EcommerceReport(BaseModel):
    feasibility: Literal["feasible", "conditionally_feasible", "not_feasible"]
    autonomous: list[str]
    approval_required: list[str]
    prohibited_autonomous: list[str]
    risks: list[Risk]
    human_oversight: Oversight
    limitations: list[str]


class MedicalReport(BaseModel):
    use_case_type: Literal["administrative", "clinical_support", "clinical_decision"]
    feasibility: Literal["feasible_with_oversight", "assistive_only", "not_safe_to_automate"]
    pros: Five
    cons: Five
    risks: list[Risk]
    human_oversight: Oversight
    supervision_required_tasks: list[str]
    limitations: list[str]
    disclaimer: str = ""


class QuantumPoint(BaseModel):
    technology: str
    feasibility: str
    practical_limitations: str
    risk_considerations: str
    maturity: Literal["current", "experimental", "theoretical"]
    kb_refs: list[str] = Field(min_length=1)


QFive = Annotated[list[QuantumPoint], Field(min_length=5, max_length=5)]


class QuantumComparison(BaseModel):
    low: QFive
    medium: QFive
    high: QFive
    summary: str


class Classification(BaseModel):
    level: Level
    scores: dict[str, int]
    reasons: list[str]
    uncertainty: Literal["low", "medium", "high"]
    overridden: bool = False


class AnalysisResult(BaseModel):
    workflow: Workflow
    classification: Classification
    report: dict | None
    degraded: bool = False
    notice: str | None = None
    guidance: list[str] = []
    pii_masked: list[str] = []
    injection_flags: list[str] = []
