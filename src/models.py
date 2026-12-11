"""Pydantic data models for DPDP legal clauses, mock org data, and audit results."""

from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class ComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    PARTIAL = "PARTIAL"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class LegalClause(BaseModel):
    clause_id: str
    source_doc: str
    section_ref: str
    title: str
    domain: str
    summary: str
    full_text: str
    max_penalty_inr: str = "Up to ₹250 Crore (Schedule I)"
    fetched_at: str
    source_url: str


class AuditFinding(BaseModel):
    check_id: str
    domain: str
    record_ref: str
    status: ComplianceStatus
    severity: Severity
    cited_section: str
    deterministic_signals: list[str] = Field(default_factory=list)
    ai_reasoning: str
    remediation: str
    evidence_excerpt: dict[str, Any] = Field(default_factory=dict)


class AuditReport(BaseModel):
    generated_at: str
    organization_name: str
    model_used: str
    endpoint_verified_local: str
    total_checks: int
    compliant_count: int
    partial_count: int
    non_compliant_count: int
    compliance_score_pct: float
    findings: list[AuditFinding]
