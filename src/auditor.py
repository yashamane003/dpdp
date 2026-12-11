"""Phase 4b: Hybrid deterministic + local AI compliance auditor (100% offline/local)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable

from src.config import AUDIT_REPORT_PATH, DEFAULT_LOCAL_MODEL, DEFAULT_OLLAMA_URL
from src.legal_fetcher import load_clauses_by_domain
from src.local_llm import LocalOllamaClient
from src.mock_data_generator import load_mock_org_data
from src.models import AuditFinding, AuditReport, ComplianceStatus, LegalClause, Severity


def evaluate_deterministic_signals(domain: str, record: dict[str, Any]) -> tuple[list[str], Severity | None]:
    """
    Deterministic rule checks on concrete fields, timestamps, SLAs, and booleans.
    Returns (list_of_violation_signals, minimum_severity_if_violated).
    """
    signals: list[str] = []
    min_severity: Severity | None = None

    def flag(msg: str, sev: Severity) -> None:
        nonlocal min_severity
        signals.append(msg)
        order = [Severity.INFO, Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]
        if min_severity is None or order.index(sev) > order.index(min_severity):
            min_severity = sev

    if domain == "org_governance":
        if record.get("notified_sdf"):
            if not record.get("dpo_appointed") or not record.get("dpo_based_in_india"):
                flag("SDF lacks an India-based Data Protection Officer (Section 10 & Rule 13).", Severity.HIGH)
            if not record.get("independent_data_auditor_appointed"):
                flag("SDF has not appointed an independent Data Auditor (Rule 13).", Severity.HIGH)
            if record.get("dpia_overdue_months", 0) > 12:
                flag(
                    f"Periodic DPIA is overdue by {record.get('dpia_overdue_months')} months (Rule 13).",
                    Severity.HIGH,
                )
            if record.get("algorithmic_risk_assessment_done") is False:
                flag("SDF algorithmic software risk verification is missing (Rule 13).", Severity.MEDIUM)
        if record.get("max_open_ticket_days", 0) > record.get("rule_14_max_days_allowed", 90):
            flag(
                f"Grievance ticket {record.get('max_open_ticket_id')} open for {record.get('max_open_ticket_days')} days "
                f"(exceeds Rule 14 ceiling of {record.get('rule_14_max_days_allowed', 90)} days).",
                Severity.HIGH,
            )

    elif domain == "notice_and_consent":
        if record.get("entity_type") == "Privacy Notice":
            if not record.get("standalone_before_consent") or record.get("bundled_inside_terms_of_service"):
                flag("Notice is not standalone/clear before consent; bundled inside Terms of Service (Section 5 & Rule 3).", Severity.HIGH)
            if not record.get("itemized_data_categories"):
                flag("Notice fails to provide an itemized description of personal data collected (Rule 3).", Severity.HIGH)
            if not record.get("withdrawal_link_included") or not record.get("dpbi_complaint_info_included"):
                flag("Notice omits consent withdrawal link or DPBI complaint details (Section 5 & Rule 3).", Severity.MEDIUM)
        elif record.get("entity_type") == "Consent Log":
            if record.get("consent_mechanism") == "pre_ticked_checkbox" or record.get("bundled_with_service"):
                flag("Consent uses pre-ticked checkbox or is bundled with service; violates free/unambiguous consent (Section 6).", Severity.HIGH)
            if record.get("ease_of_withdrawal_comparable") is False:
                flag("Withdrawing consent is materially harder than giving consent (violates Section 6(4)).", Severity.HIGH)

    elif domain == "childrens_data":
        if record.get("is_minor_under_18") or record.get("user_age", 99) < 18:
            if not record.get("verifiable_parental_consent"):
                flag("Processing child (<18) personal data without verifiable parental consent (Section 9(1) & Rule 10).", Severity.CRITICAL)
            if record.get("behavioral_tracking_enabled") or record.get("targeted_advertising_enabled"):
                flag("Behavioral tracking or targeted advertising directed at a child is strictly prohibited (Section 9(3)).", Severity.CRITICAL)

    elif domain == "data_retention":
        if record.get("consent_withdrawn") and not record.get("data_erased") and not record.get("statutory_retention_required"):
            flag(
                f"Consent withdrawn {record.get('days_since_consent_withdrawal')} days ago but personal data is not erased (Section 8(7)).",
                Severity.HIGH,
            )
        if not record.get("purpose_active") and record.get("inactive_days", 0) >= 1095 and not record.get("data_erased") and not record.get("statutory_retention_required"):
            flag(
                f"Inactive for {record.get('inactive_days')} days (>3 years) without 48h pre-erasure notice or erasure (Rule 8).",
                Severity.HIGH,
            )

    elif domain == "security_and_breaches":
        if record.get("entity_type") == "Security Control":
            if str(record.get("encryption_at_rest", "")).startswith("none") or record.get("pii_masking_enabled") is False:
                flag("Plaintext/unmasked sensitive PII stored without encryption or masking (Section 8(5) & Rule 6).", Severity.CRITICAL)
            if record.get("rbac_enforced") is False:
                flag("Role-based access control (RBAC) is not enforced on PII storage (Rule 6).", Severity.HIGH)
            if record.get("access_log_retention_days", 365) < 365:
                flag(
                    f"Access log retention is {record.get('access_log_retention_days')} days (below 1-year minimum in Rule 6).",
                    Severity.HIGH,
                )
        elif record.get("entity_type") == "Personal Data Breach Incident":
            if record.get("hours_to_notify_dpbi", 0) > 72:
                flag(
                    f"Breach reported to DPBI after {record.get('hours_to_notify_dpbi')} hours (violates strict 72-hour SLA in Rule 7).",
                    Severity.CRITICAL,
                )
            if record.get("affected_users_notified") is False:
                flag("Affected Data Principals have not been intimated of the personal data breach (Section 8(6) & Rule 7).", Severity.CRITICAL)

    elif domain == "third_party_processors":
        if not record.get("valid_dpa_signed") or not record.get("security_obligations_in_contract"):
            flag("Third-party Data Processor engaged without a valid Data Processing Agreement (Section 8(2)).", Severity.HIGH)
        if record.get("cross_border_transfer") and not record.get("government_restriction_check_passed"):
            flag("Cross-border PII transfer lacks verified Central Government compliance/safeguards (Section 16 & Rule 15).", Severity.HIGH)

    return signals, min_severity


def run_local_compliance_audit(
    ollama_url: str = DEFAULT_OLLAMA_URL,
    model: str = DEFAULT_LOCAL_MODEL,
    use_llm: bool = True,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> AuditReport:
    """
    Run the full compliance audit 100% locally against the synced SQLite legal store
    and local mock organizational datasets.
    """
    org_data = load_mock_org_data()
    all_clauses = load_clauses_by_domain()
    clauses_by_domain: dict[str, list[LegalClause]] = {}
    for c in all_clauses:
        clauses_by_domain.setdefault(c.domain, []).append(c)

    llm_client: LocalOllamaClient | None = None
    verified_endpoint = "deterministic-offline-only"
    if use_llm:
        llm_client = LocalOllamaClient(base_url=ollama_url, model=model)
        health = llm_client.check_health()
        if not health["model_ready"]:
            llm_client.close()
            raise RuntimeError(
                f"Local Ollama model '{model}' is not installed. Available: {health['available_local_models']}"
            )
        verified_endpoint = health["endpoint"]

    total_records = sum(len(d["records"]) for d in org_data.values())
    org_name = next(iter(org_data.values()))["organization_name"]
    findings: list[AuditFinding] = []
    idx = 0

    try:
        for domain, payload in org_data.items():
            domain_clauses = clauses_by_domain.get(domain, all_clauses[:2])
            for record in payload["records"]:
                idx += 1
                record_id = record.get("record_id", f"{domain}-{idx}")
                if on_progress:
                    on_progress(idx, total_records, record_id)

                signals, min_sev = evaluate_deterministic_signals(domain, record)

                if llm_client is not None:
                    ai_res = llm_client.analyze_record(record, domain_clauses, signals)
                    status = ai_res["status"]
                    severity = ai_res["severity"]
                    cited_section = ai_res["cited_section"]
                    ai_reasoning = ai_res["ai_reasoning"]
                    remediation = ai_res["remediation"]

                    # Guardrail: deterministic statutory violations cannot be downgraded to COMPLIANT
                    if signals and status == ComplianceStatus.COMPLIANT:
                        status = ComplianceStatus.NON_COMPLIANT
                    if min_sev is not None:
                        order = [Severity.INFO, Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]
                        if order.index(severity) < order.index(min_sev):
                            severity = min_sev
                else:
                    status = ComplianceStatus.NON_COMPLIANT if signals else ComplianceStatus.COMPLIANT
                    severity = min_sev or Severity.INFO
                    cited_section = ", ".join(c.section_ref for c in domain_clauses)
                    ai_reasoning = "; ".join(signals) if signals else "All deterministic DPDP checks passed."
                    remediation = (
                        "Address all flagged statutory gaps immediately."
                        if signals
                        else "No remediation required; maintain periodic review."
                    )

                findings.append(
                    AuditFinding(
                        check_id=f"CHK-{idx:02d}",
                        domain=domain,
                        record_ref=record_id,
                        status=status,
                        severity=severity,
                        cited_section=cited_section,
                        deterministic_signals=signals,
                        ai_reasoning=ai_reasoning,
                        remediation=remediation,
                        evidence_excerpt={
                            k: v
                            for k, v in record.items()
                            if k not in {"notes"}
                        },
                    )
                )
    finally:
        if llm_client is not None:
            llm_client.close()

    compliant = sum(1 for f in findings if f.status == ComplianceStatus.COMPLIANT)
    partial = sum(1 for f in findings if f.status == ComplianceStatus.PARTIAL)
    non_compliant = sum(1 for f in findings if f.status == ComplianceStatus.NON_COMPLIANT)
    score = round(((compliant + 0.5 * partial) / len(findings)) * 100.0, 1) if findings else 0.0

    report = AuditReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        organization_name=org_name,
        model_used=model if use_llm else "deterministic-rules-only",
        endpoint_verified_local=verified_endpoint,
        total_checks=len(findings),
        compliant_count=compliant,
        partial_count=partial,
        non_compliant_count=non_compliant,
        compliance_score_pct=score,
        findings=findings,
    )

    AUDIT_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_REPORT_PATH.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report


def load_last_report() -> AuditReport | None:
    if not AUDIT_REPORT_PATH.exists():
        return None
    return AuditReport.model_validate_json(AUDIT_REPORT_PATH.read_text(encoding="utf-8"))
